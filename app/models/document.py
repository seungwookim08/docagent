"""
Document data models — the core of DocAgent's data layer.

Design decisions:
- Documents track provenance (source, file_hash for dedup)
- Chunks store embeddings as pgvector Vector(1536) for semantic search
- DocumentMetadata uses EAV pattern for flexible metadata extraction
  (fund name, reporting period, amounts, etc.)
- All timestamps use UTC for consistency
"""

import enum
from datetime import datetime, timezone

from sqlalchemy import (
    Column, Integer, String, Text, DateTime, Float,
    ForeignKey, Enum, Index, UniqueConstraint,
)
from sqlalchemy.orm import relationship
from pgvector.sqlalchemy import Vector

from app.database import Base
from app.config import settings


class DocumentStatus(str, enum.Enum):
    """Processing status of a document."""
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"


class DocumentType(str, enum.Enum):
    """Type of financial document."""
    QUARTERLY_REPORT = "quarterly_report"
    INVESTOR_LETTER = "investor_letter"
    FUND_FACTSHEET = "fund_factsheet"
    PROSPECTUS = "prospectus"
    OTHER = "other"


class Document(Base):
    """
    Represents an ingested document.
    Tracks the full lifecycle from upload through processing.
    """
    __tablename__ = "documents"

    id = Column(Integer, primary_key=True, autoincrement=True)
    filename = Column(String(500), nullable=False)
    file_hash = Column(String(64), nullable=False, unique=True, index=True)
    file_size_bytes = Column(Integer, nullable=False)
    doc_type = Column(Enum(DocumentType), default=DocumentType.OTHER, nullable=False)
    status = Column(Enum(DocumentStatus), default=DocumentStatus.PENDING, nullable=False)
    source = Column(String(200), nullable=True)
    page_count = Column(Integer, nullable=True)
    total_chunks = Column(Integer, default=0)
    error_message = Column(Text, nullable=True)
    uploaded_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)
    processed_at = Column(DateTime, nullable=True)

    # Relationships
    chunks = relationship("Chunk", back_populates="document", cascade="all, delete-orphan")
    metadata_entries = relationship("DocumentMetadata", back_populates="document", cascade="all, delete-orphan")

    def __repr__(self):
        return f"<Document(id={self.id}, filename='{self.filename}', status={self.status})>"


class Chunk(Base):
    """
    A text chunk from a document with its vector embedding.

    Design: Chunks are the atomic unit that LLM agents search against.
    Each chunk carries enough context (document_id, chunk_index, page_number)
    for an agent to trace back to the source — critical for financial compliance.
    """
    __tablename__ = "chunks"

    id = Column(Integer, primary_key=True, autoincrement=True)
    document_id = Column(Integer, ForeignKey("documents.id", ondelete="CASCADE"), nullable=False)
    chunk_index = Column(Integer, nullable=False)
    content = Column(Text, nullable=False)
    token_count = Column(Integer, nullable=False)
    page_number = Column(Integer, nullable=True)
    embedding = Column(Vector(settings.embedding_dimensions), nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)

    # Relationships
    document = relationship("Document", back_populates="chunks")

    __table_args__ = (
        Index("ix_chunks_document_id", "document_id"),
        UniqueConstraint("document_id", "chunk_index", name="uq_chunk_per_doc"),
    )

    def __repr__(self):
        return f"<Chunk(id={self.id}, doc_id={self.document_id}, index={self.chunk_index})>"


class DocumentMetadata(Base):
    """
    Flexible key-value metadata extracted from documents.

    EAV pattern allows agents to discover and filter on arbitrary metadata
    without schema changes. Each entry tracks who/what extracted it and
    with what confidence — enabling trust scoring for agent decisions.

    Example entries:
        key="fund_name", value="Blackstone Real Estate Fund IX"
        key="reporting_period", value="Q3 2024"
        key="nav_per_share", value="142.57"
    """
    __tablename__ = "document_metadata"

    id = Column(Integer, primary_key=True, autoincrement=True)
    document_id = Column(Integer, ForeignKey("documents.id", ondelete="CASCADE"), nullable=False)
    key = Column(String(200), nullable=False)
    value = Column(Text, nullable=False)
    value_type = Column(String(50), default="string")  # string, number, date, currency
    confidence = Column(Float, default=1.0)  # 0.0 to 1.0
    extracted_by = Column(String(100), default="system")  # system, agent, human
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)

    # Relationships
    document = relationship("Document", back_populates="metadata_entries")

    __table_args__ = (
        Index("ix_metadata_document_id", "document_id"),
        Index("ix_metadata_key", "key"),
    )

    def __repr__(self):
        return f"<DocumentMetadata(doc_id={self.document_id}, key='{self.key}')>"
