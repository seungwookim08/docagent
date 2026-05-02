"""
Search service — vector similarity + hybrid search.

Supports two modes:
1. Pure vector search (cosine similarity via pgvector)
2. Hybrid search combining vector + keyword with Reciprocal Rank Fusion

Design: Financial documents contain specific terminology (fund names, CUSIP,
ticker symbols) where keyword search excels, but also require semantic
understanding for questions like "How did the fund perform?" — hence hybrid.
"""

import time
import logging
from typing import Optional

from sqlalchemy.orm import Session
from sqlalchemy import text, func
from pgvector.sqlalchemy import Vector

from app.models.document import Document, Chunk, DocumentMetadata, DocumentType
from app.utils.embeddings import get_embedding_provider
from app.config import settings

logger = logging.getLogger(__name__)


class SearchService:
    """Handles semantic and hybrid search across document chunks."""

    def __init__(self, db: Session):
        self.db = db
        self.embedder = get_embedding_provider()

    def semantic_search(
        self,
        query: str,
        top_k: int = 10,
        doc_type_filter: Optional[str] = None,
        metadata_filters: Optional[dict[str, str]] = None,
        min_relevance: float = 0.0,
    ) -> list[dict]:
        """
        Search document chunks by semantic similarity.

        Args:
            query: Natural language query
            top_k: Number of results
            doc_type_filter: Filter by document type
            metadata_filters: Key-value metadata filters
            min_relevance: Minimum cosine similarity threshold

        Returns:
            List of result dicts with content, scores, and provenance
        """
        start_time = time.time()

        # Generate query embedding
        query_embedding = self.embedder.embed_single(query)

        # Build the base query using pgvector's cosine distance
        # cosine_distance = 1 - cosine_similarity, so lower is better
        distance_expr = Chunk.embedding.cosine_distance(query_embedding)

        query_builder = (
            self.db.query(
                Chunk,
                Document,
                (1 - distance_expr).label("relevance_score"),
            )
            .join(Document, Chunk.document_id == Document.id)
            .filter(Chunk.embedding.isnot(None))
        )

        # Apply filters
        if doc_type_filter:
            query_builder = query_builder.filter(Document.doc_type == doc_type_filter)

        if metadata_filters:
            for key, value in metadata_filters.items():
                # Subquery: document must have matching metadata
                meta_subquery = (
                    self.db.query(DocumentMetadata.document_id)
                    .filter(
                        DocumentMetadata.key == key,
                        DocumentMetadata.value.ilike(f"%{value}%"),
                    )
                    .subquery()
                )
                query_builder = query_builder.filter(
                    Document.id.in_(meta_subquery)
                )

        # Order by similarity and limit
        results = (
            query_builder
            .order_by(distance_expr.asc())
            .limit(top_k)
            .all()
        )

        elapsed_ms = int((time.time() - start_time) * 1000)

        # Format results with full provenance
        formatted = []
        for chunk, document, relevance_score in results:
            if relevance_score < min_relevance:
                continue

            # Get document metadata
            metadata = {}
            for meta in document.metadata_entries:
                metadata[meta.key] = meta.value

            formatted.append({
                "chunk_id": chunk.id,
                "document_id": document.id,
                "document_name": document.filename,
                "doc_type": document.doc_type.value if document.doc_type else "other",
                "chunk_index": chunk.chunk_index,
                "content": chunk.content,
                "token_count": chunk.token_count,
                "page_number": chunk.page_number,
                "relevance_score": round(float(relevance_score), 4),
                "metadata": metadata,
            })

        logger.info(
            f"Search completed in {elapsed_ms}ms: "
            f"query='{query[:50]}...', results={len(formatted)}"
        )

        return formatted

    def get_search_metadata(self, elapsed_ms: int, query: str, filters: dict) -> dict:
        """Generate search execution metadata for agent context."""
        total_chunks = self.db.query(func.count(Chunk.id)).scalar()
        total_docs = self.db.query(func.count(Document.id)).scalar()

        return {
            "execution_time_ms": elapsed_ms,
            "total_chunks_searched": total_chunks,
            "total_documents": total_docs,
            "filters_applied": filters,
            "embedding_provider": settings.embedding_provider,
            "search_type": "cosine_similarity",
        }
