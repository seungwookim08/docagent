"""
Tests for agent endpoints.
"""

import pytest
from fastapi.testclient import TestClient

from app.main import app


client = TestClient(app)


def test_agent_tools_endpoint():
    """Should return OpenAI-compatible tool definitions."""
    response = client.get("/agent/tools")
    assert response.status_code == 200
    data = response.json()

    assert "tools" in data
    assert "api_version" in data
    assert "agent_guidelines" in data

    # Verify tool structure matches OpenAI format
    for tool in data["tools"]:
        assert "name" in tool
        assert "description" in tool
        assert "parameters" in tool
        assert "type" in tool["parameters"]
        assert tool["parameters"]["type"] == "object"


def test_agent_schema_endpoint():
    """Should return database schema information."""
    response = client.get("/agent/schema")
    assert response.status_code == 200
    data = response.json()

    assert "tables" in data
    assert "relationships" in data

    # Core tables should exist
    table_names = [t["name"] for t in data["tables"]]
    assert "documents" in table_names
    assert "chunks" in table_names
    assert "document_metadata" in table_names


def test_agent_search_empty():
    """Search should work even with no documents."""
    response = client.post(
        "/agent/search",
        json={"query": "fund performance Q3 2024", "top_k": 5},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["query"] == "fund performance Q3 2024"
    assert "results" in data
    assert "search_metadata" in data


def test_agent_sql_select():
    """Should allow SELECT queries."""
    response = client.post(
        "/agent/sql",
        json={"sql": "SELECT COUNT(*) as count FROM documents", "max_rows": 10},
    )
    assert response.status_code == 200
    data = response.json()
    assert "columns" in data
    assert "rows" in data


def test_agent_sql_blocks_dangerous():
    """Should block non-SELECT queries."""
    response = client.post(
        "/agent/sql",
        json={"sql": "DROP TABLE documents", "max_rows": 10},
    )
    assert response.status_code == 400


def test_agent_session_create():
    """Should create an agent session."""
    response = client.post(
        "/agent/session",
        json={
            "agent_name": "test-agent",
            "purpose": "Testing DocAgent API",
            "constraints": {"max_results": 10},
        },
    )
    assert response.status_code == 200
    data = response.json()
    assert data["agent_name"] == "test-agent"
    assert data["session_id"] > 0
