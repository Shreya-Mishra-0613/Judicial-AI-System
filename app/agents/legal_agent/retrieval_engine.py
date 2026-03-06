"""
app/agents/legal_agent/retrieval_engine.py
────────────────────────────────────────────
Vector-based precedent retrieval using FAISS or ChromaDB.

This engine:
1. Converts query text to a dense vector (TF-IDF stub or OpenAI embedding)
2. Performs approximate nearest-neighbour search in the vector index
3. Returns ranked precedent metadata

For the TF-IDF stub (no API key required), embeddings are 768-dimensional
random unit vectors seeded from the text hash — suitable for structural
testing.  Swap `_embed` for a real encoder in production.
"""

from __future__ import annotations

import hashlib
import os
from typing import Any, Dict, List, Optional

import numpy as np

from app.core.config import settings
from app.utils.logger import get_logger

logger = get_logger(__name__)

_DIM = settings.vector_embedding_dim


def _embed_stub(text: str) -> np.ndarray:
    """
    Deterministic pseudo-embedding derived from text hash.
    Replace with a real embedding model in production.
    """
    seed = int(hashlib.md5(text.encode()).hexdigest(), 16) % (2**31)
    rng = np.random.default_rng(seed)
    vec = rng.standard_normal(_DIM).astype(np.float32)
    norm = np.linalg.norm(vec)
    return vec / norm if norm > 0 else vec


class RetrievalEngine:
    """
    Vector retrieval engine with FAISS backend (default) or ChromaDB.

    Usage
    -----
    engine = RetrievalEngine()
    engine.index_texts(texts, metadata_list)
    results = engine.query(query_text, top_k=5)
    """

    def __init__(self) -> None:
        self._backend = settings.vector_db_backend
        self._db_path = settings.vector_db_path
        self._index: Any = None
        self._metadata: List[Dict[str, Any]] = []
        self._initialized = False

    def _ensure_initialized(self) -> None:
        if self._initialized:
            return
        if self._backend == "faiss":
            self._init_faiss()
        else:
            self._init_chroma()
        self._initialized = True

    def _init_faiss(self) -> None:
        try:
            import faiss  # noqa: PLC0415

            self._index = faiss.IndexFlatIP(_DIM)  # inner-product (cosine on unit vecs)
            logger.info("faiss_index_initialized", dim=_DIM)
        except ImportError:
            logger.warning("faiss_not_installed", hint="pip install faiss-cpu")
            self._index = None

    def _init_chroma(self) -> None:
        try:
            import chromadb  # noqa: PLC0415

            client = chromadb.PersistentClient(path=self._db_path)
            self._index = client.get_or_create_collection("legal_precedents")
            logger.info("chroma_collection_initialized", path=self._db_path)
        except ImportError:
            logger.warning("chromadb_not_installed", hint="pip install chromadb")
            self._index = None

    def index_texts(
        self, texts: List[str], metadata: List[Dict[str, Any]]
    ) -> None:
        """
        Add *texts* and associated *metadata* to the vector index.
        """
        self._ensure_initialized()
        if self._index is None:
            logger.warning("retrieval_index_unavailable_skip_indexing")
            return

        embeddings = np.stack([_embed_stub(t) for t in texts])

        if self._backend == "faiss":
            import faiss  # noqa: PLC0415

            self._index.add(embeddings)
            self._metadata.extend(metadata)
        else:
            ids = [m.get("id", str(i)) for i, m in enumerate(metadata)]
            self._index.add(
                ids=ids,
                documents=texts,
                embeddings=embeddings.tolist(),
                metadatas=metadata,
            )
        logger.info("texts_indexed", count=len(texts))

    def query(
        self, query_text: str, top_k: int = 3
    ) -> List[Dict[str, Any]]:
        """
        Retrieve top-k most similar documents to *query_text*.
        """
        self._ensure_initialized()
        if self._index is None:
            return []

        q_vec = _embed_stub(query_text).reshape(1, -1)

        if self._backend == "faiss":
            import faiss  # noqa: PLC0415

            if self._index.ntotal == 0:
                return []
            k = min(top_k, self._index.ntotal)
            distances, indices = self._index.search(q_vec, k)
            results = []
            for dist, idx in zip(distances[0], indices[0]):
                if idx < 0 or idx >= len(self._metadata):
                    continue
                meta = dict(self._metadata[idx])
                meta["similarity"] = round(float(dist), 4)
                results.append(meta)
            return results
        else:
            res = self._index.query(
                query_embeddings=q_vec.tolist(), n_results=top_k
            )
            results = []
            for i, meta in enumerate(res.get("metadatas", [[]])[0]):
                distances = res.get("distances", [[]])[0]
                meta = dict(meta)
                meta["similarity"] = round(1 - distances[i], 4) if distances else 0.0
                results.append(meta)
            return results
