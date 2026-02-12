"""Core audio analysis engine using librosa."""

from __future__ import annotations

from pathlib import Path
from typing import Optional

import librosa
import numpy as np

from ..config import (
    GENRE_LABELS,
    HOP_LENGTH,
    INSTRUMENT_LABELS,
    KEY_NAMES,
    MOOD_LABELS,
    SAMPLE_RATE,
    SCALE_TYPES,
    STRUCTURE_LABELS,
)
from ..models.schemas import (
    GenreAnalysis,
    InstrumentDetection,
    KeyAnalysis,
    LyricalAnalysis,
    MoodAnalysis,
    SongStructure,
    SpectralFeatures,
    TempoAnalysis,
    WaveformData,
)


class AudioAnalyzer:
    """Analyzes audio files to extract musical characteristics."""

    def __init__(self, audio_path: Path, sr: int = SAMPLE_RATE):
        self.audio_path = audio_path
        self.sr = sr
        self.y: Optional[np.ndarray] = None
        self.duration: float = 0.0

    def load(self) -> None:
        """Load the audio file."""
        self.y, self.sr = librosa.load(str(self.audio_path), sr=self.sr)
        self.duration = librosa.get_duration(y=self.y, sr=self.sr)

    def analyze_tempo(self) -> TempoAnalysis:
        """Analyze tempo/BPM and rhythm characteristics."""
        tempo, beat_frames = librosa.beat.beat_track(y=self.y, sr=self.sr)
        if isinstance(tempo, np.ndarray):
            tempo = float(tempo[0])
        else:
            tempo = float(tempo)

        beat_times = librosa.frames_to_time(beat_frames, sr=self.sr)

        # Compute tempo stability from beat intervals
        if len(beat_times) > 1:
            intervals = np.diff(beat_times)
            stability = 1.0 - min(float(np.std(intervals) / (np.mean(intervals) + 1e-6)), 1.0)
        else:
            stability = 0.5

        # Estimate time signature from beat strength pattern
        onset_env = librosa.onset.onset_strength(y=self.y, sr=self.sr)
        tempogram = librosa.feature.tempogram(onset_envelope=onset_env, sr=self.sr)
        time_sig = "4/4"  # Default; more sophisticated detection would use tempogram peaks

        # Compute tempo over segments for variation tracking
        segment_duration = 10  # seconds
        num_segments = max(1, int(self.duration / segment_duration))
        tempo_variations = []
        samples_per_segment = int(segment_duration * self.sr)

        for i in range(num_segments):
            start = i * samples_per_segment
            end = min(start + samples_per_segment, len(self.y))
            segment = self.y[start:end]
            if len(segment) > self.sr:
                seg_tempo, _ = librosa.beat.beat_track(y=segment, sr=self.sr)
                if isinstance(seg_tempo, np.ndarray):
                    seg_tempo = float(seg_tempo[0])
                else:
                    seg_tempo = float(seg_tempo)
                tempo_variations.append({
                    "time_start": round(i * segment_duration, 1),
                    "time_end": round(min((i + 1) * segment_duration, self.duration), 1),
                    "bpm": round(seg_tempo, 1),
                })

        return TempoAnalysis(
            bpm=round(tempo, 1),
            time_signature=time_sig,
            tempo_stability=round(stability, 3),
            tempo_variations=tempo_variations,
        )

    def analyze_key(self) -> KeyAnalysis:
        """Detect musical key and scale using chroma features."""
        chroma = librosa.feature.chroma_cqt(y=self.y, sr=self.sr)
        chroma_mean = np.mean(chroma, axis=1)

        # Krumhansl-Schmuckler key profiles
        major_profile = np.array([6.35, 2.23, 3.48, 2.33, 4.38, 4.09,
                                   2.52, 5.19, 2.39, 3.66, 2.29, 2.88])
        minor_profile = np.array([6.33, 2.68, 3.52, 5.38, 2.60, 3.53,
                                   2.54, 4.75, 3.98, 2.69, 3.34, 3.17])

        best_corr = -1.0
        best_key_idx = 0
        best_scale = "major"

        for i in range(12):
            rotated = np.roll(chroma_mean, -i)
            corr_major = float(np.corrcoef(rotated, major_profile)[0, 1])
            corr_minor = float(np.corrcoef(rotated, minor_profile)[0, 1])

            if corr_major > best_corr:
                best_corr = corr_major
                best_key_idx = i
                best_scale = "major"
            if corr_minor > best_corr:
                best_corr = corr_minor
                best_key_idx = i
                best_scale = "minor"

        key_name = KEY_NAMES[best_key_idx]
        confidence = max(0.0, min(1.0, (best_corr + 1.0) / 2.0))

        # Find relative/secondary key
        if best_scale == "major":
            secondary_idx = (best_key_idx + 9) % 12  # relative minor
            secondary_key = f"{KEY_NAMES[secondary_idx]} minor"
        else:
            secondary_idx = (best_key_idx + 3) % 12  # relative major
            secondary_key = f"{KEY_NAMES[secondary_idx]} major"

        return KeyAnalysis(
            key=key_name,
            scale=best_scale,
            confidence=round(confidence, 3),
            secondary_key=secondary_key,
        )

    def analyze_genre(self) -> GenreAnalysis:
        """Classify genre using spectral features and heuristics.

        Uses a feature-based approach: extracts MFCCs, spectral contrast,
        chroma, and tempo to compute similarity scores against genre profiles.
        """
        # Extract features
        mfccs = librosa.feature.mfcc(y=self.y, sr=self.sr, n_mfcc=20)
        mfcc_mean = np.mean(mfccs, axis=1)
        mfcc_var = np.var(mfccs, axis=1)

        spectral_contrast = librosa.feature.spectral_contrast(y=self.y, sr=self.sr)
        contrast_mean = np.mean(spectral_contrast, axis=1)

        spectral_centroid = np.mean(librosa.feature.spectral_centroid(y=self.y, sr=self.sr))
        spectral_rolloff = np.mean(librosa.feature.spectral_rolloff(y=self.y, sr=self.sr))
        zcr = np.mean(librosa.feature.zero_crossing_rate(self.y))

        tempo, _ = librosa.beat.beat_track(y=self.y, sr=self.sr)
        if isinstance(tempo, np.ndarray):
            tempo = float(tempo[0])
        else:
            tempo = float(tempo)

        rms = float(np.mean(librosa.feature.rms(y=self.y)))

        # Feature-based genre scoring heuristics
        # These are simplified heuristic profiles; a real system would use trained models
        scores: dict[str, float] = {}

        centroid_norm = float(spectral_centroid) / (self.sr / 2)
        rolloff_norm = float(spectral_rolloff) / (self.sr / 2)

        # Electronic: high centroid, steady tempo, high energy
        scores["electronic"] = (
            0.3 * centroid_norm
            + 0.2 * (1.0 if 120 <= tempo <= 150 else 0.3)
            + 0.2 * min(rms * 5, 1.0)
            + 0.3 * rolloff_norm
        )

        # Rock: mid-high energy, mid tempo, moderate zcr
        scores["rock"] = (
            0.3 * min(rms * 4, 1.0)
            + 0.2 * (1.0 if 100 <= tempo <= 140 else 0.3)
            + 0.2 * min(float(zcr) * 10, 1.0)
            + 0.3 * (1.0 - abs(centroid_norm - 0.4))
        )

        # Metal: very high energy, high zcr, high centroid
        scores["metal"] = (
            0.35 * min(rms * 6, 1.0)
            + 0.25 * min(float(zcr) * 15, 1.0)
            + 0.2 * centroid_norm
            + 0.2 * (1.0 if tempo >= 120 else 0.3)
        )

        # Jazz: moderate energy, complex harmonics, varied tempo
        scores["jazz"] = (
            0.3 * (1.0 - abs(rms * 3 - 0.5))
            + 0.3 * float(np.mean(contrast_mean))
            + 0.2 * float(np.std(mfcc_mean[:8]) / (np.mean(np.abs(mfcc_mean[:8])) + 1e-6))
            + 0.2 * (1.0 if 80 <= tempo <= 130 else 0.3)
        )

        # Classical: low zcr, wide dynamic range, low centroid
        scores["classical"] = (
            0.3 * (1.0 - centroid_norm)
            + 0.25 * (1.0 - min(float(zcr) * 10, 1.0))
            + 0.25 * float(np.std(librosa.feature.rms(y=self.y))) * 10
            + 0.2 * (1.0 if 60 <= tempo <= 120 else 0.3)
        )

        # Hip-hop: strong bass, steady beat, moderate tempo
        scores["hiphop"] = (
            0.3 * float(np.mean(contrast_mean[:2]))
            + 0.3 * (1.0 if 70 <= tempo <= 110 else 0.3)
            + 0.2 * (1.0 - centroid_norm)
            + 0.2 * min(rms * 4, 1.0)
        )

        # Pop: moderate everything, catchy tempo
        scores["pop"] = (
            0.25 * (1.0 if 100 <= tempo <= 130 else 0.3)
            + 0.25 * (1.0 - abs(centroid_norm - 0.35))
            + 0.25 * min(rms * 3, 1.0)
            + 0.25 * (1.0 - float(np.std(mfcc_var[:5])) / (float(np.mean(mfcc_var[:5])) + 1e-6))
        )

        # Blues: moderate tempo, expressive dynamics
        scores["blues"] = (
            0.3 * (1.0 if 70 <= tempo <= 120 else 0.3)
            + 0.25 * (1.0 - abs(rms * 3 - 0.4))
            + 0.25 * float(np.std(librosa.feature.rms(y=self.y))) * 8
            + 0.2 * (1.0 - abs(centroid_norm - 0.3))
        )

        # Country: moderate tempo, mid centroid
        scores["country"] = (
            0.3 * (1.0 if 90 <= tempo <= 130 else 0.3)
            + 0.3 * (1.0 - abs(centroid_norm - 0.35))
            + 0.2 * min(rms * 3, 1.0)
            + 0.2 * (1.0 - rolloff_norm * 0.5)
        )

        # R&B: smooth, mid-low tempo, moderate energy
        scores["rnb"] = (
            0.3 * (1.0 if 70 <= tempo <= 110 else 0.3)
            + 0.25 * (1.0 - abs(centroid_norm - 0.3))
            + 0.25 * (1.0 - min(float(zcr) * 10, 1.0))
            + 0.2 * min(rms * 3, 1.0)
        )

        # Reggae: offbeat, moderate tempo
        scores["reggae"] = (
            0.35 * (1.0 if 70 <= tempo <= 100 else 0.2)
            + 0.25 * (1.0 - centroid_norm)
            + 0.2 * min(rms * 3, 1.0)
            + 0.2 * (1.0 - rolloff_norm)
        )

        # Folk/indie: acoustic feel, moderate dynamics
        scores["folk"] = (
            0.3 * (1.0 - centroid_norm * 0.8)
            + 0.25 * (1.0 if 80 <= tempo <= 130 else 0.3)
            + 0.25 * (1.0 - min(float(zcr) * 8, 1.0))
            + 0.2 * (1.0 - min(rms * 5, 1.0))
        )

        scores["indie"] = scores.get("folk", 0.3) * 0.8 + scores.get("rock", 0.3) * 0.2

        scores["disco"] = (
            0.35 * (1.0 if 110 <= tempo <= 135 else 0.2)
            + 0.25 * min(rms * 4, 1.0)
            + 0.2 * centroid_norm
            + 0.2 * rolloff_norm
        )

        scores["latin"] = (
            0.3 * (1.0 if 90 <= tempo <= 130 else 0.3)
            + 0.25 * min(rms * 3, 1.0)
            + 0.25 * (1.0 - abs(centroid_norm - 0.35))
            + 0.2 * float(np.mean(contrast_mean[2:5]))
        )

        # Normalize scores
        total = sum(scores.values()) + 1e-6
        scores = {k: round(v / total, 4) for k, v in scores.items()}

        primary = max(scores, key=scores.get)

        # Generate subgenre hints
        subgenre_hints = []
        if tempo > 140 and scores.get("electronic", 0) > 0.1:
            subgenre_hints.append("drum and bass / fast electronic")
        if tempo < 80 and scores.get("hiphop", 0) > 0.1:
            subgenre_hints.append("lo-fi hip hop")
        if scores.get("rock", 0) > 0.08 and scores.get("electronic", 0) > 0.08:
            subgenre_hints.append("synth-rock / electronic rock")

        return GenreAnalysis(
            primary_genre=primary,
            genre_scores=scores,
            subgenre_hints=subgenre_hints,
        )

    def analyze_instruments(self) -> InstrumentDetection:
        """Detect instruments using spectral analysis heuristics.

        Uses frequency band energy analysis to estimate instrument presence.
        """
        # Compute spectrogram
        S = np.abs(librosa.stft(self.y, hop_length=HOP_LENGTH))
        freqs = librosa.fft_frequencies(sr=self.sr)

        # Define frequency bands for different instruments (Hz)
        instrument_bands = {
            "bass": (30, 250),
            "drums": (20, 200),  # Kick + some low toms
            "percussion": (200, 800),  # Snare, hi-hat region
            "acoustic_guitar": (80, 1200),
            "electric_guitar": (80, 5000),
            "piano": (27, 4200),
            "vocals": (80, 1100),
            "synthesizer": (100, 8000),
            "strings": (200, 4000),
            "brass": (150, 6000),
            "woodwinds": (250, 4000),
            "organ": (60, 6000),
            "harmonica": (300, 3000),
            "saxophone": (100, 3000),
            "violin": (200, 3500),
        }

        scores: dict[str, float] = {}
        rms_total = float(np.mean(S ** 2)) + 1e-10

        for instrument, (lo, hi) in instrument_bands.items():
            band_mask = (freqs >= lo) & (freqs <= hi)
            if np.any(band_mask):
                band_energy = float(np.mean(S[band_mask, :] ** 2))
                scores[instrument] = min(band_energy / rms_total, 1.0)
            else:
                scores[instrument] = 0.0

        # Use harmonic/percussive separation to refine
        y_harm, y_perc = librosa.effects.hpss(self.y)
        harm_energy = float(np.mean(y_harm ** 2))
        perc_energy = float(np.mean(y_perc ** 2))
        total_energy = harm_energy + perc_energy + 1e-10

        perc_ratio = perc_energy / total_energy
        harm_ratio = harm_energy / total_energy

        # Boost percussion-related instruments if percussive energy is high
        if perc_ratio > 0.3:
            scores["drums"] = min(scores.get("drums", 0) * 1.5, 1.0)
            scores["percussion"] = min(scores.get("percussion", 0) * 1.3, 1.0)

        # Boost harmonic instruments if harmonic energy is high
        if harm_ratio > 0.6:
            for inst in ["piano", "strings", "vocals", "acoustic_guitar"]:
                scores[inst] = min(scores.get(inst, 0) * 1.2, 1.0)

        # Normalize to 0-1 range
        max_score = max(scores.values()) if scores else 1.0
        scores = {k: round(v / (max_score + 1e-6), 3) for k, v in scores.items()}

        # Filter to detected instruments (threshold)
        threshold = 0.25
        detected = sorted(
            [k for k, v in scores.items() if v >= threshold],
            key=lambda k: scores[k],
            reverse=True,
        )

        # Build timeline
        timeline = self._build_instrument_timeline(S, freqs, instrument_bands, detected)

        return InstrumentDetection(
            detected_instruments=detected,
            instrument_scores=scores,
            instrument_timeline=timeline,
        )

    def _build_instrument_timeline(
        self,
        S: np.ndarray,
        freqs: np.ndarray,
        bands: dict,
        detected: list[str],
    ) -> list[dict]:
        """Build a timeline of when instruments are prominent."""
        n_frames = S.shape[1]
        segment_frames = max(1, n_frames // 20)  # 20 segments
        timeline = []

        for instrument in detected[:8]:  # Top 8 instruments
            lo, hi = bands.get(instrument, (0, self.sr // 2))
            band_mask = (freqs >= lo) & (freqs <= hi)
            entries = []

            for i in range(0, n_frames, segment_frames):
                end_frame = min(i + segment_frames, n_frames)
                if np.any(band_mask):
                    energy = float(np.mean(S[band_mask, i:end_frame] ** 2))
                else:
                    energy = 0.0
                time_start = librosa.frames_to_time(i, sr=self.sr, hop_length=HOP_LENGTH)
                time_end = librosa.frames_to_time(end_frame, sr=self.sr, hop_length=HOP_LENGTH)
                entries.append({
                    "time_start": round(float(time_start), 1),
                    "time_end": round(float(time_end), 1),
                    "intensity": round(min(energy * 1000, 1.0), 3),
                })

            timeline.append({
                "instrument": instrument,
                "segments": entries,
            })

        return timeline

    def analyze_mood(self) -> MoodAnalysis:
        """Analyze the mood/emotional character of the audio."""
        # Compute relevant features
        spectral_centroid = float(np.mean(
            librosa.feature.spectral_centroid(y=self.y, sr=self.sr)
        ))
        rms = librosa.feature.rms(y=self.y)
        rms_mean = float(np.mean(rms))
        rms_std = float(np.std(rms))

        tempo, _ = librosa.beat.beat_track(y=self.y, sr=self.sr)
        if isinstance(tempo, np.ndarray):
            tempo = float(tempo[0])
        else:
            tempo = float(tempo)

        zcr = float(np.mean(librosa.feature.zero_crossing_rate(self.y)))
        rolloff = float(np.mean(librosa.feature.spectral_rolloff(y=self.y, sr=self.sr)))

        # Harmonic content
        y_harm, y_perc = librosa.effects.hpss(self.y)
        harmonic_ratio = float(np.mean(y_harm ** 2)) / (
            float(np.mean(self.y ** 2)) + 1e-10
        )

        # Key analysis for mood
        chroma = librosa.feature.chroma_cqt(y=self.y, sr=self.sr)
        chroma_std = float(np.mean(np.std(chroma, axis=1)))

        # Normalize features
        energy = min(rms_mean * 5, 1.0)
        brightness = spectral_centroid / (self.sr / 2)
        tempo_norm = min(tempo / 180, 1.0)

        # Compute mood scores based on feature combinations
        scores: dict[str, float] = {}

        scores["energetic"] = 0.35 * energy + 0.3 * tempo_norm + 0.2 * brightness + 0.15 * zcr * 10
        scores["chill"] = 0.35 * (1 - energy) + 0.3 * (1 - tempo_norm) + 0.2 * harmonic_ratio + 0.15 * (1 - brightness)
        scores["aggressive"] = 0.3 * energy + 0.25 * brightness + 0.25 * zcr * 10 + 0.2 * tempo_norm
        scores["melancholic"] = 0.3 * (1 - energy) + 0.25 * (1 - brightness) + 0.25 * chroma_std + 0.2 * (1 - tempo_norm)
        scores["happy"] = 0.3 * energy * 0.7 + 0.3 * tempo_norm + 0.2 * brightness * 0.8 + 0.2 * harmonic_ratio
        scores["dark"] = 0.35 * (1 - brightness) + 0.25 * (1 - harmonic_ratio * 0.5) + 0.2 * energy * 0.5 + 0.2 * (1 - rolloff / self.sr)
        scores["uplifting"] = 0.3 * harmonic_ratio + 0.25 * tempo_norm * 0.8 + 0.25 * energy * 0.6 + 0.2 * brightness * 0.7
        scores["romantic"] = 0.35 * harmonic_ratio + 0.25 * (1 - zcr * 10) + 0.2 * (1 - energy * 0.5) + 0.2 * (1 - brightness * 0.5)
        scores["mysterious"] = 0.3 * chroma_std + 0.25 * (1 - brightness) + 0.25 * rms_std * 10 + 0.2 * (1 - tempo_norm)
        scores["nostalgic"] = 0.3 * harmonic_ratio * 0.8 + 0.25 * (1 - energy * 0.5) + 0.25 * (1 - brightness * 0.5) + 0.2 * (1 - tempo_norm * 0.5)
        scores["triumphant"] = 0.35 * energy + 0.25 * brightness + 0.2 * tempo_norm + 0.2 * harmonic_ratio
        scores["peaceful"] = 0.35 * (1 - energy) + 0.25 * harmonic_ratio + 0.2 * (1 - zcr * 10) + 0.2 * (1 - brightness * 0.5)

        # Clamp and normalize
        scores = {k: max(0.0, min(1.0, v)) for k, v in scores.items()}
        total = sum(scores.values()) + 1e-6
        scores = {k: round(v / total, 4) for k, v in scores.items()}

        primary_mood = max(scores, key=scores.get)

        # Compute overall energy and valence
        energy_level = round(min(rms_mean * 5, 1.0), 3)
        valence = round(
            0.4 * harmonic_ratio
            + 0.3 * min(tempo / 140, 1.0)
            + 0.3 * min(brightness * 2, 1.0),
            3,
        )

        # Build mood timeline
        mood_timeline = self._build_mood_timeline()

        return MoodAnalysis(
            primary_mood=primary_mood,
            mood_scores=scores,
            energy_level=energy_level,
            valence=valence,
            mood_timeline=mood_timeline,
        )

    def _build_mood_timeline(self) -> list[dict]:
        """Track mood changes across the song."""
        segment_duration = 15  # seconds
        num_segments = max(1, int(self.duration / segment_duration))
        samples_per_seg = int(segment_duration * self.sr)
        timeline = []

        for i in range(num_segments):
            start = i * samples_per_seg
            end = min(start + samples_per_seg, len(self.y))
            segment = self.y[start:end]

            if len(segment) < self.sr:
                continue

            rms = float(np.mean(librosa.feature.rms(y=segment)))
            centroid = float(np.mean(
                librosa.feature.spectral_centroid(y=segment, sr=self.sr)
            ))
            energy = min(rms * 5, 1.0)
            brightness = centroid / (self.sr / 2)

            if energy > 0.6 and brightness > 0.4:
                mood = "energetic"
            elif energy < 0.3 and brightness < 0.3:
                mood = "peaceful"
            elif energy > 0.5:
                mood = "uplifting"
            else:
                mood = "chill"

            timeline.append({
                "time_start": round(i * segment_duration, 1),
                "time_end": round(min((i + 1) * segment_duration, self.duration), 1),
                "mood": mood,
                "energy": round(energy, 3),
            })

        return timeline

    def analyze_structure(self) -> SongStructure:
        """Detect song structure (intro, verse, chorus, etc.)."""
        # Use self-similarity matrix (recurrence) for structure detection
        chroma = librosa.feature.chroma_cqt(y=self.y, sr=self.sr, hop_length=HOP_LENGTH)
        mfcc = librosa.feature.mfcc(y=self.y, sr=self.sr, n_mfcc=13, hop_length=HOP_LENGTH)

        # Compute beat-synchronized features
        tempo, beat_frames = librosa.beat.beat_track(y=self.y, sr=self.sr, hop_length=HOP_LENGTH)
        if len(beat_frames) < 4:
            return SongStructure(
                sections=[{
                    "label": "full_track",
                    "start": 0.0,
                    "end": round(self.duration, 1),
                }],
                total_duration=round(self.duration, 1),
                structure_pattern="A",
            )

        beat_chroma = librosa.util.sync(chroma, beat_frames)
        beat_mfcc = librosa.util.sync(mfcc, beat_frames)

        # Build a self-similarity matrix
        from scipy.spatial.distance import cdist

        features = np.vstack([beat_chroma, beat_mfcc]).T
        if features.shape[0] < 2:
            return SongStructure(
                sections=[{
                    "label": "full_track",
                    "start": 0.0,
                    "end": round(self.duration, 1),
                }],
                total_duration=round(self.duration, 1),
                structure_pattern="A",
            )

        sim = 1.0 - cdist(features, features, metric="cosine")
        sim = np.nan_to_num(sim, nan=0.0)

        # Segment using novelty from checkerboard kernel
        n_beats = sim.shape[0]
        novelty = np.zeros(n_beats)
        kernel_size = min(8, n_beats // 4)

        if kernel_size >= 2:
            for i in range(kernel_size, n_beats - kernel_size):
                top_left = sim[i - kernel_size:i, i - kernel_size:i]
                bottom_right = sim[i:i + kernel_size, i:i + kernel_size]
                off_diag = sim[i - kernel_size:i, i:i + kernel_size]
                novelty[i] = (np.mean(top_left) + np.mean(bottom_right)) / 2 - np.mean(off_diag)

        # Find peaks in novelty
        from scipy.signal import find_peaks

        peaks, _ = find_peaks(novelty, height=np.mean(novelty) + 0.5 * np.std(novelty), distance=4)

        # Convert beat indices to times
        beat_times = librosa.frames_to_time(beat_frames, sr=self.sr, hop_length=HOP_LENGTH)

        # Build sections
        boundaries = [0] + list(peaks) + [n_beats - 1]
        boundaries = sorted(set(boundaries))

        sections = []
        section_labels = []

        for j in range(len(boundaries) - 1):
            start_beat = boundaries[j]
            end_beat = boundaries[j + 1]

            if start_beat < len(beat_times):
                start_time = float(beat_times[start_beat])
            else:
                start_time = float(self.duration)

            if end_beat < len(beat_times):
                end_time = float(beat_times[end_beat])
            else:
                end_time = float(self.duration)

            section_duration = end_time - start_time
            relative_pos = start_time / self.duration if self.duration > 0 else 0

            # Heuristic labeling based on position and similarity
            if relative_pos < 0.08:
                label = "intro"
            elif relative_pos > 0.9:
                label = "outro"
            elif section_duration < 10:
                label = "transition"
            else:
                # Check if this section is similar to previous sections
                feat = features[start_beat:end_beat]
                if len(feat) > 0 and len(sections) > 0:
                    # Compare with existing sections to detect repeats
                    is_repeat = False
                    for prev_idx, prev in enumerate(sections):
                        prev_start_beat = boundaries[prev_idx]
                        prev_end_beat = boundaries[prev_idx + 1] if prev_idx + 1 < len(boundaries) else n_beats - 1
                        prev_feat = features[prev_start_beat:prev_end_beat]
                        if len(prev_feat) > 0 and len(feat) > 0:
                            min_len = min(len(feat), len(prev_feat))
                            correlation = float(np.mean(
                                1.0 - cdist(feat[:min_len], prev_feat[:min_len], metric="cosine").diagonal()
                            ))
                            if correlation > 0.7:
                                label = prev["label"]
                                is_repeat = True
                                break

                    if not is_repeat:
                        # Assign based on energy and position
                        seg_start = int(start_time * self.sr)
                        seg_end = min(int(end_time * self.sr), len(self.y))
                        seg_rms = float(np.mean(librosa.feature.rms(
                            y=self.y[seg_start:seg_end]
                        ))) if seg_end > seg_start else 0

                        overall_rms = float(np.mean(librosa.feature.rms(y=self.y)))

                        if seg_rms > overall_rms * 1.2:
                            label = "chorus"
                        elif 0.35 < relative_pos < 0.7 and seg_rms < overall_rms * 0.8:
                            label = "bridge"
                        else:
                            label = "verse"
                else:
                    label = "verse"

            section_labels.append(label)
            sections.append({
                "label": label,
                "start": round(start_time, 1),
                "end": round(end_time, 1),
            })

        # Build pattern string
        label_to_letter = {}
        current_letter = ord("A")
        pattern = ""
        for s in sections:
            lbl = s["label"]
            if lbl not in label_to_letter:
                label_to_letter[lbl] = chr(current_letter)
                current_letter += 1
            pattern += label_to_letter[lbl]

        return SongStructure(
            sections=sections,
            total_duration=round(self.duration, 1),
            structure_pattern=pattern,
        )

    def analyze_spectral(self) -> SpectralFeatures:
        """Extract spectral features."""
        centroid = librosa.feature.spectral_centroid(y=self.y, sr=self.sr)
        bandwidth = librosa.feature.spectral_bandwidth(y=self.y, sr=self.sr)
        rolloff = librosa.feature.spectral_rolloff(y=self.y, sr=self.sr)
        zcr = librosa.feature.zero_crossing_rate(self.y)
        mfccs = librosa.feature.mfcc(y=self.y, sr=self.sr, n_mfcc=13)

        return SpectralFeatures(
            spectral_centroid_mean=round(float(np.mean(centroid)), 2),
            spectral_bandwidth_mean=round(float(np.mean(bandwidth)), 2),
            spectral_rolloff_mean=round(float(np.mean(rolloff)), 2),
            zero_crossing_rate_mean=round(float(np.mean(zcr)), 6),
            mfcc_means=[round(float(m), 4) for m in np.mean(mfccs, axis=1)],
        )

    def generate_waveform(self, num_points: int = 500) -> WaveformData:
        """Generate downsampled waveform data for visualization."""
        # Downsample for visualization
        chunk_size = max(1, len(self.y) // num_points)
        peaks = []
        for i in range(0, len(self.y), chunk_size):
            chunk = self.y[i:i + chunk_size]
            peaks.append(round(float(np.max(np.abs(chunk))), 4))

        return WaveformData(
            waveform_peaks=peaks[:num_points],
            duration=round(self.duration, 2),
            sample_rate=self.sr,
        )

    def analyze_lyrics_presence(self) -> LyricalAnalysis:
        """Detect if vocals are present and provide thematic placeholders.

        Full lyrical analysis requires external APIs (e.g., speech-to-text).
        This method detects vocal presence using harmonic analysis.
        """
        # Use harmonic/percussive separation
        y_harm, y_perc = librosa.effects.hpss(self.y)

        # Vocal frequency range: roughly 80Hz - 1100Hz
        # Filter harmonic component to vocal range
        S_harm = np.abs(librosa.stft(y_harm))
        freqs = librosa.fft_frequencies(sr=self.sr)
        vocal_mask = (freqs >= 80) & (freqs <= 1100)
        vocal_energy = float(np.mean(S_harm[vocal_mask, :] ** 2))
        total_energy = float(np.mean(S_harm ** 2)) + 1e-10

        vocal_ratio = vocal_energy / total_energy
        has_vocals = vocal_ratio > 0.3

        if has_vocals:
            return LyricalAnalysis(
                themes=["vocal content detected"],
                narrative_arc=(
                    "Vocals detected in the audio. For detailed lyrical analysis, "
                    "integrate a speech-to-text service (e.g., Whisper API)."
                ),
                emotional_tone="Determined by vocal characteristics in the audio",
                topic_summary=(
                    "This track contains vocal content. Lyrical theme extraction "
                    "requires speech-to-text processing for full analysis."
                ),
                has_vocals=True,
            )
        else:
            return LyricalAnalysis(
                themes=["instrumental"],
                narrative_arc="This appears to be an instrumental track with no detected vocals.",
                emotional_tone="Instrumental — mood conveyed through instrumentation",
                topic_summary="Instrumental track — no lyrical content detected.",
                has_vocals=False,
            )

    def run_full_analysis(self) -> dict:
        """Run all analysis modules and return results."""
        self.load()

        return {
            "tempo": self.analyze_tempo(),
            "key": self.analyze_key(),
            "genre": self.analyze_genre(),
            "instruments": self.analyze_instruments(),
            "mood": self.analyze_mood(),
            "structure": self.analyze_structure(),
            "spectral": self.analyze_spectral(),
            "waveform": self.generate_waveform(),
            "lyrics": self.analyze_lyrics_presence(),
            "duration": self.duration,
        }
