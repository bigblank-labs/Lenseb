"""Generate Suno AI prompts from analysis results."""

from __future__ import annotations

from ..models.schemas import FullAnalysisResult


def generate_suno_prompt(result: FullAnalysisResult) -> str:
    """Generate a descriptive Suno AI prompt from analysis results.

    Creates a natural-language prompt suitable for Suno's music generation,
    capturing the key musical characteristics of the analyzed track.
    """
    parts = []

    # Genre and style
    genre = result.genre.primary_genre
    subgenres = result.genre.subgenre_hints
    if subgenres:
        style = f"{genre} with {', '.join(subgenres)} influences"
    else:
        # Include secondary genres with high scores
        secondary = sorted(
            result.genre.genre_scores.items(),
            key=lambda x: x[1],
            reverse=True,
        )
        top_genres = [g for g, s in secondary[:3] if s > 0.05]
        if len(top_genres) > 1:
            style = f"{top_genres[0]}-influenced {top_genres[1]}"
        else:
            style = genre
    parts.append(style)

    # Tempo and rhythm
    bpm = result.tempo.bpm
    if bpm < 80:
        tempo_desc = f"slow tempo ({bpm:.0f} BPM)"
    elif bpm < 110:
        tempo_desc = f"moderate tempo ({bpm:.0f} BPM)"
    elif bpm < 140:
        tempo_desc = f"upbeat tempo ({bpm:.0f} BPM)"
    else:
        tempo_desc = f"fast tempo ({bpm:.0f} BPM)"
    parts.append(tempo_desc)

    # Key
    parts.append(f"in {result.key.key} {result.key.scale}")

    # Mood
    mood = result.mood.primary_mood
    energy = result.mood.energy_level
    if energy > 0.7:
        energy_desc = "high energy"
    elif energy > 0.4:
        energy_desc = "moderate energy"
    else:
        energy_desc = "low energy"
    parts.append(f"{mood} mood with {energy_desc}")

    # Instruments
    instruments = result.instruments.detected_instruments[:6]
    if instruments:
        parts.append(f"featuring {', '.join(instruments)}")

    # Vocals
    if result.lyrics.has_vocals:
        parts.append("with vocals")
    else:
        parts.append("instrumental")

    # Structure hint
    if result.structure.structure_pattern:
        pattern = result.structure.structure_pattern
        if len(set(pattern)) <= 4:
            parts.append(f"structured as {pattern}")

    # Compose the prompt
    prompt = ", ".join(parts)

    # Add a descriptive opening
    valence = result.mood.valence
    if valence > 0.6:
        feel = "bright and positive"
    elif valence > 0.4:
        feel = "balanced and dynamic"
    else:
        feel = "moody and atmospheric"

    full_prompt = f"A {feel} {prompt}."

    return full_prompt
