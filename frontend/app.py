"""Streamlit user interface. Run: streamlit run frontend/app.py"""
import html
import uuid
from datetime import datetime

import streamlit as st

from api_client import ApiError, call
from theme import CSS, header
from tts import speaker

NAMES = {"cloud": "Gemini (cloud)", "local": "Local Llama"}
QUICK_ACTIONS = {
    "📝 Summarize": "Summarize the whole document.",
    "🔍 Key findings": "List the key findings of this document.",
    "🧪 Method & limits": "Explain the methodology and the limitations.",
}

st.set_page_config(page_title="Hybrid LLM Research Assistant", page_icon="✨", layout="wide")
st.markdown(CSS, unsafe_allow_html=True)
state = st.session_state

# ---------- session ----------
if "sid" not in state:
    try:
        state.sid = str(uuid.UUID(st.query_params.get("sid", "")))
    except ValueError:
        state.sid = str(uuid.uuid4())  # a new visitor always gets a new, empty chat
st.query_params["sid"] = state.sid
state.setdefault("view", "chat")       # "chat" or "upload"
state.setdefault("doc_id", None)       # None = general research chat
state.setdefault("upload_no", 0)       # changing it resets the upload widgets

try:
    health = call("GET", "/health")
    documents = call("GET", "/documents", params={"session_id": state.sid})
    usage = call("GET", "/usage", params={"session_id": state.sid})
except ApiError as error:
    st.error(str(error))
    st.stop()

available = health["available"]
document = next((d for d in documents if d["id"] == state.doc_id), None)
if document is None:
    state.doc_id = None


def go(view="chat", doc_id=None):
    state.view, state.doc_id = view, doc_id
    state.upload_no += 1
    state.pop("speak", None)


# ---------- sidebar ----------
with st.sidebar:
    st.markdown('<div class="brand">Hybrid LLM<br>Research Assistant</div>', unsafe_allow_html=True)
    st.button("➕ Upload Document", key="main_upload", on_click=go, args=("upload",), width="stretch")
    st.button("💬 General Research Chat", on_click=go, width="stretch")
    if documents:
        st.caption("MY DOCUMENTS (🟤 Gemini · 🟡 Local)")
        for d in documents:
            icon = "🟤" if d["mode"] == "cloud" else "🟡"
            st.button(f"{icon} {d['filename']}", key=f"doc_{d['id']}",
                      on_click=go, args=("chat", d["id"]), width="stretch")

    st.divider()
    if document:
        mode = document["mode"]
    else:
        options = [m for m in ("cloud", "local") if available[m]] or ["cloud"]
        mode = st.radio("Model for general chat", options, format_func=NAMES.get)
    st.toggle("🔊 Voice replies", key="voice", value=True)
    st.caption(f"TODAY: {usage['used']} / {usage['limit']} MESSAGES")

    if st.button("🗑️ Clear this chat", key="red_clear", width="stretch"):
        params = {"session_id": state.sid}
        if state.doc_id:
            params["document_id"] = state.doc_id
        try:
            call("DELETE", "/messages", params=params)
            state.pop("speak", None)
            st.rerun()
        except ApiError as error:
            st.error(str(error))
    if document:
        st.button("✖ Exit Document", key="red_exit", on_click=go, width="stretch")
        if st.button("Delete document permanently", key="red_delete", width="stretch"):
            try:
                call("DELETE", f"/documents/{document['id']}", params={"session_id": state.sid})
                go()
                st.rerun()
            except ApiError as error:
                st.error(str(error))

if not (available["cloud"] or available["local"]):
    st.error("No AI model is configured. Set GOOGLE_API_KEY or OLLAMA_BASE_URL in .env.")
    st.stop()

# ---------- upload view ----------
if state.view == "upload":
    with st.container(key="panel"):
        st.subheader("📄 Upload an internal document")
        n = state.upload_no
        file = st.file_uploader("Choose a PDF (research paper, report...)", type=["pdf"], key=f"file_{n}")
        mode_choice = None
        if file:
            st.markdown(f"You uploaded **{html.escape(file.name)}**. Which model should read it?")
            labels = {"cloud": "🟤 Gemini — fast; relevant parts of the document are sent to Google",
                      "local": "🟡 Local Llama — private; stays with your Ollama server, but slower"}
            # A cloud option is only offered when a Gemini key really exists.
            choices = [m for m in ("cloud", "local") if available[m]]
            mode_choice = st.radio("Model", choices, index=None, format_func=labels.get, key=f"mode_{n}")
            for missing in [m for m in ("cloud", "local") if not available[m]]:
                st.caption(f"{NAMES[missing]} is not configured on this server.")
            if mode_choice == "local":
                st.markdown('<div class="caution">⚠️ Caution: the local model can take a long time '
                            "to answer (minutes on a laptop without a GPU).</div>", unsafe_allow_html=True)
            elif mode_choice == "cloud":
                st.markdown('<div class="caution">⚠️ Caution: do not use Gemini for confidential '
                            "documents.</div>", unsafe_allow_html=True)

        left, right = st.columns(2)
        proceed = left.button("✔ Proceed", key="main_proceed", disabled=not mode_choice, width="stretch")
        right.button("✖ Cancel", key="red_cancel", on_click=go, width="stretch")
        if proceed:
            try:
                with st.spinner("Reading and indexing the PDF on this server..."):
                    created = call("POST", "/documents", timeout=900,
                                   data={"session_id": state.sid, "mode": mode_choice},
                                   files={"file": (file.name, file.getvalue(), "application/pdf")})
                go("chat", created["id"])
                st.rerun()
            except ApiError as error:
                st.error(str(error))
    st.stop()

# ---------- chat view ----------
if document:
    heading = document["filename"]
    subtitle = f"{document['page_count']} pages with text · answers cite page numbers"
else:
    if mode == "cloud" and not available["cloud"]:
        mode = "local"
    heading, subtitle = "General Research Chat", "Ask any research topic"
st.markdown(header(mode, NAMES[mode], heading, subtitle), unsafe_allow_html=True)

params = {"session_id": state.sid}
if state.doc_id:
    params["document_id"] = state.doc_id
try:
    history = call("GET", "/messages", params=params)
except ApiError as error:
    st.error(str(error))
    st.stop()

def bubble(kind, key, text, meta=""):
    """One WhatsApp-style message: kind is user (right), cloud or local (left)."""
    with st.container(key=f"bubble-{kind}-{key}"):
        st.markdown(text)
        if meta:
            st.markdown(f'<div class="meta">{html.escape(meta)}</div>', unsafe_allow_html=True)


def clock(iso_time):
    """Database time -> this computer's time, like 6:02 PM."""
    return datetime.fromisoformat(iso_time).astimezone().strftime("%I:%M %p").lstrip("0")


for i, message in enumerate(history):
    if message["role"] == "user":
        bubble("user", i, message["content"], clock(message["time"]))
        continue
    meta = message["model"] or ""
    if message["sources"]:
        meta += " · Pages " + ", ".join(str(s["page"]) for s in message["sources"])
    bubble(message["provider"] or "cloud", i, message["content"],
           f"{meta} · {clock(message['time'])}")

# Voice player for the newest answer.
speak = state.get("speak")
if speak and history and state.voice:
    for name in speak["failed"]:
        st.error(f"⚠️ {name} was unavailable, so the next model answered.")
    speaker(history[-1]["content"], autoplay=speak["autoplay"])
    speak["autoplay"] = False
elif speak:
    for name in speak["failed"]:
        st.error(f"⚠️ {name} was unavailable, so the next model answered.")

if state.get("unsaved"):
    st.error("⚠️ The database did not respond, so this answer was not saved:")
    bubble("cloud" if mode == "cloud" else "local", "unsaved", state.pop("unsaved"))

if state.get("error"):
    st.error("⚠️ " + state.pop("error"))

# st.bottom keeps the quick buttons and the chat box fixed at the bottom.
quick = None
with st.bottom:
    if document:
        with st.container(horizontal=True, key="chips"):
            for title, text in QUICK_ACTIONS.items():
                if st.button(title):
                    quick = text
    placeholder = "Ask about your document..." if document else "Ask any research topic..."
    value = st.chat_input(placeholder, accept_audio=True)
question, from_voice = quick, False
if value:
    question = (value.text or "").strip()
    if value.audio is not None:
        try:
            with st.spinner("Converting speech to text (first time downloads the model)..."):
                heard = call("POST", "/transcribe", timeout=900,
                             files={"file": ("speech.wav", value.audio.getvalue(), "audio/wav")})["text"]
            question = f"{question} {heard}".strip()
            from_voice = True
            if not question:
                state.error = "I could not hear any speech. Please record again."
                st.rerun()
        except ApiError as error:
            state.error = str(error)
            st.rerun()

if question:
    bubble("user", "new", question)
    wait = "Local model is thinking. This can take a while..." if mode == "local" else "Thinking..."
    try:
        with st.spinner(wait):
            result = call("POST", "/chat", timeout=900, json={
                "session_id": state.sid, "question": question,
                "mode": mode, "document_id": state.doc_id})
        state.speak = {"autoplay": from_voice, "failed": result["failed"]}
        if not result["saved"]:
            state.unsaved = result["answer"]
            state.pop("speak", None)
    except ApiError as error:
        state.error = f"{error}  Your question: {question}"
        state.pop("speak", None)
    st.rerun()
