"""Speech-to-text adapters. 100 % local: audio never leaves the server and is deleted after use.

Engines
  browser  (default) -> recognition happens in the visitor's Chrome/Edge (Google service); the server only parses text.
  none     -> always raises EngineUnavailable; the UI falls back to manual input.
  whisper  -> faster-whisper running locally (pip install faster-whisper). Language forced to Bengali.
              Open-source, no API key. Bengali accuracy of small models is MODERATE: that is why
              every result is shown to the user and sensitive commands need confirmation.

Add your own engine (e.g. a fine-tuned Bangla wav2vec2/Vosk model) by subclassing SpeechEngine.
"""
import math
import os
import tempfile


class EngineUnavailable(Exception):
    pass


class SpeechEngine:
    name = "base"

    def transcribe(self, path, lang="bn"):  # -> (text, confidence 0..1)
        raise NotImplementedError


class NullEngine(SpeechEngine):
    name = "none"

    def transcribe(self, path, lang="bn"):
        raise EngineUnavailable("No server-side speech engine is enabled (set VOICE_ENGINE=whisper, or use the browser engine).")


class WhisperEngine(SpeechEngine):
    name = "whisper"
    _model = None

    def __init__(self, model_name):
        self.model_name = model_name

    def _load(self):
        if WhisperEngine._model is None:
            try:
                from faster_whisper import WhisperModel
            except ImportError as e:
                raise EngineUnavailable("faster-whisper is not installed: pip install faster-whisper") from e
            WhisperEngine._model = WhisperModel(self.model_name, device="cpu", compute_type="int8")
        return WhisperEngine._model

    def transcribe(self, path, lang="bn"):
        model = self._load()
        segments, _ = model.transcribe(path, language=lang, beam_size=3, vad_filter=True)
        texts, probs = [], []
        for s in segments:
            texts.append(s.text.strip())
            probs.append(math.exp(s.avg_logprob))
        text = " ".join(texts).strip()
        return text, (sum(probs) / len(probs) if probs else 0.0)


def get_engine(config):
    if config.get("VOICE_ENGINE") == "whisper":
        return WhisperEngine(config.get("WHISPER_MODEL", "small"))
    return NullEngine()


def transcribe_upload(file_storage, config, lang="bn"):
    """Save the upload to a temp file, transcribe, ALWAYS delete the temp file."""
    engine = get_engine(config)
    suffix = ".webm" if "webm" in (file_storage.mimetype or "") else ".audio"
    fd, path = tempfile.mkstemp(suffix=suffix)
    try:
        with os.fdopen(fd, "wb") as f:
            file_storage.save(f)
        return engine.transcribe(path, lang)
    finally:
        try:
            os.remove(path)
        except OSError:
            pass
