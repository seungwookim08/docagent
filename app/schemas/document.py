"""
Pydantic schemas for document-related request/response models.

These schemas define the API contract — what clients send and receive.
Designed to be information-rich for LLM agents: every response includes
provenance metadata so agents can reason about data quality.
"""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field


# ── Request Schemas ──

class DocumentUploadResponse(BaseModel):
    """Response after uploading a document for processing."""
    document_id: int
    filename: str
    status: str
    message: str


class DocumentFilter(BaseModel):
    """Filters for listing documents."""
    doc_type: Optional[str] = None
    status: Optional[str] = None
    source: Optional[str] = None
    uploaded_after: Optional[datetime] = None
    uploaded_before: Optional[datetime] = None
    limit: int = Field(default=50, le=200)
    offset: int = Field(default=0, ge=0)


# ── Response Schemas ──

class MetadataItem(BaseModel):
    """A single metadata entry for a document."""
    key: str
    value: str
    value_type: str = "string"
    confidence: float = 1.0
    extracted_by: str = "system"


class ChunkResponse(BaseModel):
    """A document chunk with optional embedding info."""
    chunk_id: int
    chunk_index: int
    content: str
    token_count: int
    page_number: Optional[int] = None
    has_embedding: bool = True

    model_config = {"from_attributes": True}


class DocumentResponse(BaseModel):
    """Full document representation."""
    id: int
    filename: str
    file_hash: str
    file_size_bytes: int
    doc_type: str
    status: str
    source: Optional[str] = None
    page_count: Optional[int] = None
    total_chunks: int
    error_message: Optional[str] = None
    uploaded_at: datetime
    processed_at: Optional[datetime] = None
    metadata: list[MetadataItem] = []

    model_config = {"from_attributes": True}


class DocumentListResponse(BaseModel):
    """Paginated list of documents."""
    documents: list[DocumentResponse]
    total: int
    limit: int
    offset: int


class ProcessingStatusResponse(BaseModel):
    """Status of document processing pipeline."""
    document_id: int
    filename: str
    status: str
    total_chunks: int
    error_message: Optional[str] = None
    uploaded_at: datetime
    processed_at: Optional[datetime] = None
