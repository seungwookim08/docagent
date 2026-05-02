"""
Pydantic schemas for agent-related request/response models.

These schemas are specifically designed for LLM agent consumption:
- Search results include relevance scores and provenance
- Tool definitions follow OpenAI function-calling format
- All responses include context that helps agents reason about data quality
"""

from datetime import datetime
from typing import Optional, Any

from pydantic import BaseModel, Field


# ── Agent Session ──

class AgentSessionCreate(BaseModel):
    """Request to create an agent session."""
    agent_name: str = Field(..., description="Name identifying the agent")
    purpose: str = Field(..., description="What the agent intends to do with the data")
    constraints: Optional[dict] = Field(
        default=None,
        description="Optional constraints: {'allowed_doc_types': ['quarterly_report'], 'max_results': 50}",
    )


class AgentSessionResponse(BaseModel):
    """Agent session details."""
    session_id: int
    agent_name: str
    purpose: str
    constraints: Optional[dict] = None
    started_at: datetime
    total_queries: int

    model_config = {"from_attributes": True}


# ── Agent Search ──

class AgentSearchRequest(BaseModel):
    """
    Semantic search request from an agent.

    Agents can combine semantic search with metadata filters
    for precise retrieval. This hybrid approach is essential for
    financial documents where both meaning and specific values matter.
    """
    query: str = Field(..., description="Natural language search query")
    session_id: Optional[int] = Field(default=None, description="Agent session ID for audit tracking")
    top_k: int = Field(default=10, le=50, description="Number of results to return")
    doc_type_filter: Optional[str] = Field(default=None, description="Filter by document type")
    metadata_filters: Optional[dict[str, str]] = Field(
        default=None,
        description="Key-value metadata filters, e.g. {'fund_name': 'Blackstone RE IX'}",
    )
    include_metadata: bool = Field(default=True, description="Include document metadata in results")
    min_relevance: float = Field(default=0.0, ge=0.0, le=1.0, description="Minimum relevance score threshold")


class SearchResultItem(BaseModel):
    """A single search result with full provenance."""
    chunk_id: int
    document_id: int
    document_name: str
    doc_type: str
    chunk_index: int
    content: str
    token_count: int
    page_number: Optional[int] = None
    relevance_score: float = Field(..., description="Cosine similarity score (0-1)")
    metadata: dict[str, Any] = Field(default_factory=dict, description="Document-level metadata")


class AgentSearchResponse(BaseModel):
    """
    Search results packaged for agent consumption.

    Includes result-level metadata and query context so agents
    can reason about the completeness and quality of results.
    """
    query: str
    total_results: int
    results: list[SearchResultItem]
    search_metadata: dict[str, Any] = Field(
        default_factory=dict,
        description="Search execution metadata: timing, filters applied, etc.",
    )


# ── Agent SQL ──

class AgentSQLRequest(BaseModel):
    """
    Sandboxed SQL query request.

    Allows agents to run read-only SQL for structured data retrieval.
    All queries are audited and constrained by session permissions.
    """
    sql: str = Field(..., description="Read-only SQL query")
    session_id: Optional[int] = Field(default=None, description="Agent session ID for audit tracking")
    max_rows: int = Field(default=50, le=100, description="Maximum rows to return")


class AgentSQLResponse(BaseModel):
    """Results of a sandboxed SQL query."""
    columns: list[str]
    rows: list[dict[str, Any]]
    row_count: int
    execution_time_ms: int
    query: str
    warning: Optional[str] = None


# ── Agent Tools (OpenAI Function Calling Format) ──

class ToolParameter(BaseModel):
    """A single parameter in a tool definition."""
    type: str
    description: str
    enum: Optional[list[str]] = None
    default: Optional[Any] = None


class ToolDefinition(BaseModel):
    """
    OpenAI-compatible tool/function definition.

    This is the key innovation: the API describes its own capabilities
    in a format that LLM agents can directly consume as tool definitions.
    """
    name: str
    description: str
    parameters: dict[str, Any]


class AgentToolsResponse(BaseModel):
    """All available tools the agent can use."""
    tools: list[ToolDefinition]
    api_version: str
    agent_guidelines: str = Field(
        ...,
        description="Instructions for agents on how to use these tools effectively",
    )


# ── Schema Introspection ──

class ColumnInfo(BaseModel):
    """Database column information for agent introspection."""
    name: str
    type: str
    nullable: bool
    description: Optional[str] = None


class TableInfo(BaseModel):
    """Database table information for agent introspection."""
    name: str
    columns: list[ColumnInfo]
    row_count: int
    description: Optional[str] = None


class SchemaResponse(BaseModel):
    """Full database schema for agent introspection."""
    tables: list[TableInfo]
    relationships: list[dict[str, str]]
    metadata_keys: list[str] = Field(
        default_factory=list,
        description="All unique metadata keys currently in use",
    )
