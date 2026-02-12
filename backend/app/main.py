"""FastAPI application entry point."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from .config import BASE_DIR
from .routers.analysis import router as analysis_router

app = FastAPI(
    title="Music Analysis API",
    description="Analyze music from multiple sources — extract genre, instruments, BPM, mood, structure, and more.",
    version="1.0.0",
)

# CORS — allow the frontend to talk to the backend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# API routes
app.include_router(analysis_router)

# Serve the frontend
frontend_dir = BASE_DIR / "frontend"
if frontend_dir.exists():
    app.mount("/static", StaticFiles(directory=str(frontend_dir / "static")), name="static")
    app.mount("/", StaticFiles(directory=str(frontend_dir / "templates"), html=True), name="frontend")
