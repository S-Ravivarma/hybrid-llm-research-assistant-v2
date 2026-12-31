"""Speech to text on this machine (faster-whisper). Audio is never sent to a cloud."""
import io
import threading


class Transcriber:
    def __init__(self, model_name: str):
        self.model_name = model_name
        self._model = None
        self._lock = threading.Lock()

    def transcribe(self, audio: bytes) -> str:
        with self._lock:
            if self._model is None:  # loaded on first use (downloads once)
                from faster_whisper import WhisperModel

                self._model = WhisperModel(self.model_name, device="cpu", compute_type="int8")
            segments, _info = self._model.transcribe(io.BytesIO(audio), vad_filter=True)
            return " ".join(s.text.strip() for s in segments).strip()
