from pathlib import Path

OLLAMA_URL = "http://localhost:11434/api/chat"
MODEL_NAME = "llama3.2:latest"

OUTPUT_DIR = Path("outputs")
MEMORY_PATH = OUTPUT_DIR / "italian_memory.json"
SETTINGS_PATH = OUTPUT_DIR / "italian_settings.json"
SESSION_LOG_PATH = OUTPUT_DIR / "italian_web_conversation_log.md"

PIPER_MODEL_PATH = Path("models") / "piper" / "it_IT-paola-medium" / "it_IT-paola-medium.onnx"

WHISPER_MODEL_PATH = Path("models") / "whisper" / "base"
WHISPER_DEVICE = "cpu"
WHISPER_COMPUTE_TYPE = "int8"

MAX_RECENT_MESSAGES = 6
ANALYZER_MAX_TOKENS = 140
DEFAULT_TUTOR_MAX_TOKENS = 190

VOICE_LIMITS = {
    "short": {"max_chars": 80, "max_sentences": 1},
    "medium": {"max_chars": 135, "max_sentences": 2},
    "long": {"max_chars": 190, "max_sentences": 2},
}

TECHNICAL_VOICE_REPLACEMENTS = {
    "machine learning": "apprendimento automatico",
    "Machine Learning": "apprendimento automatico",
    "digital twin": "gemello digitale",
    "Digital Twin": "gemello digitale",
    "AI": "intelligenza artificiale",
    "BMS": "sistema di gestione della batteria",
    "state of charge": "stato di carica",
    "State of Charge": "stato di carica",
    "state of health": "stato di salute",
    "State of Health": "stato di salute",
    "battery management system": "sistema di gestione della batteria",
    "research": "ricerca",
    "dataset": "insieme di dati",
    "datasets": "insiemi di dati",
    "cloud": "nuvola informatica",
    "edge": "dispositivo locale",
    "deep learning": "apprendimento profondo",
    "neural network": "rete neurale",
    "neural networks": "reti neurali",
}

UNSAFE_VOICE_WORDS = [
    "machine learning", "digital twin", "dataset", "cloud", "edge",
    "state of charge", "state of health", "battery management system",
    "bms", "research", "the ", " with ", " and ", " for ",
]

GRAMMAR_TOPIC_KEYWORDS = [
    "presente continuo", "presente", "passato prossimo", "imperfetto", "futuro",
    "articoli", "preposizioni", "verbi", "tempi verbali", "grammatica",
]
