"""Generate PDF analysis reports using ReportLab."""

from __future__ import annotations

from io import BytesIO
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from ..config import REPORTS_DIR
from ..models.schemas import FullAnalysisResult


def _heading_style() -> ParagraphStyle:
    styles = getSampleStyleSheet()
    return ParagraphStyle(
        "CustomHeading",
        parent=styles["Heading1"],
        fontSize=18,
        spaceAfter=12,
        textColor=colors.HexColor("#1a1a2e"),
    )


def _subheading_style() -> ParagraphStyle:
    styles = getSampleStyleSheet()
    return ParagraphStyle(
        "CustomSubheading",
        parent=styles["Heading2"],
        fontSize=14,
        spaceAfter=8,
        textColor=colors.HexColor("#16213e"),
    )


def _body_style() -> ParagraphStyle:
    styles = getSampleStyleSheet()
    return ParagraphStyle(
        "CustomBody",
        parent=styles["Normal"],
        fontSize=10,
        spaceAfter=6,
        leading=14,
    )


def _build_overview_table(result: FullAnalysisResult) -> Table:
    """Build the main overview table."""
    data = [
        ["Property", "Value"],
        ["Title", result.title],
        ["Artist", result.artist],
        ["Duration", f"{result.duration:.1f} seconds ({result.duration / 60:.1f} min)"],
        ["BPM", f"{result.tempo.bpm:.1f}"],
        ["Key", f"{result.key.key} {result.key.scale}"],
        ["Primary Genre", result.genre.primary_genre],
        ["Primary Mood", result.mood.primary_mood],
        ["Energy Level", f"{result.mood.energy_level:.0%}"],
        ["Valence", f"{result.mood.valence:.0%}"],
        ["Time Signature", result.tempo.time_signature],
        ["Tempo Stability", f"{result.tempo.tempo_stability:.0%}"],
    ]

    table = Table(data, colWidths=[2 * inch, 4.5 * inch])
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1a1a2e")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, 0), 11),
        ("BACKGROUND", (0, 1), (0, -1), colors.HexColor("#e8e8f0")),
        ("FONTNAME", (0, 1), (0, -1), "Helvetica-Bold"),
        ("FONTSIZE", (0, 1), (-1, -1), 10),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cccccc")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ("LEFTPADDING", (0, 0), (-1, -1), 8),
    ]))
    return table


def _build_genre_table(result: FullAnalysisResult) -> Table:
    """Build genre scores table."""
    sorted_genres = sorted(
        result.genre.genre_scores.items(),
        key=lambda x: x[1],
        reverse=True,
    )[:8]

    data = [["Genre", "Confidence"]]
    for genre, score in sorted_genres:
        bar = "█" * int(score * 50) + "░" * (50 - int(score * 50))
        data.append([genre.title(), f"{score:.1%}  {bar[:20]}"])

    table = Table(data, colWidths=[2 * inch, 4.5 * inch])
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0f3460")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cccccc")),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("LEFTPADDING", (0, 0), (-1, -1), 8),
        ("FONTNAME", (0, 0), (0, -1), "Courier"),
    ]))
    return table


def _build_instrument_table(result: FullAnalysisResult) -> Table:
    """Build instrument detection table."""
    data = [["Instrument", "Confidence"]]
    sorted_instruments = sorted(
        result.instruments.instrument_scores.items(),
        key=lambda x: x[1],
        reverse=True,
    )[:10]

    for inst, score in sorted_instruments:
        name = inst.replace("_", " ").title()
        data.append([name, f"{score:.1%}"])

    table = Table(data, colWidths=[2.5 * inch, 4 * inch])
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#533483")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cccccc")),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("LEFTPADDING", (0, 0), (-1, -1), 8),
    ]))
    return table


def _build_structure_table(result: FullAnalysisResult) -> Table:
    """Build song structure table."""
    data = [["Section", "Start", "End", "Duration"]]
    for section in result.structure.sections:
        duration = section["end"] - section["start"]
        data.append([
            section["label"].title(),
            f"{section['start']:.1f}s",
            f"{section['end']:.1f}s",
            f"{duration:.1f}s",
        ])

    table = Table(data, colWidths=[1.8 * inch, 1.5 * inch, 1.5 * inch, 1.7 * inch])
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e94560")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cccccc")),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("LEFTPADDING", (0, 0), (-1, -1), 8),
    ]))
    return table


def _build_mood_table(result: FullAnalysisResult) -> Table:
    """Build mood analysis table."""
    sorted_moods = sorted(
        result.mood.mood_scores.items(),
        key=lambda x: x[1],
        reverse=True,
    )[:8]

    data = [["Mood", "Score"]]
    for mood, score in sorted_moods:
        data.append([mood.title(), f"{score:.1%}"])

    table = Table(data, colWidths=[2.5 * inch, 4 * inch])
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#2b9348")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cccccc")),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("LEFTPADDING", (0, 0), (-1, -1), 8),
    ]))
    return table


def generate_pdf(result: FullAnalysisResult, task_id: str) -> Path:
    """Generate a full PDF report and return the file path."""
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    output_path = REPORTS_DIR / f"analysis_{task_id}.pdf"

    doc = SimpleDocTemplate(
        str(output_path),
        pagesize=letter,
        topMargin=0.75 * inch,
        bottomMargin=0.75 * inch,
        leftMargin=0.75 * inch,
        rightMargin=0.75 * inch,
    )

    heading = _heading_style()
    subheading = _subheading_style()
    body = _body_style()

    elements = []

    # Title
    elements.append(Paragraph("Music Analysis Report", heading))
    elements.append(Paragraph(
        f"<b>{result.title}</b> by <b>{result.artist}</b>",
        body,
    ))
    elements.append(Spacer(1, 12))

    # Overview
    elements.append(Paragraph("Overview", subheading))
    elements.append(_build_overview_table(result))
    elements.append(Spacer(1, 16))

    # Genre Analysis
    elements.append(Paragraph("Genre Analysis", subheading))
    elements.append(_build_genre_table(result))
    if result.genre.subgenre_hints:
        elements.append(Spacer(1, 6))
        elements.append(Paragraph(
            f"<b>Subgenre hints:</b> {', '.join(result.genre.subgenre_hints)}",
            body,
        ))
    elements.append(Spacer(1, 16))

    # Mood Analysis
    elements.append(Paragraph("Mood &amp; Emotional Profile", subheading))
    elements.append(_build_mood_table(result))
    elements.append(Spacer(1, 6))
    elements.append(Paragraph(
        f"<b>Energy Level:</b> {result.mood.energy_level:.0%} | "
        f"<b>Valence:</b> {result.mood.valence:.0%}",
        body,
    ))
    elements.append(Spacer(1, 16))

    # Instruments
    elements.append(Paragraph("Instrument Detection", subheading))
    elements.append(Paragraph(
        f"<b>Detected:</b> {', '.join(i.replace('_', ' ').title() for i in result.instruments.detected_instruments)}",
        body,
    ))
    elements.append(Spacer(1, 6))
    elements.append(_build_instrument_table(result))
    elements.append(Spacer(1, 16))

    # Song Structure
    elements.append(Paragraph("Song Structure", subheading))
    elements.append(Paragraph(
        f"<b>Pattern:</b> {result.structure.structure_pattern}",
        body,
    ))
    elements.append(Spacer(1, 6))
    elements.append(_build_structure_table(result))
    elements.append(Spacer(1, 16))

    # Lyrical Analysis
    elements.append(Paragraph("Lyrical Analysis", subheading))
    elements.append(Paragraph(
        f"<b>Vocals Detected:</b> {'Yes' if result.lyrics.has_vocals else 'No'}",
        body,
    ))
    if result.lyrics.themes:
        elements.append(Paragraph(
            f"<b>Themes:</b> {', '.join(result.lyrics.themes)}",
            body,
        ))
    if result.lyrics.topic_summary:
        elements.append(Paragraph(
            f"<b>Summary:</b> {result.lyrics.topic_summary}",
            body,
        ))
    if result.lyrics.narrative_arc:
        elements.append(Paragraph(
            f"<b>Narrative:</b> {result.lyrics.narrative_arc}",
            body,
        ))
    elements.append(Spacer(1, 16))

    # Suno Prompt
    elements.append(Paragraph("Generated Suno AI Prompt", subheading))
    prompt_style = ParagraphStyle(
        "PromptStyle",
        parent=body,
        backColor=colors.HexColor("#f0f0f5"),
        borderColor=colors.HexColor("#1a1a2e"),
        borderWidth=1,
        borderPadding=8,
        spaceAfter=12,
        fontSize=10,
        leading=14,
    )
    elements.append(Paragraph(result.suno_prompt, prompt_style))

    # Build PDF
    doc.build(elements)
    return output_path


def generate_text_report(result: FullAnalysisResult) -> str:
    """Generate a plain text analysis report."""
    lines = []
    lines.append("=" * 60)
    lines.append("MUSIC ANALYSIS REPORT")
    lines.append("=" * 60)
    lines.append(f"Title:    {result.title}")
    lines.append(f"Artist:   {result.artist}")
    lines.append(f"Duration: {result.duration:.1f}s ({result.duration / 60:.1f} min)")
    lines.append("")

    lines.append("--- TEMPO & RHYTHM ---")
    lines.append(f"BPM:            {result.tempo.bpm:.1f}")
    lines.append(f"Time Signature: {result.tempo.time_signature}")
    lines.append(f"Stability:      {result.tempo.tempo_stability:.0%}")
    lines.append("")

    lines.append("--- KEY ---")
    lines.append(f"Key:            {result.key.key} {result.key.scale}")
    lines.append(f"Confidence:     {result.key.confidence:.0%}")
    if result.key.secondary_key:
        lines.append(f"Secondary Key:  {result.key.secondary_key}")
    lines.append("")

    lines.append("--- GENRE ---")
    lines.append(f"Primary:        {result.genre.primary_genre}")
    top_genres = sorted(
        result.genre.genre_scores.items(), key=lambda x: x[1], reverse=True
    )[:5]
    for genre, score in top_genres:
        bar = "█" * int(score * 40)
        lines.append(f"  {genre:<15} {score:>6.1%} {bar}")
    lines.append("")

    lines.append("--- MOOD ---")
    lines.append(f"Primary Mood:   {result.mood.primary_mood}")
    lines.append(f"Energy:         {result.mood.energy_level:.0%}")
    lines.append(f"Valence:        {result.mood.valence:.0%}")
    top_moods = sorted(
        result.mood.mood_scores.items(), key=lambda x: x[1], reverse=True
    )[:5]
    for mood, score in top_moods:
        bar = "█" * int(score * 40)
        lines.append(f"  {mood:<15} {score:>6.1%} {bar}")
    lines.append("")

    lines.append("--- INSTRUMENTS ---")
    lines.append(f"Detected: {', '.join(i.replace('_', ' ') for i in result.instruments.detected_instruments)}")
    lines.append("")

    lines.append("--- SONG STRUCTURE ---")
    lines.append(f"Pattern: {result.structure.structure_pattern}")
    for section in result.structure.sections:
        dur = section['end'] - section['start']
        lines.append(f"  [{section['start']:>6.1f}s - {section['end']:>6.1f}s] {section['label']:<12} ({dur:.1f}s)")
    lines.append("")

    lines.append("--- LYRICS ---")
    lines.append(f"Vocals: {'Yes' if result.lyrics.has_vocals else 'No'}")
    if result.lyrics.topic_summary:
        lines.append(f"Summary: {result.lyrics.topic_summary}")
    lines.append("")

    lines.append("--- SUNO AI PROMPT ---")
    lines.append(result.suno_prompt)
    lines.append("")
    lines.append("=" * 60)

    return "\n".join(lines)
