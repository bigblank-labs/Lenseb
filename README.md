# Lenseb — Music Analysis & Suno Prompt Generator

A full-stack application that analyzes music from multiple sources and generates comprehensive analysis reports, including Suno AI prompts for music recreation.

## Features

- **Multi-source input**: YouTube URL, Spotify URL, SoundCloud URL, or direct audio file upload
- **Audio analysis**: BPM/tempo, key & scale, genre classification, instrument detection, mood profiling, song structure mapping
- **Lyrical analysis**: Vocal detection with thematic analysis hooks
- **Visualizations**: Waveform display, instrument timeline, tempo graph, mood timeline, song structure map
- **Export**: PDF report, plain text report, Suno AI prompt generation
- **Drag-and-drop** file upload with real-time processing feedback

## Project Structure

```
Lenseb/
├── backend/
│   ├── app/
│   │   ├── main.py              # FastAPI entry point
│   │   ├── config.py            # App configuration
│   │   ├── models/
│   │   │   └── schemas.py       # Pydantic data models
│   │   ├── routers/
│   │   │   └── analysis.py      # API endpoints
│   │   ├── services/
│   │   │   ├── audio_analyzer.py  # Core audio analysis engine
│   │   │   ├── audio_extractor.py # Source extraction (YT, Spotify, SC)
│   │   │   ├── pdf_report.py      # PDF report generation
│   │   │   └── suno_prompt.py     # Suno AI prompt generation
│   │   └── utils/
│   └── tests/
├── frontend/
│   ├── templates/
│   │   └── index.html           # Main UI
│   └── static/
│       ├── css/style.css        # Styles
│       └── js/app.js            # Frontend logic
├── models/                      # ML model configs
├── output/                      # Generated reports & uploads
├── requirements.txt
└── README.md
```

## Setup

### Prerequisites

- Python 3.10+
- FFmpeg (required for audio processing and extraction)

### Installation

```bash
# Clone the repository
git clone <repo-url>
cd Lenseb

# Create virtual environment
python -m venv venv
source venv/bin/activate  # Linux/macOS
# venv\Scripts\activate   # Windows

# Install dependencies
pip install -r requirements.txt
```

### Environment Variables (optional)

For Spotify URL support, set these environment variables:

```bash
export SPOTIFY_CLIENT_ID="your_spotify_client_id"
export SPOTIFY_CLIENT_SECRET="your_spotify_client_secret"
```

### Running

```bash
# Start the server
uvicorn backend.app.main:app --reload --host 0.0.0.0 --port 8000
```

Then open http://localhost:8000 in your browser.

## API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/analyze/url` | Start analysis from a URL |
| POST | `/api/analyze/upload` | Start analysis from file upload |
| GET | `/api/status/{task_id}` | Check analysis progress |
| GET | `/api/result/{task_id}` | Get completed analysis results |
| POST | `/api/export/pdf` | Generate PDF report |
| POST | `/api/export/text` | Generate text report |
| POST | `/api/export/suno` | Get Suno AI prompt |

## Analysis Capabilities

### Tempo & Rhythm
- BPM detection with segment-level tempo tracking
- Tempo stability measurement
- Time signature estimation

### Key & Scale
- Key detection using Krumhansl-Schmuckler profiles
- Major/minor scale classification
- Secondary/relative key identification

### Genre Classification
- Feature-based heuristic scoring across 15 genres
- Subgenre hint detection
- Multi-genre scoring with confidence percentages

### Instrument Detection
- Spectral band energy analysis for 15 instrument categories
- Harmonic/percussive separation for accuracy refinement
- Instrument activity timeline

### Mood Analysis
- 12-mood scoring model (energetic, melancholic, chill, aggressive, etc.)
- Energy and valence metrics
- Mood change tracking over song duration

### Song Structure
- Self-similarity matrix with checkerboard kernel novelty detection
- Section labeling (intro, verse, chorus, bridge, outro, etc.)
- Structure pattern generation (ABABCB format)

### Export Formats
- **PDF**: Full report with tables, charts, and styling
- **Text**: Clean plaintext report with ASCII bar charts
- **Suno Prompt**: Natural-language prompt for Suno AI music generation

## Technical Notes

- Audio analysis uses librosa for feature extraction and scipy for signal processing
- Genre and mood classification use feature-based heuristics; for production use, swap in trained ML models
- Vocal detection uses harmonic/percussive source separation
- Lyrical theme extraction requires integration with a speech-to-text service (e.g., OpenAI Whisper) — the current implementation detects vocal presence only
- Spotify extraction is limited to 30-second preview clips due to DRM
- YouTube and SoundCloud extraction uses yt-dlp
