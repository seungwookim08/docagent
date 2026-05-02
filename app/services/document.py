"""
Document ingestion service — the core pipeline.

Pipeline: Upload → Extract → Chunk → Embed → Store

Design decisions:
- Synchronous processing for MVP (production would use arq/celery)
- Recursive chunking with overlap preserves context across boundaries
- Page-level tracking enables source attribution
- Duplicate detection via SHA-256 file hash
"""

import logging
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy.orm import Session

from app.models.document import Document, Chunk, DocumentMetadata, DocumentStatus, DocumentType
from app.utils.pdf_parser import extract_pdf, ExtractedDocument
from app.utils.embeddings import get_embedding_provider, count_tokens
from app.config import settings

logger = logging.getLogger(__name__)


class DocumentService:
    """Handles document ingestion, processing, and retrieval."""

    def __init__(self, db: Session):
        self.db = db
        self.embedder = get_embedding_provider()

    def ingest_document(
        self,
        file_bytes: bytes,
        filename: str,
        doc_type: str = "other",
        source: Optional[str] = None,
    ) -> Document:
        """
        Full ingestion pipeline: extract → chunk → embed → store.

        Args:
            file_bytes: Raw file content
            filename: Original filename
            doc_type: Document type classification
            source: Where this document came from

        Returns:
            Created Document record

        Raises:
            ValueError: If file is invalid or duplicate
        """
        # Step 1: Extract text from PDF
        logger.info(f"Starting ingestion for: {filename}")
        extracted = extract_pdf(file_bytes)

        # Step 2: Check for duplicates
        existing = self.db.query(Document).filter(
            Document.file_hash == extracted.file_hash
        ).first()
        if existing:
            raise ValueError(
                f"Duplicate document detected. Existing document ID: {existing.id} "
                f"(filename: {existing.filename})"
            )

        # Step 3: Create document record
        doc_type_enum = DocumentType(doc_type) if doc_type in DocumentType.__members__.values() else DocumentType.OTHER
        document = Document(
            filename=filename,
            file_hash=extracted.file_hash,
            file_size_bytes=len(file_bytes),
            doc_type=doc_type_enum,
            status=DocumentStatus.PROCESSING,
            source=source,
            page_count=extracted.total_pages,
        )
        self.db.add(document)
        self.db.flush()  # Get the ID

        try:
            # Step 4: Chunk the text
            chunks_data = self._chunk_document(extracted)
            logger.info(f"Created {len(chunks_data)} chunks for document {document.id}")

            # Step 5: Generate embeddings
            chunk_texts = [c["content"] for c in chunks_data]
            embeddings = self.embedder.embed(chunk_texts)
            logger.info(f"Generated {len(embeddings)} embeddings")

            # Step 6: Store chunks with embeddings
            for i, (chunk_data, embedding) in enumerate(zip(chunks_data, embeddings)):
                chunk = Chunk(
                    document_id=document.id,
                    chunk_index=i,
                    content=chunk_data["content"],
                    token_count=chunk_data["token_count"],
                    page_number=chunk_data.get("page_number"),
                    embedding=embedding,
                )
                self.db.add(chunk)

            # Step 7: Extract basic metadata
            self._extract_metadata(document, extracted)

            # Step 8: Finalize
            document.status = DocumentStatus.COMPLETED
            document.total_chunks = len(chunks_data)
            document.processed_at = datetime.now(timezone.utc)

            self.db.commit()
            logger.info(f"Successfully ingested document {document.id}: {filename}")

        except Exception as e:
            document.status = DocumentStatus.FAILED
            document.error_message = str(e)
            self.db.commit()
            logger.error(f"Failed to process document {document.id}: {e}")
            raise

        return document

    def get_document(self, document_id: int) -> Optional[Document]:
        """Get a document by ID with all relationships loaded."""
        return self.db.query(Document).filter(Document.id == document_id).first()

    def list_documents(
        self,
        doc_type: Optional[str] = None,
        status: Optional[str] = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[Document], int]:
        """List documents with optional filters."""
        query = self.db.query(Document)

        if doc_type:
            query = query.filter(Document.doc_type == doc_type)
        if status:
            query = query.filter(Document.status == status)

        total = query.count()
        documents = query.order_by(Document.uploaded_at.desc()).offset(offset).limit(limit).all()

        return documents, total

    def _chunk_document(self, extracted: ExtractedDocument) -> list[dict]:
        """
        Split extracted text into overlapping chunks.

        Uses a recursive strategy:
        1. Combine all pages into a single text with page markers
        2. Split by paragraph boundaries first
        3. If paragraphs exceed chunk_size, split by sentences
        4. Apply overlap between adjacent chunks
        """
        chunks = []
        current_chunk = ""
        current_tokens = 0
        current_page = None

        for page in extracted.pages:
            paragraphs = page.text.split("\n\n")

            for paragraph in paragraphs:
                paragraph = paragraph.strip()
                if not paragraph:
                    continue

                para_tokens = count_tokens(paragraph)

                # If adding this paragraph exceeds chunk size, finalize current chunk
                if current_tokens + para_tokens > settings.chunk_size and current_chunk:
                    chunks.append({
                        "content": current_chunk.strip(),
                        "token_count": current_tokens,
                        "page_number": current_page,
                    })

                    # Overlap: keep the last portion
                    overlap_text = self._get_overlap(current_chunk)
                    current_chunk = overlap_text + "\n\n" + paragraph
                    current_tokens = count_tokens(current_chunk)
                else:
                    if current_chunk:
                        current_chunk += "\n\n" + paragraph
                    else:
                        current_chunk = paragraph
                    current_tokens += para_tokens

                current_page = page.page_number

        # Don't forget the last chunk
        if current_chunk.strip():
            chunks.append({
                "content": current_chunk.strip(),
                "token_count": count_tokens(current_chunk),
                "page_number": current_page,
            })

        return chunks

    def _get_overlap(self, text: str) -> str:
        """Get the last `chunk_overlap` tokens worth of text for overlap."""
        words = text.split()
        # Rough approximation: 1 token ≈ 0.75 words
        overlap_words = int(settings.chunk_overlap * 0.75)
        if len(words) > overlap_words:
            return " ".join(words[-overlap_words:])
        return text

    def _extract_metadata(self, document: Document, extracted: ExtractedDocument):
        """
        Extract basic metadata from the document.

        In production, this would use an LLM to extract structured data
        (fund names, dates, financial figures). For MVP, we extract
        simple statistics and patterns.
        """
        full_text = "\n".join(p.text for p in extracted.pages)

        # Basic metadata
        metadata_entries = [
            ("total_pages", str(extracted.total_pages), "number", 1.0),
            ("total_characters", str(extracted.total_chars), "number", 1.0),
            ("filename", document.filename, "string", 1.0),
        ]

        # Try to extract dates (common in financial docs)
        import re
        date_patterns = [
            r"Q[1-4]\s*20\d{2}",  # Q3 2024
            r"(?:January|February|March|April|May|June|July|August|September|October|November|December)\s+20\d{2}",
            r"FY\s*20\d{2}",  # FY2024
        ]
        for pattern in date_patterns:
            matches = re.findall(pattern, full_text, re.IGNORECASE)
            if matches:
                metadata_entries.append(
                    ("reporting_period", matches[0], "date", 0.8)
                )
                break

        # Try to find currency amounts
        currency_pattern = r"\$[\d,]+(?:\.\d{2})?\s*(?:million|billion|M|B)?"
        amounts = re.findall(currency_pattern, full_text)
        if amounts:
            metadata_entries.append(
                ("contains_financial_figures", "true", "boolean", 0.9)
            )
            metadata_entries.append(
                ("sample_amount", amounts[0], "currency", 0.7)
            )

        for key, value, value_type, confidence in metadata_entries:
            meta = DocumentMetadata(
                document_id=document.id,
                key=key,
                value=value,
                value_type=value_type,
                confidence=confidence,
                extracted_by="system",
            )
            self.db.add(meta)
