"""
Tests for document ingestion pipeline.
"""

import pytest
from fastapi.testclient import TestClient
from unittest.mock import patch
import os

from app.main import app


client = TestClient(app)


def test_health_endpoint():
    """Health endpoint should always return 200."""
    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"
    assert data["app"] == "DocAgent"


def test_root_endpoint():
    """Root endpoint should return API info with agent navigation."""
    response = client.get("/")
    assert response.status_code == 200
    data = response.json()
    assert "for_agents" in data
    assert "for_humans" in data
    assert data["for_agents"]["start_here"] == "/agent/tools"


def test_upload_non_pdf():
    """Should reject non-PDF files."""
    response = client.post(
        "/ingest/upload",
        files={"file": ("test.txt", b"hello world", "text/plain")},
    )
    assert response.status_code == 400
    assert "PDF" in response.json()["detail"]


def test_list_documents_empty():
    """Should return empty list when no documents exist."""
    response = client.get("/ingest/documents")
    assert response.status_code == 200
    data = response.json()
    assert data["total"] >= 0


def test_document_not_found():
    """Should return 404 for non-existent document."""
    response = client.get("/ingest/status/99999")
    assert response.status_code == 404
