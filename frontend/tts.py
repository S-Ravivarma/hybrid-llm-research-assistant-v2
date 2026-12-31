"""Voice output using the browser's speech engine.

Only voices installed on the device (localService) are used, so the answer
text is not sent to an online voice service.
"""
import json

import streamlit as st

TEMPLATE = """
<body style="margin:0;font-family:sans-serif;color:#7B1E2B;background:transparent">
<button id="play" style="background:#7B1E2B;color:#FFF8EC;border:0;border-radius:6px;padding:6px 14px;font-weight:700">&#128266; Play</button>
<button id="stop" style="background:#E5484D;color:#fff;border:0;border-radius:6px;padding:6px 14px;font-weight:700">&#9632; Stop</button>
<span id="note" style="font-size:12px"></span>
<script>
const text = __TEXT__;
const synth = window.speechSynthesis;
function speak() {
  if (!synth) { note.textContent = "Voice output is not supported here."; return; }
  synth.cancel();
  const lang = /[\\u0B80-\\u0BFF]/.test(text) ? "ta" : "en";
  const voice = synth.getVoices().find(v => v.localService && v.lang.toLowerCase().startsWith(lang));
  if (!voice) { note.textContent = "No offline '" + lang + "' voice installed on this device."; return; }
  note.textContent = "";
  // Short pieces: some browsers stop long speech in the middle.
  (text.match(/[^.!?\\n]{1,200}[.!?\\n]?/g) || []).forEach(part => {
    const u = new SpeechSynthesisUtterance(part);
    u.voice = voice; u.lang = voice.lang;
    synth.speak(u);
  });
}
const note = document.getElementById("note");
document.getElementById("play").onclick = speak;
document.getElementById("stop").onclick = () => synth && synth.cancel();
if (__AUTOPLAY__) {
  if (synth && synth.getVoices().length === 0) synth.addEventListener("voiceschanged", speak, {once:true});
  else speak();
}
</script>
</body>
"""


def clean_for_speech(markdown: str) -> str:
    import re

    text = re.sub(r"```.*?```", " code block. ", markdown, flags=re.S)
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", text)
    return re.sub(r"[*_#`>|]", "", text)


def speaker(answer: str, autoplay: bool):
    # "<" is escaped so the answer can never close the <script> tag.
    safe = json.dumps(clean_for_speech(answer)).replace("<", "\\u003c")
    html = TEMPLATE.replace("__AUTOPLAY__", "true" if autoplay else "false")
    st.iframe(html.replace("__TEXT__", safe), height=42)
