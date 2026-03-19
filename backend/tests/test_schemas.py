"""Tests for Pydantic schema models."""

import pytest
from backend.app.models.schemas import (
    AnalysisStatus,
    ExportRequest,
    FullAnalysisResult,
    GenreAnalysis,
    InstrumentDetection,
    KeyAnalysis,
    LyricalAnalysis,
    MoodAnalysis,
    SourceType,
    SpectralFeatures,
    SongStructure,
    TempoAnalysis,
    WaveformData,
)


def _make_full_result(**overrides) -> FullAnalysisResult:
    defaults = dict(
        title="Test Track",
        artist="Test Artist",
        source=SourceType.FILE_UPLOAD,
        duration=180.0,
        tempo=TempoAnalysis(bpm=120.0, time_signature="4/4", tempo_stability=0.9),
        key=KeyAnalysis(key="C", scale="major", confidence=0.85),
        genre=GenreAnalysis(
            primary_genre="pop",
            genre_scores={"pop": 0.7, "rock": 0.2, "electronic": 0.1},
            subgenre_hints=[],
        ),
        instruments=InstrumentDetection(
            detected_instruments=["vocals", "drums", "bass", "piano"],
            instrument_scores={"vocals": 0.9, "drums": 0.8, "bass": 0.75, "piano": 0.6},
        ),
        mood=MoodAnalysis(
            primary_mood="happy",
            mood_scores={"happy": 0.8, "energetic": 0.5},
            energy_level=0.75,
            valence=0.8,
        ),
        structure=SongStructure(
            sections=[
                {"label": "intro", "start": 0, "end": 15},
                {"label": "verse", "start": 15, "end": 60},
                {"label": "chorus", "start": 60, "end": 90},
            ],
            total_duration=180.0,
            structure_pattern="ABABCB",
        ),
        lyrics=LyricalAnalysis(
            themes=["love", "hope"],
            narrative_arc="Rising",
            emotional_tone="positive",
            topic_summary="A song about love",
            has_vocals=True,
        ),
        spectral=SpectralFeatures(
            spectral_centroid_mean=2500.0,
            spectral_bandwidth_mean=1200.0,
            spectral_rolloff_mean=4000.0,
            zero_crossing_rate_mean=0.05,
            mfcc_means=[1.0, -2.0, 3.0],
        ),
        waveform=WaveformData(
            waveform_peaks=[0.1, 0.5, 0.9, 0.7, 0.3],
            duration=180.0,
            sample_rate=22050,
        ),
        suno_prompt="A bright and positive pop track.",
    )
    defaults.update(overrides)
    return FullAnalysisResult(**defaults)


class TestSourceType:
    def test_values(self):
        assert SourceType.YOUTUBE == "youtube"
        assert SourceType.SPOTIFY == "spotify"
        assert SourceType.SOUNDCLOUD == "soundcloud"
        assert SourceType.FILE_UPLOAD == "file_upload"

    def test_from_string(self):
        assert SourceType("youtube") == SourceType.YOUTUBE


class TestTempoAnalysis:
    def test_basic_creation(self):
        tempo = TempoAnalysis(bpm=128.0)
        assert tempo.bpm == 128.0
        assert tempo.time_signature == "4/4"
        assert tempo.tempo_stability == 0.0
        assert tempo.tempo_variations == []

    def test_full_creation(self):
        tempo = TempoAnalysis(
            bpm=90.0,
            time_signature="3/4",
            tempo_stability=0.95,
            tempo_variations=[{"time": 30, "bpm": 92}],
        )
        assert tempo.bpm == 90.0
        assert tempo.time_signature == "3/4"
        assert tempo.tempo_stability == 0.95
        assert len(tempo.tempo_variations) == 1


class TestKeyAnalysis:
    def test_basic_creation(self):
        key = KeyAnalysis(key="G", scale="minor")
        assert key.key == "G"
        assert key.scale == "minor"
        assert key.confidence == 0.0
        assert key.secondary_key is None

    def test_with_secondary_key(self):
        key = KeyAnalysis(key="A", scale="major", confidence=0.9, secondary_key="F#")
        assert key.secondary_key == "F#"


class TestGenreAnalysis:
    def test_basic_creation(self):
        genre = GenreAnalysis(primary_genre="rock")
        assert genre.primary_genre == "rock"
        assert genre.genre_scores == {}
        assert genre.subgenre_hints == []

    def test_with_scores(self):
        genre = GenreAnalysis(
            primary_genre="jazz",
            genre_scores={"jazz": 0.8, "blues": 0.15},
            subgenre_hints=["bebop"],
        )
        assert genre.genre_scores["jazz"] == 0.8
        assert "bebop" in genre.subgenre_hints


class TestAnalysisStatus:
    def test_defaults(self):
        status = AnalysisStatus(task_id="abc123")
        assert status.task_id == "abc123"
        assert status.status == "pending"
        assert status.progress == 0.0
        assert status.current_step == ""
        assert status.result is None
        assert status.error is None

    def test_with_error(self):
        status = AnalysisStatus(task_id="xyz", status="error", error="Something failed")
        assert status.status == "error"
        assert status.error == "Something failed"

    def test_with_result(self):
        result = _make_full_result()
        status = AnalysisStatus(
            task_id="done123",
            status="complete",
            progress=100.0,
            result=result,
        )
        assert status.status == "complete"
        assert status.result is not None
        assert status.result.title == "Test Track"


class TestExportRequest:
    def test_defaults(self):
        req = ExportRequest(task_id="abc")
        assert req.task_id == "abc"
        assert req.format == "pdf"

    def test_custom_format(self):
        req = ExportRequest(task_id="abc", format="suno")
        assert req.format == "suno"


class TestFullAnalysisResult:
    def test_creation(self):
        result = _make_full_result()
        assert result.title == "Test Track"
        assert result.artist == "Test Artist"
        assert result.duration == 180.0

    def test_default_source(self):
        result = _make_full_result()
        assert result.source == SourceType.FILE_UPLOAD

    def test_serialization(self):
        result = _make_full_result()
        data = result.model_dump()
        assert data["title"] == "Test Track"
        assert data["tempo"]["bpm"] == 120.0
        assert data["key"]["key"] == "C"
