from faster_whisper import WhisperModel
from italian_agents.config import WHISPER_MODEL_PATH, WHISPER_DEVICE, WHISPER_COMPUTE_TYPE

_whisper_model = None

def get_whisper_model():
    global _whisper_model
    if _whisper_model is not None:
        return _whisper_model
    if not WHISPER_MODEL_PATH.exists():
        raise FileNotFoundError(f"Whisper model folder not found: {WHISPER_MODEL_PATH}. Download/copy the model into models/whisper/base first.")
    print("Loading local Whisper model...")
    _whisper_model = WhisperModel(str(WHISPER_MODEL_PATH), device=WHISPER_DEVICE, compute_type=WHISPER_COMPUTE_TYPE)
    print("Local Whisper model loaded.")
    return _whisper_model

def transcribe_audio(audio_path: str) -> str:
    if not audio_path:
        return ""
    model = get_whisper_model()
    segments, info = model.transcribe(audio_path, language="it", beam_size=3, vad_filter=True)
    text_parts = []
    for segment in segments:
        text = segment.text.strip()
        if text:
            text_parts.append(text)
    return " ".join(text_parts).strip()

def transcribe_to_text(audio_path: str) -> str:
    if not audio_path:
        return ""
    try:
        return transcribe_audio(audio_path)
    except Exception as error:
        return f"[Transcription error: {error}]"
