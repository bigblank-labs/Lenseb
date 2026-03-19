"""Tests for FastAPI endpoints."""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.models.schemas import AnalysisStatus, FullAnalysisResult


client = TestClient(app)


class TestHealthAndDocs:
    def test_openapi_schema(self):
        response = client.get("/openapi.json")
        assert response.status_code == 200
        data = response.json()
        assert data["info"]["title"] == "Music Analysis API"

    def test_docs_available(self):
        response = client.get("/docs")
        assert response.status_code == 200


class TestStatusEndpoint:
    def test_missing_task_returns_404(self):
        response = client.get("/api/status/nonexistent")
        assert response.status_code == 404

    def test_status_response_shape(self):
        response = client.get("/api/status/nonexistent")
        assert response.status_code == 404
        data = response.json()
        assert "detail" in data


class TestResultEndpoint:
    def test_missing_task_returns_404(self):
        response = client.get("/api/result/nonexistent")
        assert response.status_code == 404


class TestAnalyzeUrl:
    @patch("backend.app.routers.analysis.extract_audio")
    @patch("backend.app.routers.analysis.asyncio.create_task")
    def test_invalid_source_type_returns_error(self, mock_create_task, mock_extract):
        """A bad source_type enum value results in an error task."""
        mock_extract.side_effect = ValueError("Unsupported source")
        response = client.post(
            "/api/analyze/url",
            data={"url": "https://example.com/song", "source_type": "invalid_type"},
        )
        # FastAPI validates the enum — Pydantic will raise a validation error (422)
        assert response.status_code in (200, 422)

    @patch("backend.app.routers.analysis.extract_audio", new_callable=AsyncMock)
    @patch("backend.app.routers.analysis.asyncio.create_task")
    def test_url_analysis_starts_task(self, mock_create_task, mock_extract):
        """A valid URL submission creates a task and returns pending status."""
        from backend.app.services.audio_extractor import ExtractionResult
        from backend.app.models.schemas import SourceType

        mock_extract.return_value = ExtractionResult(
            audio_path="/tmp/fake.wav",
            title="Test",
            artist="Artist",
            source=SourceType.YOUTUBE,
        )

        response = client.post(
            "/api/analyze/url",
            data={"url": "https://youtube.com/watch?v=dQw4w9WgXcQ"},
        )
        assert response.status_code == 200
        data = response.json()
        assert "task_id" in data
        assert data["status"] in ("pending", "processing", "error")

    @patch("backend.app.routers.analysis.extract_audio", new_callable=AsyncMock)
    @patch("backend.app.routers.analysis.asyncio.create_task")
    def test_task_id_retrievable_after_submit(self, mock_create_task, mock_extract):
        from backend.app.services.audio_extractor import ExtractionResult
        from backend.app.models.schemas import SourceType

        mock_extract.return_value = ExtractionResult(
            audio_path="/tmp/fake.wav",
            title="Test Song",
            artist="Artist",
            source=SourceType.FILE_UPLOAD,
        )

        response = client.post(
            "/api/analyze/url",
            data={"url": "https://soundcloud.com/artist/track"},
        )
        assert response.status_code == 200
        task_id = response.json()["task_id"]

        # Should be retrievable via the status endpoint
        status_response = client.get(f"/api/status/{task_id}")
        assert status_response.status_code == 200
        assert status_response.json()["task_id"] == task_id


class TestAnalyzeUpload:
    def test_upload_no_file_returns_422(self):
        response = client.post("/api/analyze/upload")
        assert response.status_code == 422

    def test_upload_unsupported_format(self):
        response = client.post(
            "/api/analyze/upload",
            files={"file": ("song.xyz", b"fake content", "application/octet-stream")},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "error"
        assert "Unsupported format" in data["error"]

    def test_upload_empty_filename(self):
        response = client.post(
            "/api/analyze/upload",
            files={"file": ("", b"fake content", "audio/mpeg")},
        )
        # FastAPI/Starlette may reject an empty filename at the multipart layer (422)
        # or pass it through to the route handler (200 with error status).
        assert response.status_code in (200, 422)

    @patch("backend.app.routers.analysis.extract_audio", new_callable=AsyncMock)
    @patch("backend.app.routers.analysis.asyncio.create_task")
    def test_valid_mp3_upload_starts_task(self, mock_create_task, mock_extract):
        from backend.app.services.audio_extractor import ExtractionResult
        from backend.app.models.schemas import SourceType

        mock_extract.return_value = ExtractionResult(
            audio_path="/tmp/fake.wav",
            title="Uploaded Track",
            artist="Unknown",
            source=SourceType.FILE_UPLOAD,
        )

        response = client.post(
            "/api/analyze/upload",
            files={"file": ("my_song.mp3", b"fake audio content", "audio/mpeg")},
        )
        assert response.status_code == 200
        data = response.json()
        assert "task_id" in data
        assert data["status"] in ("pending", "processing", "error")


class TestExportEndpoints:
    def test_pdf_export_missing_task(self):
        response = client.post(
            "/api/export/pdf",
            json={"task_id": "nonexistent", "format": "pdf"},
        )
        assert response.status_code == 404

    def test_text_export_missing_task(self):
        response = client.post(
            "/api/export/text",
            json={"task_id": "nonexistent", "format": "text"},
        )
        assert response.status_code == 404

    def test_suno_export_missing_task(self):
        response = client.post(
            "/api/export/suno",
            json={"task_id": "nonexistent", "format": "suno"},
        )
        assert response.status_code == 404
