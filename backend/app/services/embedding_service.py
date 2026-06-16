"""
Embedding Service.

Generates vector embeddings using BAAI/bge-small-en-v1.5 via sentence-transformers.
Uses a singleton pattern to avoid reloading the model on every request.
"""

from sentence_transformers import SentenceTransformer
from loguru import logger


class EmbeddingService:
    """Generates embeddings using a local sentence-transformer model."""

    def __init__(self, model_name: str = "BAAI/bge-small-en-v1.5") -> None:
        """
        Initialize the embedding service.

        Args:
            model_name: HuggingFace model identifier for the embedding model.
        """
        self._model_name = model_name
        self._model: SentenceTransformer | None = None
        self._cache: dict[str, list[float]] = {}

    def _load_model(self) -> SentenceTransformer:
        """
        Lazy-load the embedding model.

        Returns:
            Loaded SentenceTransformer model.
        """
        if self._model is None:
            logger.info("Loading embedding model: {}", self._model_name)
            self._model = SentenceTransformer(self._model_name)
            logger.info("Embedding model loaded successfully")
        return self._model

    @property
    def model(self) -> SentenceTransformer:
        """Access the loaded model, initializing if needed."""
        return self._load_model()

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        """
        Generate embeddings for a list of text strings.
        Caches results to avoid redundant local encoder runs.
        """
        if not texts:
            return []

        results: list[list[float] | None] = [None] * len(texts)
        texts_to_embed = []
        indices_to_embed = []

        # Check cache first
        for idx, text in enumerate(texts):
            if text in self._cache:
                results[idx] = self._cache[text]
            else:
                texts_to_embed.append(text)
                indices_to_embed.append(idx)

        # Embed remaining texts
        if texts_to_embed:
            logger.debug(
                "Generating embeddings for {} texts (cached: {})",
                len(texts_to_embed),
                len(texts) - len(texts_to_embed)
            )
            embedded = self.model.encode(
                texts_to_embed,
                batch_size=32,
                show_progress_bar=False,
                normalize_embeddings=True,
            ).tolist()

            # Cache and insert into results
            for sub_idx, emb in enumerate(embedded):
                orig_idx = indices_to_embed[sub_idx]
                text = texts_to_embed[sub_idx]
                self._cache[text] = emb
                results[orig_idx] = emb
        else:
            logger.debug("Retrieving all {} embeddings from cache", len(texts))

        # Assert no None values remain
        return [r for r in results if r is not None]

    def embed_query(self, query: str) -> list[float]:
        """
        Generate an embedding for a single query.
        Caches results to avoid redundant local encoder runs.
        """
        # BGE models recommend a query instruction prefix
        prefixed_query = f"Represent this sentence for searching relevant passages: {query}"

        # Check cache
        if prefixed_query in self._cache:
            logger.debug("Retrieving query embedding from cache")
            return self._cache[prefixed_query]

        logger.debug("Generating query embedding")
        embedding = self.model.encode(
            [prefixed_query],
            batch_size=1,
            show_progress_bar=False,
            normalize_embeddings=True,
        )

        emb_list = embedding[0].tolist()
        self._cache[prefixed_query] = emb_list
        return emb_list

    @property
    def dimension(self) -> int:
        """Return the embedding dimension of the loaded model."""
        return self.model.get_sentence_embedding_dimension()
