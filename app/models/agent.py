"""
Agent session and audit models.

Every interaction an LLM agent has with DocAgent is tracked:
- Sessions group related queries under a named agent with constraints
- AuditLog records every query for compliance and observability

This is critical for financial applications where you need to answer:
"What did the AI look at before making this recommendation?"
"""

import enum
from datetime import datetime, timezone

from sqlalchemy import (
    Column, Integer, String, Text, DateTime, JSON,
    ForeignKey, Enum, Index,
)
from sqlalchemy.orm import relationship

from app.database import Base


class AgentSession(Base):
    """
    Tracks an agent's interaction session.

    Agents must create a session before querying, declaring their
    purpose and constraints. This enables:
    - Audit trails for compliance
    - Rate limiting per session
    - Constraint enforcement (e.g., "only access fund X data")
    """
    __tablename__ = "agent_sessions"

    id = Column(Integer, primary_key=True, autoincrement=True)
    agent_name = Column(String(200), nullable=False)
    purpose = Column(Text, nullable=False)
    constraints = Column(JSON, nullable=True)  # {"allowed_doc_types": ["quarterly_report"]}
    started_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)
    ended_at = Column(DateTime, nullable=True)
    total_queries = Column(Integer, default=0)

    # Relationships
    audit_logs = relationship("AuditLog", back_populates="session", cascade="all, delete-orphan")

    def __repr__(self):
        return f"<AgentSession(id={self.id}, agent='{self.agent_name}')>"


class AuditAction(str, enum.Enum):
    """Types of auditable agent actions."""
    SEARCH = "search"
    SQL_QUERY = "sql_query"
    SCHEMA_INSPECT = "schema_inspect"
    TOOL_LIST = "tool_list"
    METADATA_READ = "metadata_read"


class AuditLog(Base):
    """
    Immutable log of every agent action.

    Designed for post-hoc analysis: "The agent searched for 'fund performance'
    across 3 documents, then ran a SQL query filtering by reporting_period='Q3 2024',
    and retrieved 12 chunks before generating the investor update."
    """
    __tablename__ = "audit_logs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    session_id = Column(Integer, ForeignKey("agent_sessions.id", ondelete="CASCADE"), nullable=False)
    action = Column(Enum(AuditAction), nullable=False)
    query = Column(Text, nullable=True)
    parameters = Column(JSON, nullable=True)
    result_count = Column(Integer, nullable=True)
    execution_time_ms = Column(Integer, nullable=True)
    timestamp = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)

    # Relationships
    session = relationship("AgentSession", back_populates="audit_logs")

    __table_args__ = (
        Index("ix_audit_session_id", "session_id"),
        Index("ix_audit_timestamp", "timestamp"),
    )

    def __repr__(self):
        return f"<AuditLog(id={self.id}, action={self.action}, session={self.session_id})>"
