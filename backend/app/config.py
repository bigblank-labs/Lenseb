"""Application configuration."""

import os
from pathlib import Path

# Base paths
BASE_DIR = Path(__file__).resolve().parent.parent.parent
UPLOAD_DIR = BASE_DIR / "output" / "uploads"
REPORTS_DIR = BASE_DIR / "output" / "reports"
MODELS_DIR = BASE_DIR / "models"

# Ensure directories exist
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
REPORTS_DIR.mkdir(parents=True, exist_ok=True)

# Audio settings
MAX_UPLOAD_SIZE_MB = 100
SUPPORTED_AUDIO_FORMATS = {".mp3", ".wav", ".flac", ".ogg", ".m4a", ".aac", ".wma"}
SAMPLE_RATE = 22050
HOP_LENGTH = 512

# External API keys (set via environment variables)
SPOTIFY_CLIENT_ID = os.getenv("SPOTIFY_CLIENT_ID", "")
SPOTIFY_CLIENT_SECRET = os.getenv("SPOTIFY_CLIENT_SECRET", "")

# Processing settings
MAX_AUDIO_DURATION_SECONDS = 600  # 10 minutes max
ANALYSIS_SEGMENT_DURATION = 30  # seconds per analysis segment

# Genre labels used by the classifier
GENRE_LABELS = [
    "blues", "classical", "country", "disco", "hiphop",
    "jazz", "metal", "pop", "reggae", "rock",
    "electronic", "folk", "rnb", "latin", "indie",
]

# Mood labels
MOOD_LABELS = [
    "energetic", "melancholic", "chill", "aggressive",
    "happy", "dark", "uplifting", "romantic",
    "mysterious", "nostalgic", "triumphant", "peaceful",
]

# Instrument labels
INSTRUMENT_LABELS = [
    "vocals", "drums", "bass", "electric_guitar", "acoustic_guitar",
    "piano", "synthesizer", "strings", "brass", "woodwinds",
    "percussion", "organ", "harmonica", "saxophone", "violin",
]

# Song structure labels
STRUCTURE_LABELS = [
    "intro", "verse", "pre-chorus", "chorus", "bridge",
    "instrumental", "outro", "breakdown", "drop", "interlude",
]

# Key names
KEY_NAMES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
SCALE_TYPES = ["major", "minor"]
