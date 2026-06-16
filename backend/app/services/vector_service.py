"""
Vector Store Service.

Manages ChromaDB operations: adding documents, querying, and duplicate detection.
Phase 2: Rich metadata storage with page numbers and source tracking.
"""

import json

import chromadb
from chromadb.config import Settings as ChromaSettings
from loguru import logger

from app.models.schemas import ChunkMetadata


class VectorService:
    """Handles all ChromaDB vector store operations."""

    def __init__(self, persist_dir: str, collection_name: str) -> None:
        self._persist_dir = persist_dir
        self._collection_name = collection_name
        self._client: chromadb.ClientAPI | None = None
        self._collection: chromadb.Collection | None = None

    def _ensure_client(self) -> None:
        """Initialize ChromaDB client and collection if not already done."""
        if self._client is None:
            logger.info("Initializing ChromaDB at: {}", self._persist_dir)
            self._client = chromadb.PersistentClient(
                path=self._persist_dir,
                settings=ChromaSettings(anonymized_telemetry=False),
            )
            self._collection = self._client.get_or_create_collection(
                name=self._collection_name,
                metadata={"hnsw:space": "cosine"},
            )
            logger.info(
                "ChromaDB collection '{}' ready ({} documents)",
                self._collection_name,
                self._collection.count(),
            )

    @property
    def collection(self) -> chromadb.Collection:
        """Access the ChromaDB collection, initializing if needed."""
        self._ensure_client()
        assert self._collection is not None
        return self._collection

    def add_documents(
        self,
        document_id: str,
        chunks: list[str],
        embeddings: list[list[float]],
        filename: str,
        sha256: str,
        chunk_metadatas: list[ChunkMetadata] | None = None,
    ) -> int:
        """
        Add document chunks with embeddings to ChromaDB.

        Args:
            document_id: Unique document identifier.
            chunks: List of text chunks.
            embeddings: Corresponding embedding vectors.
            filename: Original sanitized filename.
            sha256: SHA256 hash of the original file.
            chunk_metadatas: Optional rich metadata from Phase 2 pipeline.

        Returns:
            Number of chunks added.
        """
        ids = [f"{document_id}_chunk_{i}" for i in range(len(chunks))]
        metadatas: list[dict] = []

        for i in range(len(chunks)):
            meta: dict = {
                "document_id": document_id,
                "chunk_index": i,
                "filename": filename,
                "sha256": sha256,
            }

            # Phase 2: Add rich metadata if available
            if chunk_metadatas and i < len(chunk_metadatas):
                cm = chunk_metadatas[i]
                meta["page_numbers"] = json.dumps(cm.page_numbers)
                meta["source"] = cm.source or filename
            else:
                meta["page_numbers"] = json.dumps([])
                meta["source"] = filename

            metadatas.append(meta)

        self.collection.add(
            ids=ids,
            embeddings=embeddings,
            documents=chunks,
            metadatas=metadatas,
        )

        logger.info(
            "Added {} chunks for document '{}' (id: {})",
            len(chunks),
            filename,
            document_id,
        )
        return len(chunks)

    def query(
        self, query_embedding: list[float], top_k: int = 5
    ) -> dict:
        """
        Query ChromaDB for similar documents.

        Args:
            query_embedding: Query embedding vector.
            top_k: Number of results to return.

        Returns:
            ChromaDB query results dict.
        """
        if self.collection.count() == 0:
            logger.warning("ChromaDB collection is empty — no documents to search")
            return {"ids": [[]], "documents": [[]], "metadatas": [[]], "distances": [[]]}

        results = self.collection.query(
            query_embeddings=[query_embedding],
            n_results=min(top_k, self.collection.count()),
            include=["documents", "metadatas", "distances"],
        )

        logger.debug("Query returned {} results", len(results["ids"][0]))
        return results

    def check_duplicate(self, sha256: str) -> bool:
        """Check if a document with the given SHA256 hash already exists."""
        results = self.collection.get(
            where={"sha256": sha256},
            limit=1,
        )
        is_duplicate = len(results["ids"]) > 0
        if is_duplicate:
            logger.info("Duplicate document detected: SHA256={}", sha256[:16] + "...")
        return is_duplicate

    def delete_document(self, document_id: str) -> None:
        """Delete all document chunks from ChromaDB for the given document_id."""
        self._ensure_client()
        self.collection.delete(where={"document_id": document_id})
        logger.info("Deleted document chunks for document_id: {}", document_id)

    def get_document_count(self) -> int:
        """Return total number of chunks in the collection."""
        return self.collection.count()

