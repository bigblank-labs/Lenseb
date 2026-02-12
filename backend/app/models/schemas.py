"""Pydantic models for API request/response schemas."""

from __future__ import annotations

from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field


class SourceType(str, Enum):
    YOUTUBE = "youtube"
    SPOTIFY = "spotify"
    SOUNDCLOUD = "soundcloud"
    FILE_UPLOAD = "file_upload"


class AnalysisRequest(BaseModel):
    url: Optional[str] = Field(None, description="URL from YouTube, Spotify, or SoundCloud")
    source_type: Optional[SourceType] = Field(None, description="Source platform type")


class TempoAnalysis(BaseModel):
    bpm: float = Field(..., description="Beats per minute")
    time_signature: str = Field(default="4/4", description="Estimated time signature")
    tempo_stability: float = Field(
        default=0.0, description="How stable the tempo is (0-1)"
    )
    tempo_variations: list[dict] = Field(
        default_factory=list,
        description="Tempo changes over time",
    )


class KeyAnalysis(BaseModel):
    key: str = Field(..., description="Musical key (e.g. C, D#)")
    scale: str = Field(..., description="Scale type (major/minor)")
    confidence: float = Field(default=0.0, description="Confidence score 0-1")
    secondary_key: Optional[str] = Field(
        None, description="Secondary/relative key if detected"
    )


class GenreAnalysis(BaseModel):
    primary_genre: str = Field(..., description="Most likely genre")
    genre_scores: dict[str, float] = Field(
        default_factory=dict,
        description="Confidence scores for each genre",
    )
    subgenre_hints: list[str] = Field(
        default_factory=list, description="Possible subgenre indicators"
    )


class InstrumentDetection(BaseModel):
    detected_instruments: list[str] = Field(
        default_factory=list, description="List of detected instruments"
    )
    instrument_scores: dict[str, float] = Field(
        default_factory=dict,
        description="Confidence scores for each instrument",
    )
    instrument_timeline: list[dict] = Field(
        default_factory=list,
        description="When each instrument appears in the song",
    )


class MoodAnalysis(BaseModel):
    primary_mood: str = Field(..., description="Dominant mood")
    mood_scores: dict[str, float] = Field(
        default_factory=dict, description="Scores for each mood"
    )
    energy_level: float = Field(default=0.5, description="Energy level 0-1")
    valence: float = Field(
        default=0.5, description="Musical positiveness 0-1"
    )
    mood_timeline: list[dict] = Field(
        default_factory=list,
        description="Mood changes over time",
    )


class SongStructure(BaseModel):
    sections: list[dict] = Field(
        default_factory=list,
        description="List of song sections with timestamps",
    )
    total_duration: float = Field(default=0.0, description="Total duration in seconds")
    structure_pattern: str = Field(
        default="", description="Pattern like ABABCB"
    )


class LyricalAnalysis(BaseModel):
    themes: list[str] = Field(
        default_factory=list, description="Main lyrical themes"
    )
    narrative_arc: str = Field(
        default="", description="Description of the story/narrative arc"
    )
    emotional_tone: str = Field(
        default="", description="Overall emotional tone of lyrics"
    )
    topic_summary: str = Field(
        default="",
        description="Brief summary of what the lyrics are about",
    )
    has_vocals: bool = Field(default=True, description="Whether vocals were detected")


class SpectralFeatures(BaseModel):
    spectral_centroid_mean: float = Field(default=0.0)
    spectral_bandwidth_mean: float = Field(default=0.0)
    spectral_rolloff_mean: float = Field(default=0.0)
    zero_crossing_rate_mean: float = Field(default=0.0)
    mfcc_means: list[float] = Field(default_factory=list)


class WaveformData(BaseModel):
    waveform_peaks: list[float] = Field(
        default_factory=list,
        description="Downsampled waveform peaks for visualization",
    )
    duration: float = Field(default=0.0, description="Duration in seconds")
    sample_rate: int = Field(default=22050)


class FullAnalysisResult(BaseModel):
    title: str = Field(default="Unknown", description="Track title")
    artist: str = Field(default="Unknown", description="Artist name")
    source: SourceType = Field(default=SourceType.FILE_UPLOAD)
    duration: float = Field(default=0.0, description="Duration in seconds")
    tempo: TempoAnalysis
    key: KeyAnalysis
    genre: GenreAnalysis
    instruments: InstrumentDetection
    mood: MoodAnalysis
    structure: SongStructure
    lyrics: LyricalAnalysis
    spectral: SpectralFeatures
    waveform: WaveformData
    suno_prompt: str = Field(
        default="", description="Generated Suno AI prompt"
    )


class AnalysisStatus(BaseModel):
    task_id: str
    status: str = Field(default="pending", description="pending|processing|complete|error")
    progress: float = Field(default=0.0, description="Progress 0-100")
    current_step: str = Field(default="", description="Current processing step")
    result: Optional[FullAnalysisResult] = None
    error: Optional[str] = None


class ExportRequest(BaseModel):
    task_id: str
    format: str = Field(default="pdf", description="pdf|text|suno")
