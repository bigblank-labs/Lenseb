"""Tests for Suno AI prompt generation."""

import pytest
from backend.app.models.schemas import (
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
from backend.app.services.suno_prompt import generate_suno_prompt


def _make_result(
    genre="pop",
    subgenre_hints=None,
    genre_scores=None,
    bpm=120.0,
    key="C",
    scale="major",
    primary_mood="happy",
    energy_level=0.75,
    valence=0.8,
    instruments=None,
    has_vocals=True,
    structure_pattern="ABABCB",
) -> FullAnalysisResult:
    return FullAnalysisResult(
        title="Test",
        artist="Artist",
        source=SourceType.FILE_UPLOAD,
        duration=180.0,
        tempo=TempoAnalysis(bpm=bpm),
        key=KeyAnalysis(key=key, scale=scale, confidence=0.9),
        genre=GenreAnalysis(
            primary_genre=genre,
            genre_scores=genre_scores or {genre: 0.8},
            subgenre_hints=subgenre_hints or [],
        ),
        instruments=InstrumentDetection(
            detected_instruments=instruments or ["vocals", "drums", "bass"],
            instrument_scores={},
        ),
        mood=MoodAnalysis(
            primary_mood=primary_mood,
            mood_scores={primary_mood: 0.8},
            energy_level=energy_level,
            valence=valence,
        ),
        structure=SongStructure(structure_pattern=structure_pattern, total_duration=180.0),
        lyrics=LyricalAnalysis(has_vocals=has_vocals),
        spectral=SpectralFeatures(),
        waveform=WaveformData(),
        suno_prompt="",
    )


class TestGenerateSunoPrompt:
    def test_returns_string(self):
        result = _make_result()
        prompt = generate_suno_prompt(result)
        assert isinstance(prompt, str)
        assert len(prompt) > 0

    def test_ends_with_period(self):
        result = _make_result()
        prompt = generate_suno_prompt(result)
        assert prompt.endswith(".")

    def test_includes_genre(self):
        result = _make_result(genre="jazz")
        prompt = generate_suno_prompt(result)
        assert "jazz" in prompt.lower()

    def test_includes_key(self):
        result = _make_result(key="G", scale="minor")
        prompt = generate_suno_prompt(result)
        assert "G" in prompt
        assert "minor" in prompt

    def test_includes_mood(self):
        result = _make_result(primary_mood="melancholic")
        prompt = generate_suno_prompt(result)
        assert "melancholic" in prompt

    def test_slow_tempo(self):
        result = _make_result(bpm=60.0)
        prompt = generate_suno_prompt(result)
        assert "slow tempo" in prompt
        assert "60" in prompt

    def test_moderate_tempo(self):
        result = _make_result(bpm=95.0)
        prompt = generate_suno_prompt(result)
        assert "moderate tempo" in prompt

    def test_upbeat_tempo(self):
        result = _make_result(bpm=125.0)
        prompt = generate_suno_prompt(result)
        assert "upbeat tempo" in prompt

    def test_fast_tempo(self):
        result = _make_result(bpm=160.0)
        prompt = generate_suno_prompt(result)
        assert "fast tempo" in prompt

    def test_high_energy(self):
        result = _make_result(energy_level=0.9)
        prompt = generate_suno_prompt(result)
        assert "high energy" in prompt

    def test_moderate_energy(self):
        result = _make_result(energy_level=0.5)
        prompt = generate_suno_prompt(result)
        assert "moderate energy" in prompt

    def test_low_energy(self):
        result = _make_result(energy_level=0.2)
        prompt = generate_suno_prompt(result)
        assert "low energy" in prompt

    def test_bright_feel_high_valence(self):
        result = _make_result(valence=0.9)
        prompt = generate_suno_prompt(result)
        assert "bright and positive" in prompt

    def test_balanced_feel_mid_valence(self):
        result = _make_result(valence=0.5)
        prompt = generate_suno_prompt(result)
        assert "balanced and dynamic" in prompt

    def test_moody_feel_low_valence(self):
        result = _make_result(valence=0.2)
        prompt = generate_suno_prompt(result)
        assert "moody and atmospheric" in prompt

    def test_with_vocals(self):
        result = _make_result(has_vocals=True)
        prompt = generate_suno_prompt(result)
        assert "with vocals" in prompt

    def test_instrumental(self):
        result = _make_result(has_vocals=False)
        prompt = generate_suno_prompt(result)
        assert "instrumental" in prompt

    def test_includes_instruments(self):
        result = _make_result(instruments=["piano", "violin", "cello"])
        prompt = generate_suno_prompt(result)
        assert "piano" in prompt

    def test_structure_pattern_included(self):
        result = _make_result(structure_pattern="ABAB")
        prompt = generate_suno_prompt(result)
        assert "ABAB" in prompt

    def test_complex_structure_not_included(self):
        # Patterns with more than 4 unique chars should be omitted
        result = _make_result(structure_pattern="ABCDEF")
        prompt = generate_suno_prompt(result)
        assert "ABCDEF" not in prompt

    def test_empty_structure_pattern(self):
        result = _make_result(structure_pattern="")
        prompt = generate_suno_prompt(result)
        assert isinstance(prompt, str)

    def test_with_subgenre_hints(self):
        result = _make_result(genre="rock", subgenre_hints=["punk", "grunge"])
        prompt = generate_suno_prompt(result)
        assert "rock" in prompt.lower()
        assert "punk" in prompt.lower() or "grunge" in prompt.lower()

    def test_multiple_genre_scores(self):
        scores = {"electronic": 0.6, "pop": 0.3, "ambient": 0.1}
        result = _make_result(genre="electronic", genre_scores=scores, subgenre_hints=[])
        prompt = generate_suno_prompt(result)
        assert isinstance(prompt, str)

    def test_max_six_instruments(self):
        many_instruments = ["piano", "guitar", "bass", "drums", "violin", "cello", "trumpet"]
        result = _make_result(instruments=many_instruments)
        prompt = generate_suno_prompt(result)
        # The 7th instrument (trumpet) should not appear
        assert "trumpet" not in prompt
