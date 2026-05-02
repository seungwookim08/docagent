"""
Agent router — the star of the show.

These endpoints are specifically designed for LLM agent consumption:
- Self-describing tools endpoint (OpenAI function-calling format)
- Semantic search with metadata filters
- Sandboxed SQL for structured queries
- Schema introspection for autonomous navigation
- Session management with audit trail

This is what GovernGPT means by:
"Maintain interfaces that are optimized to be utilized by coding agents"
"""

import time
import logging

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.services.search import SearchService
from app.services.agent_tools import AgentToolService
from app.models.agent import AuditAction
from app.schemas.agent import (
    AgentSearchRequest,
    AgentSearchResponse,
    SearchResultItem,
    AgentSQLRequest,
    AgentSQLResponse,
    AgentToolsResponse,
    AgentSessionCreate,
    AgentSessionResponse,
    SchemaResponse,
    TableInfo,
    ColumnInfo,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/agent", tags=["agent"])


@router.get("/tools", response_model=AgentToolsResponse)
def get_agent_tools(db: Session = Depends(get_db)):
    """
    Returns all available API tools in OpenAI function-calling format.

    An LLM agent can call this endpoint to discover what the API can do,
    then use the returned tool definitions to make subsequent calls.
    This is the self-describing API pattern.

    Example agent flow:
    1. GET /agent/tools → discover capabilities
    2. POST /agent/search → find relevant documents
    3. POST /agent/sql → run structured queries
    """
    service = AgentToolService(db)
    tools_data = service.get_tools()

    return AgentToolsResponse(
        tools=tools_data["tools"],
        api_version=tools_data["api_version"],
        agent_guidelines=tools_data["agent_guidelines"],
    )


@router.post("/search", response_model=AgentSearchResponse)
def agent_search(
    request: AgentSearchRequest,
    db: Session = Depends(get_db),
):
    """
    Semantic search across document chunks.

    Returns relevant text chunks ranked by cosine similarity,
    with full provenance metadata for each result.
    """
    start_time = time.time()

    search_service = SearchService(db)
    agent_service = AgentToolService(db)

    results = search_service.semantic_search(
        query=request.query,
        top_k=request.top_k,
        doc_type_filter=request.doc_type_filter,
        metadata_filters=request.metadata_filters,
        min_relevance=request.min_relevance,
    )

    elapsed_ms = int((time.time() - start_time) * 1000)

    # Audit log
    agent_service.log_action(
        session_id=request.session_id,
        action=AuditAction.SEARCH,
        query=request.query,
        parameters={
            "top_k": request.top_k,
            "doc_type_filter": request.doc_type_filter,
            "metadata_filters": request.metadata_filters,
        },
        result_count=len(results),
        execution_time_ms=elapsed_ms,
    )

    # Build search metadata
    filters_applied = {}
    if request.doc_type_filter:
        filters_applied["doc_type"] = request.doc_type_filter
    if request.metadata_filters:
        filters_applied["metadata"] = request.metadata_filters

    search_metadata = search_service.get_search_metadata(
        elapsed_ms=elapsed_ms,
        query=request.query,
        filters=filters_applied,
    )

    return AgentSearchResponse(
        query=request.query,
        total_results=len(results),
        results=[SearchResultItem(**r) for r in results],
        search_metadata=search_metadata,
    )


@router.post("/sql", response_model=AgentSQLResponse)
def agent_sql_query(
    request: AgentSQLRequest,
    db: Session = Depends(get_db),
):
    """
    Execute a sandboxed, read-only SQL query.

    Only SELECT statements are allowed. Results are limited.
    All queries are logged for audit compliance.

    Example queries an agent might run:
    - "SELECT doc_type, COUNT(*) FROM documents GROUP BY doc_type"
    - "SELECT key, value FROM document_metadata WHERE document_id = 1"
    """
    service = AgentToolService(db)

    try:
        result = service.execute_sandboxed_sql(
            sql=request.sql,
            max_rows=request.max_rows,
            session_id=request.session_id,
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    return AgentSQLResponse(**result)


@router.get("/schema", response_model=SchemaResponse)
def get_database_schema(db: Session = Depends(get_db)):
    """
    Return full database schema for agent introspection.

    Agents use this to understand the data model before
    writing SQL queries — enabling autonomous database navigation.
    """
    service = AgentToolService(db)
    schema_data = service.get_schema_info()

    return SchemaResponse(
        tables=[
            TableInfo(
                name=t["name"],
                columns=[ColumnInfo(**c) for c in t["columns"]],
                row_count=t["row_count"],
                description=t.get("description"),
            )
            for t in schema_data["tables"]
        ],
        relationships=schema_data["relationships"],
        metadata_keys=schema_data["metadata_keys"],
    )


@router.post("/session", response_model=AgentSessionResponse)
def create_agent_session(
    request: AgentSessionCreate,
    db: Session = Depends(get_db),
):
    """
    Create an agent session for audit-tracked interactions.

    Agents should create a session before making queries,
    declaring their purpose and any constraints. This enables:
    - Full audit trail for financial compliance
    - Session-level rate limiting
    - Constraint enforcement
    """
    service = AgentToolService(db)
    session = service.create_session(
        agent_name=request.agent_name,
        purpose=request.purpose,
        constraints=request.constraints,
    )

    return AgentSessionResponse(
        session_id=session.id,
        agent_name=session.agent_name,
        purpose=session.purpose,
        constraints=session.constraints,
        started_at=session.started_at,
        total_queries=session.total_queries,
    )
