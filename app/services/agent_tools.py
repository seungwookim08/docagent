"""
Agent tools service — self-describing API for LLM agents.

This is the KEY differentiator of DocAgent: the API describes its own
capabilities in OpenAI function-calling format, so an LLM agent can
discover what the API can do and call it without hardcoded knowledge.

This directly maps to GovernGPT's requirement:
"Maintain interfaces that are optimized to be utilized by coding agents"
"""

import time
import logging
from typing import Optional

from sqlalchemy.orm import Session
from sqlalchemy import text, inspect, func

from app.models.document import Document, Chunk, DocumentMetadata, DocumentType, DocumentStatus
from app.models.agent import AgentSession, AuditLog, AuditAction
from app.config import settings

logger = logging.getLogger(__name__)


# ── Tool Definitions (OpenAI Function Calling Format) ──

AGENT_TOOLS = [
    {
        "name": "search_documents",
        "description": (
            "Search through financial documents using natural language queries. "
            "Returns relevant text chunks with relevance scores and source attribution. "
            "Use this for questions about fund performance, investor updates, financial metrics, etc."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "Natural language search query, e.g. 'What was the fund NAV in Q3 2024?'",
                },
                "top_k": {
                    "type": "integer",
                    "description": "Number of results to return (1-50, default 10)",
                    "default": 10,
                },
                "doc_type_filter": {
                    "type": "string",
                    "description": "Filter by document type",
                    "enum": [t.value for t in DocumentType],
                },
                "metadata_filters": {
                    "type": "object",
                    "description": "Key-value filters on document metadata, e.g. {'fund_name': 'Blackstone RE IX'}",
                },
                "min_relevance": {
                    "type": "number",
                    "description": "Minimum relevance score threshold (0.0-1.0)",
                    "default": 0.0,
                },
            },
            "required": ["query"],
        },
    },
    {
        "name": "query_database",
        "description": (
            "Execute a read-only SQL query against the document database. "
            "Use this for structured data retrieval: counting documents, "
            "aggregating metadata, finding specific records. "
            "Only SELECT statements are allowed."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "sql": {
                    "type": "string",
                    "description": "Read-only SQL query (SELECT only). Tables: documents, chunks, document_metadata, agent_sessions, audit_logs",
                },
                "max_rows": {
                    "type": "integer",
                    "description": "Maximum rows to return (1-100, default 50)",
                    "default": 50,
                },
            },
            "required": ["sql"],
        },
    },
    {
        "name": "get_document_details",
        "description": (
            "Get full details about a specific document including all metadata "
            "and chunk count. Use this after search to get more context about a source document."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "document_id": {
                    "type": "integer",
                    "description": "The ID of the document to retrieve",
                },
            },
            "required": ["document_id"],
        },
    },
    {
        "name": "list_metadata_keys",
        "description": (
            "List all unique metadata keys present in the database with their "
            "value counts. Use this to discover what metadata is available for filtering."
        ),
        "parameters": {
            "type": "object",
            "properties": {},
        },
    },
    {
        "name": "get_schema",
        "description": (
            "Get the database schema including all tables, columns, types, "
            "and relationships. Use this to understand the data model before writing SQL queries."
        ),
        "parameters": {
            "type": "object",
            "properties": {},
        },
    },
]

AGENT_GUIDELINES = """
You are interacting with DocAgent, a financial document intelligence API.

Guidelines for effective use:
1. Start with `get_schema` to understand the data model
2. Use `search_documents` for semantic/meaning-based queries
3. Use `query_database` for structured/aggregate queries
4. Use `list_metadata_keys` to discover filterable metadata
5. Always cite document sources in your responses using document_id and page_number
6. Respect data provenance: check metadata confidence scores before making claims
7. Financial data requires precision — prefer exact quotes over paraphrasing
"""


class AgentToolService:
    """Service for agent session management, tools, and audit logging."""

    def __init__(self, db: Session):
        self.db = db

    def get_tools(self) -> dict:
        """Return all available tools in OpenAI function-calling format."""
        return {
            "tools": AGENT_TOOLS,
            "api_version": settings.app_version,
            "agent_guidelines": AGENT_GUIDELINES,
        }

    def create_session(
        self,
        agent_name: str,
        purpose: str,
        constraints: Optional[dict] = None,
    ) -> AgentSession:
        """Create a new agent session for audit tracking."""
        session = AgentSession(
            agent_name=agent_name,
            purpose=purpose,
            constraints=constraints,
        )
        self.db.add(session)
        self.db.commit()
        self.db.refresh(session)

        logger.info(f"Agent session created: {session.id} ({agent_name})")
        return session

    def log_action(
        self,
        session_id: Optional[int],
        action: AuditAction,
        query: Optional[str] = None,
        parameters: Optional[dict] = None,
        result_count: Optional[int] = None,
        execution_time_ms: Optional[int] = None,
    ):
        """Log an agent action for audit trail."""
        if session_id is None:
            return  # No session, no audit (anonymous queries allowed)

        log = AuditLog(
            session_id=session_id,
            action=action,
            query=query,
            parameters=parameters,
            result_count=result_count,
            execution_time_ms=execution_time_ms,
        )
        self.db.add(log)

        # Update session query count
        session = self.db.query(AgentSession).filter(AgentSession.id == session_id).first()
        if session:
            session.total_queries = (session.total_queries or 0) + 1

        self.db.commit()

    def execute_sandboxed_sql(
        self,
        sql: str,
        max_rows: int = 50,
        session_id: Optional[int] = None,
    ) -> dict:
        """
        Execute a sandboxed, read-only SQL query.

        Safety measures:
        - Only SELECT statements allowed
        - Row count limited
        - Query timeout enforced
        - Full audit logging
        """
        start_time = time.time()

        # Validate: only SELECT allowed
        sql_stripped = sql.strip().upper()
        if not sql_stripped.startswith("SELECT"):
            raise ValueError("Only SELECT statements are allowed. Detected non-SELECT query.")

        # Block dangerous keywords
        dangerous = ["DROP", "DELETE", "UPDATE", "INSERT", "ALTER", "TRUNCATE", "CREATE", "GRANT"]
        for keyword in dangerous:
            if keyword in sql_stripped:
                raise ValueError(f"Query contains forbidden keyword: {keyword}")

        # Execute with timeout
        try:
            result = self.db.execute(
                text(f"SET LOCAL statement_timeout = '{settings.agent_query_timeout_seconds}s'; {sql} LIMIT {max_rows}")
            )
            columns = list(result.keys())
            rows = [dict(zip(columns, row)) for row in result.fetchall()]
        except Exception as e:
            elapsed_ms = int((time.time() - start_time) * 1000)
            self.log_action(
                session_id=session_id,
                action=AuditAction.SQL_QUERY,
                query=sql,
                execution_time_ms=elapsed_ms,
            )
            raise ValueError(f"Query execution failed: {e}")

        elapsed_ms = int((time.time() - start_time) * 1000)

        # Audit log
        self.log_action(
            session_id=session_id,
            action=AuditAction.SQL_QUERY,
            query=sql,
            result_count=len(rows),
            execution_time_ms=elapsed_ms,
        )

        return {
            "columns": columns,
            "rows": rows,
            "row_count": len(rows),
            "execution_time_ms": elapsed_ms,
            "query": sql,
            "warning": f"Results limited to {max_rows} rows" if len(rows) >= max_rows else None,
        }

    def get_schema_info(self) -> dict:
        """
        Return database schema information for agent introspection.

        This allows agents to understand the data model and write
        informed SQL queries without hardcoded knowledge.
        """
        inspector = inspect(self.db.bind)

        tables = []
        for table_name in inspector.get_table_names():
            columns = []
            for col in inspector.get_columns(table_name):
                columns.append({
                    "name": col["name"],
                    "type": str(col["type"]),
                    "nullable": col.get("nullable", True),
                })

            # Get row count
            try:
                count = self.db.execute(text(f"SELECT COUNT(*) FROM {table_name}")).scalar()
            except Exception:
                count = 0

            # Table descriptions
            descriptions = {
                "documents": "Ingested financial documents with processing status and provenance",
                "chunks": "Text chunks from documents with vector embeddings for semantic search",
                "document_metadata": "Flexible key-value metadata extracted from documents (EAV pattern)",
                "agent_sessions": "Tracked sessions for LLM agents with purpose and constraints",
                "audit_logs": "Immutable log of all agent actions for compliance",
            }

            tables.append({
                "name": table_name,
                "columns": columns,
                "row_count": count,
                "description": descriptions.get(table_name, ""),
            })

        # Get relationships
        relationships = [
            {"from": "chunks.document_id", "to": "documents.id", "type": "many-to-one"},
            {"from": "document_metadata.document_id", "to": "documents.id", "type": "many-to-one"},
            {"from": "audit_logs.session_id", "to": "agent_sessions.id", "type": "many-to-one"},
        ]

        # Get unique metadata keys
        try:
            meta_keys = self.db.query(DocumentMetadata.key).distinct().all()
            metadata_keys = [k[0] for k in meta_keys]
        except Exception:
            metadata_keys = []

        return {
            "tables": tables,
            "relationships": relationships,
            "metadata_keys": metadata_keys,
        }
