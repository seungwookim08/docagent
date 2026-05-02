"""
Document ingestion router — upload and process documents.

Endpoints:
- POST /ingest/upload — Upload a PDF for processing
- GET /ingest/status/{doc_id} — Check processing status
- GET /ingest/documents — List all ingested documents
"""

import logging
from typing import Optional

from fastapi import APIRouter, Depends, UploadFile, File, Form, HTTPException, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.services.document import DocumentService
from app.schemas.document import (
    DocumentUploadResponse,
    DocumentResponse,
    DocumentListResponse,
    ProcessingStatusResponse,
    MetadataItem,
)
from app.config import settings

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/ingest", tags=["ingest"])


@router.post("/upload", response_model=DocumentUploadResponse)
def upload_document(
    file: UploadFile = File(..., description="PDF file to ingest"),
    doc_type: str = Form(default="other", description="Document type classification"),
    source: Optional[str] = Form(default=None, description="Document source/origin"),
    db: Session = Depends(get_db),
):
    """
    Upload and process a PDF document.

    The document goes through the full pipeline:
    1. PDF text extraction
    2. Text chunking with overlap
    3. Embedding generation
    4. Storage in Postgres with pgvector

    Duplicate files are detected via SHA-256 hash.
    """
    # Validate file type
    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are supported")

    # Read file
    file_bytes = file.file.read()

    # Validate size
    max_bytes = settings.max_file_size_mb * 1024 * 1024
    if len(file_bytes) > max_bytes:
        raise HTTPException(
            status_code=413,
            detail=f"File too large. Maximum size: {settings.max_file_size_mb}MB",
        )

    # Process
    service = DocumentService(db)
    try:
        document = service.ingest_document(
            file_bytes=file_bytes,
            filename=file.filename,
            doc_type=doc_type,
            source=source,
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    return DocumentUploadResponse(
        document_id=document.id,
        filename=document.filename,
        status=document.status.value,
        message=f"Document processed successfully. {document.total_chunks} chunks created.",
    )


@router.get("/status/{document_id}", response_model=ProcessingStatusResponse)
def get_processing_status(
    document_id: int,
    db: Session = Depends(get_db),
):
    """Check the processing status of a document."""
    service = DocumentService(db)
    document = service.get_document(document_id)

    if not document:
        raise HTTPException(status_code=404, detail=f"Document {document_id} not found")

    return ProcessingStatusResponse(
        document_id=document.id,
        filename=document.filename,
        status=document.status.value,
        total_chunks=document.total_chunks,
        error_message=document.error_message,
        uploaded_at=document.uploaded_at,
        processed_at=document.processed_at,
    )


@router.get("/documents", response_model=DocumentListResponse)
def list_documents(
    doc_type: Optional[str] = Query(default=None, description="Filter by document type"),
    status: Optional[str] = Query(default=None, description="Filter by status"),
    limit: int = Query(default=50, le=200, description="Max results"),
    offset: int = Query(default=0, ge=0, description="Offset for pagination"),
    db: Session = Depends(get_db),
):
    """List all ingested documents with optional filters."""
    service = DocumentService(db)
    documents, total = service.list_documents(
        doc_type=doc_type,
        status=status,
        limit=limit,
        offset=offset,
    )

    return DocumentListResponse(
        documents=[
            DocumentResponse(
                id=doc.id,
                filename=doc.filename,
                file_hash=doc.file_hash,
                file_size_bytes=doc.file_size_bytes,
                doc_type=doc.doc_type.value,
                status=doc.status.value,
                source=doc.source,
                page_count=doc.page_count,
                total_chunks=doc.total_chunks,
                error_message=doc.error_message,
                uploaded_at=doc.uploaded_at,
                processed_at=doc.processed_at,
                metadata=[
                    MetadataItem(
                        key=m.key,
                        value=m.value,
                        value_type=m.value_type,
                        confidence=m.confidence,
                        extracted_by=m.extracted_by,
                    )
                    for m in doc.metadata_entries
                ],
            )
            for doc in documents
        ],
        total=total,
        limit=limit,
        offset=offset,
    )
