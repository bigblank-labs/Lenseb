"""API routes for music analysis."""

from __future__ import annotations

import asyncio
import traceback
import uuid
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse, JSONResponse

from ..config import MAX_UPLOAD_SIZE_MB, SUPPORTED_AUDIO_FORMATS
from ..models.schemas import (
    AnalysisStatus,
    ExportRequest,
    FullAnalysisResult,
    SourceType,
)
from ..services.audio_analyzer import AudioAnalyzer
from ..services.audio_extractor import (
    ExtractionResult,
    detect_source_type,
    extract_audio,
)
from ..services.pdf_report import generate_pdf, generate_text_report
from ..services.suno_prompt import generate_suno_prompt

router = APIRouter(prefix="/api", tags=["analysis"])

# In-memory task store (use Redis/DB in production)
_tasks: dict[str, AnalysisStatus] = {}


def _get_task(task_id: str) -> AnalysisStatus:
    if task_id not in _tasks:
        raise HTTPException(status_code=404, detail=f"Task {task_id} not found")
    return _tasks[task_id]


async def _run_analysis(task_id: str, extraction: ExtractionResult) -> None:
    """Background task: run the full analysis pipeline."""
    task = _tasks[task_id]

    try:
        task.status = "processing"
        task.current_step = "Loading audio"
        task.progress = 10

        analyzer = AudioAnalyzer(extraction.audio_path)

        # Run analysis in a thread pool to avoid blocking the event loop
        loop = asyncio.get_event_loop()

        task.current_step = "Analyzing tempo and rhythm"
        task.progress = 20
        results = await loop.run_in_executor(None, analyzer.run_full_analysis)

        task.current_step = "Generating Suno prompt"
        task.progress = 85

        # Build the full result
        full_result = FullAnalysisResult(
            title=extraction.title,
            artist=extraction.artist,
            source=extraction.source,
            duration=results["duration"],
            tempo=results["tempo"],
            key=results["key"],
            genre=results["genre"],
            instruments=results["instruments"],
            mood=results["mood"],
            structure=results["structure"],
            lyrics=results["lyrics"],
            spectral=results["spectral"],
            waveform=results["waveform"],
            suno_prompt="",
        )

        # Generate Suno prompt
        full_result.suno_prompt = generate_suno_prompt(full_result)

        task.result = full_result
        task.status = "complete"
        task.progress = 100
        task.current_step = "Analysis complete"

    except Exception as e:
        task.status = "error"
        task.error = str(e)
        task.current_step = "Error occurred"
        traceback.print_exc()


@router.post("/analyze/url", response_model=AnalysisStatus)
async def analyze_url(
    url: str = Form(...),
    source_type: Optional[str] = Form(None),
) -> AnalysisStatus:
    """Start analysis from a URL (YouTube, Spotify, SoundCloud)."""
    task_id = str(uuid.uuid4())[:8]
    task = AnalysisStatus(task_id=task_id, status="pending", progress=0)
    _tasks[task_id] = task

    try:
        task.current_step = "Detecting source"
        task.progress = 5

        src_type = None
        if source_type:
            src_type = SourceType(source_type)

        task.current_step = "Extracting audio"
        extraction = await extract_audio(url=url, source_type=src_type)

        # Launch background analysis
        asyncio.create_task(_run_analysis(task_id, extraction))

        return task

    except ValueError as e:
        task.status = "error"
        task.error = str(e)
        return task
    except Exception as e:
        task.status = "error"
        task.error = f"Extraction failed: {e}"
        return task


@router.post("/analyze/upload", response_model=AnalysisStatus)
async def analyze_upload(
    file: UploadFile = File(...),
) -> AnalysisStatus:
    """Start analysis from an uploaded audio file."""
    task_id = str(uuid.uuid4())[:8]
    task = AnalysisStatus(task_id=task_id, status="pending", progress=0)
    _tasks[task_id] = task

    try:
        # Validate file
        if not file.filename:
            raise ValueError("No filename provided")

        ext = Path(file.filename).suffix.lower()
        if ext not in SUPPORTED_AUDIO_FORMATS:
            raise ValueError(
                f"Unsupported format: {ext}. "
                f"Supported: {', '.join(sorted(SUPPORTED_AUDIO_FORMATS))}"
            )

        task.current_step = "Reading uploaded file"
        task.progress = 5

        content = await file.read()

        # Check file size
        size_mb = len(content) / (1024 * 1024)
        if size_mb > MAX_UPLOAD_SIZE_MB:
            raise ValueError(
                f"File too large ({size_mb:.1f} MB). Maximum: {MAX_UPLOAD_SIZE_MB} MB"
            )

        task.current_step = "Saving file"
        task.progress = 10

        extraction = await extract_audio(
            file_content=content, filename=file.filename
        )

        # Launch background analysis
        asyncio.create_task(_run_analysis(task_id, extraction))

        return task

    except ValueError as e:
        task.status = "error"
        task.error = str(e)
        return task
    except Exception as e:
        task.status = "error"
        task.error = f"Upload failed: {e}"
        return task


@router.get("/status/{task_id}", response_model=AnalysisStatus)
async def get_status(task_id: str) -> AnalysisStatus:
    """Check analysis progress."""
    return _get_task(task_id)


@router.get("/result/{task_id}", response_model=FullAnalysisResult)
async def get_result(task_id: str) -> FullAnalysisResult:
    """Get completed analysis results."""
    task = _get_task(task_id)
    if task.status != "complete" or task.result is None:
        raise HTTPException(
            status_code=400,
            detail=f"Analysis not complete. Status: {task.status}",
        )
    return task.result


@router.post("/export/pdf")
async def export_pdf(request: ExportRequest) -> FileResponse:
    """Generate and download a PDF report."""
    task = _get_task(request.task_id)
    if task.status != "complete" or task.result is None:
        raise HTTPException(status_code=400, detail="Analysis not complete")

    pdf_path = generate_pdf(task.result, request.task_id)
    return FileResponse(
        path=str(pdf_path),
        filename=f"analysis_{task.result.title}_{request.task_id}.pdf",
        media_type="application/pdf",
    )


@router.post("/export/text")
async def export_text(request: ExportRequest) -> JSONResponse:
    """Generate a plain text report."""
    task = _get_task(request.task_id)
    if task.status != "complete" or task.result is None:
        raise HTTPException(status_code=400, detail="Analysis not complete")

    text = generate_text_report(task.result)
    return JSONResponse(content={"report": text})


@router.post("/export/suno")
async def export_suno(request: ExportRequest) -> JSONResponse:
    """Get the generated Suno AI prompt."""
    task = _get_task(request.task_id)
    if task.status != "complete" or task.result is None:
        raise HTTPException(status_code=400, detail="Analysis not complete")

    return JSONResponse(content={"prompt": task.result.suno_prompt})
