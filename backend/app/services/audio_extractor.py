"""Audio extraction from various sources (YouTube, Spotify, SoundCloud, file upload)."""

from __future__ import annotations

import re
import shutil
import tempfile
from pathlib import Path
from typing import Optional

from ..config import SUPPORTED_AUDIO_FORMATS, UPLOAD_DIR
from ..models.schemas import SourceType


class ExtractionResult:
    """Result of an audio extraction operation."""

    def __init__(
        self,
        audio_path: Path,
        title: str = "Unknown",
        artist: str = "Unknown",
        source: SourceType = SourceType.FILE_UPLOAD,
        duration: Optional[float] = None,
    ):
        self.audio_path = audio_path
        self.title = title
        self.artist = artist
        self.source = source
        self.duration = duration


def detect_source_type(url: str) -> SourceType:
    """Detect the source platform from a URL."""
    url_lower = url.lower()
    if "youtube.com" in url_lower or "youtu.be" in url_lower:
        return SourceType.YOUTUBE
    elif "spotify.com" in url_lower:
        return SourceType.SPOTIFY
    elif "soundcloud.com" in url_lower:
        return SourceType.SOUNDCLOUD
    raise ValueError(f"Unsupported URL: {url}")


def _sanitize_filename(name: str) -> str:
    """Remove unsafe characters from a filename."""
    return re.sub(r'[^\w\s\-.]', '', name).strip()[:100]


async def extract_from_youtube(url: str) -> ExtractionResult:
    """Extract audio from a YouTube URL using yt-dlp."""
    import yt_dlp

    output_dir = UPLOAD_DIR / "youtube"
    output_dir.mkdir(parents=True, exist_ok=True)

    ydl_opts = {
        "format": "bestaudio/best",
        "outtmpl": str(output_dir / "%(title)s.%(ext)s"),
        "postprocessors": [
            {
                "key": "FFmpegExtractAudio",
                "preferredcodec": "wav",
                "preferredquality": "192",
            }
        ],
        "noplaylist": True,
        "quiet": True,
        "no_warnings": True,
    }

    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        info = ydl.extract_info(url, download=True)
        title = info.get("title", "Unknown")
        artist = info.get("artist") or info.get("uploader", "Unknown")
        duration = info.get("duration")

        safe_title = _sanitize_filename(title)
        audio_path = output_dir / f"{safe_title}.wav"

        # yt-dlp may produce a slightly different filename
        if not audio_path.exists():
            wav_files = list(output_dir.glob("*.wav"))
            if wav_files:
                audio_path = max(wav_files, key=lambda p: p.stat().st_mtime)

    return ExtractionResult(
        audio_path=audio_path,
        title=title,
        artist=artist,
        source=SourceType.YOUTUBE,
        duration=duration,
    )


async def extract_from_spotify(url: str) -> ExtractionResult:
    """Extract metadata from Spotify (audio preview only due to DRM).

    Spotify does not provide full audio downloads. This fetches the 30-second
    preview clip and metadata. For full analysis, users should provide
    an audio file or use YouTube/SoundCloud.
    """
    import spotipy
    from spotipy.oauth2 import SpotifyClientCredentials

    from ..config import SPOTIFY_CLIENT_ID, SPOTIFY_CLIENT_SECRET

    if not SPOTIFY_CLIENT_ID or not SPOTIFY_CLIENT_SECRET:
        raise ValueError(
            "Spotify API credentials not configured. Set SPOTIFY_CLIENT_ID and "
            "SPOTIFY_CLIENT_SECRET environment variables."
        )

    sp = spotipy.Spotify(
        auth_manager=SpotifyClientCredentials(
            client_id=SPOTIFY_CLIENT_ID,
            client_secret=SPOTIFY_CLIENT_SECRET,
        )
    )

    # Extract track ID from URL
    track_id_match = re.search(r"track/([a-zA-Z0-9]+)", url)
    if not track_id_match:
        raise ValueError("Invalid Spotify track URL")

    track_id = track_id_match.group(1)
    track = sp.track(track_id)

    title = track.get("name", "Unknown")
    artists = track.get("artists", [])
    artist = artists[0]["name"] if artists else "Unknown"
    duration_ms = track.get("duration_ms", 0)
    preview_url = track.get("preview_url")

    if not preview_url:
        raise ValueError(
            "No audio preview available for this Spotify track. "
            "Try providing a YouTube URL or audio file instead."
        )

    # Download the preview
    import httpx

    output_dir = UPLOAD_DIR / "spotify"
    output_dir.mkdir(parents=True, exist_ok=True)

    safe_title = _sanitize_filename(title)
    audio_path = output_dir / f"{safe_title}_preview.mp3"

    async with httpx.AsyncClient() as client:
        response = await client.get(preview_url)
        response.raise_for_status()
        audio_path.write_bytes(response.content)

    return ExtractionResult(
        audio_path=audio_path,
        title=title,
        artist=artist,
        source=SourceType.SPOTIFY,
        duration=duration_ms / 1000.0,
    )


async def extract_from_soundcloud(url: str) -> ExtractionResult:
    """Extract audio from a SoundCloud URL using yt-dlp."""
    import yt_dlp

    output_dir = UPLOAD_DIR / "soundcloud"
    output_dir.mkdir(parents=True, exist_ok=True)

    ydl_opts = {
        "format": "bestaudio/best",
        "outtmpl": str(output_dir / "%(title)s.%(ext)s"),
        "postprocessors": [
            {
                "key": "FFmpegExtractAudio",
                "preferredcodec": "wav",
                "preferredquality": "192",
            }
        ],
        "quiet": True,
        "no_warnings": True,
    }

    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        info = ydl.extract_info(url, download=True)
        title = info.get("title", "Unknown")
        artist = info.get("uploader", "Unknown")
        duration = info.get("duration")

        safe_title = _sanitize_filename(title)
        audio_path = output_dir / f"{safe_title}.wav"

        if not audio_path.exists():
            wav_files = list(output_dir.glob("*.wav"))
            if wav_files:
                audio_path = max(wav_files, key=lambda p: p.stat().st_mtime)

    return ExtractionResult(
        audio_path=audio_path,
        title=title,
        artist=artist,
        source=SourceType.SOUNDCLOUD,
        duration=duration,
    )


async def save_uploaded_file(
    file_content: bytes,
    filename: str,
) -> ExtractionResult:
    """Save an uploaded audio file to disk."""
    ext = Path(filename).suffix.lower()
    if ext not in SUPPORTED_AUDIO_FORMATS:
        raise ValueError(
            f"Unsupported audio format: {ext}. "
            f"Supported: {', '.join(sorted(SUPPORTED_AUDIO_FORMATS))}"
        )

    output_dir = UPLOAD_DIR / "uploads"
    output_dir.mkdir(parents=True, exist_ok=True)

    safe_name = _sanitize_filename(Path(filename).stem)
    audio_path = output_dir / f"{safe_name}{ext}"

    audio_path.write_bytes(file_content)

    title = Path(filename).stem
    return ExtractionResult(
        audio_path=audio_path,
        title=title,
        artist="Unknown",
        source=SourceType.FILE_UPLOAD,
    )


async def extract_audio(
    url: Optional[str] = None,
    source_type: Optional[SourceType] = None,
    file_content: Optional[bytes] = None,
    filename: Optional[str] = None,
) -> ExtractionResult:
    """Main extraction dispatcher."""
    if file_content and filename:
        return await save_uploaded_file(file_content, filename)

    if not url:
        raise ValueError("Either a URL or file upload is required")

    if source_type is None:
        source_type = detect_source_type(url)

    extractors = {
        SourceType.YOUTUBE: extract_from_youtube,
        SourceType.SPOTIFY: extract_from_spotify,
        SourceType.SOUNDCLOUD: extract_from_soundcloud,
    }

    extractor = extractors.get(source_type)
    if not extractor:
        raise ValueError(f"Unsupported source type: {source_type}")

    return await extractor(url)
