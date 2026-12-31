"""Design E: Paper Cream + Maroon.

Maroon = main actions, red = exit / warning, cream bubbles = you, white = Gemini,
pale green = local Llama.
"""
import html

from artwork import doodle_pattern, qa_logo

STYLE = """
<style>
:root { --paper:#F5EFE0; --side:#EBE2CC; --card:#FBF7EC; --line:#D8CCAE; --ink:#2B2118;
        --maroon:#7B1E2B; --red:#E5484D; --you:#EBD9B4; --ai:#FFFDF7; --local:#E3EDD3; }

/* ---------- page: Q&A watermark in the centre, research doodles behind ---------- */
[data-testid="stApp"] { background:var(--paper); }
.stMain {  /* a class, because the test id changes when a chat box exists */
  background-color:var(--paper);
  background-image:url("__LOGO__"), url("__PATTERN__");
  background-repeat:no-repeat, repeat;
  background-position:center 52%, top left;
  background-size:min(360px, 60%) auto, 480px 480px;
}
[data-testid="stHeader"], [data-testid="stBottom"], [data-testid="stBottom"] > div { background:transparent; }
[data-testid="stSidebar"] { background:var(--side); border-right:1px solid var(--line); }
.brand { color:var(--maroon); font-size:1.45rem; font-weight:700; line-height:1.3; margin-bottom:8px; }

/* ---------- top bar ---------- */
.topbar { display:flex; align-items:center; gap:12px; background:var(--card); border:1px solid var(--line);
  border-radius:14px; padding:12px 20px; margin-bottom:8px; }
.topbar b { display:block; font-size:1.05rem; }
.topbar small { opacity:.65; }
.pill { margin-left:auto; border-radius:20px; padding:5px 16px; font-size:13px; font-weight:700; white-space:nowrap; }
.pill.cloud { background:var(--maroon); color:#FFF8EC; }
.pill.local { background:var(--local); color:#2F4A22; border:1px solid #7C9A62; }

/* ---------- chat bubbles ---------- */
[class*="st-key-bubble-"] { width:fit-content !important; max-width:min(78%, 700px); padding:12px 17px 8px;
  border-radius:14px; box-shadow:0 1px 4px rgba(60,40,10,.22); gap:.25rem; }
[class*="st-key-bubble-user-"] { align-self:flex-end; background:var(--you); border-top-right-radius:3px; }
[class*="st-key-bubble-cloud-"] { align-self:flex-start; background:var(--ai); border-top-left-radius:3px; }
[class*="st-key-bubble-local-"] { align-self:flex-start; background:var(--local); border-top-left-radius:3px; }
[class*="st-key-bubble-"] [data-testid="stMarkdownContainer"] { margin-bottom:0; }
[class*="st-key-bubble-"] p:last-child { margin-bottom:0; }
.meta { font-size:11.5px; opacity:.6; text-align:right; }

/* ---------- panels, chips, chat box ---------- */
.st-key-panel { background:var(--card); border:1px solid var(--line); border-radius:18px; padding:22px; }
.st-key-chips button { background:var(--card); border:1px solid var(--maroon); border-radius:20px; min-height:34px; }
[data-testid="stChatInput"] > div { background:var(--card); border:1px solid var(--line); border-radius:30px; }
[data-testid="stChatInput"] button { color:var(--maroon); }

/* ---------- buttons ---------- */
[class*="st-key-main_"] button { background:var(--maroon); border-color:var(--maroon); font-weight:700; }
[class*="st-key-main_"] button * { color:#FFF8EC !important; }
[class*="st-key-main_"] button:disabled { opacity:.4; }
[class*="st-key-red_"] button { background:var(--red); border-color:var(--red); font-weight:700; }
[class*="st-key-red_"] button * { color:#FFF !important; }
.caution { border:1px solid var(--red); border-radius:10px; padding:12px 16px; color:#8A1C20; background:#FDE8E6; margin:8px 0; }
[data-testid="stSpinner"] { width:fit-content; background:var(--card); border-radius:20px; padding:8px 16px; }
</style>
"""

CSS = STYLE.replace("__LOGO__", qa_logo()).replace("__PATTERN__", doodle_pattern())


def header(kind: str, model: str, title: str, subtitle: str) -> str:
    return (f'<div class="topbar"><div><b>{html.escape(title)}</b><small>{html.escape(subtitle)}</small></div>'
            f'<span class="pill {kind}">{model}</span></div>')
