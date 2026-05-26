import logging
import hashlib
import math
import re
from http import HTTPStatus
from pathlib import Path
from typing import Any

from app.core.config import settings


COLLECTION_NAME = "robot_support"
LATIN_TOKEN_PATTERN = re.compile(r"[a-z0-9_]+")
CJK_TEXT_PATTERN = re.compile(r"[\u4e00-\u9fff]+")
logger = logging.getLogger(__name__)


def tokenize_text(text: str) -> list[str]:
    normalized = text.lower()
    tokens = LATIN_TOKEN_PATTERN.findall(normalized)

    for cjk_text in CJK_TEXT_PATTERN.findall(normalized):
        tokens.extend(cjk_text)
        for size in (2, 3):
            if len(cjk_text) >= size:
                tokens.extend(cjk_text[index : index + size] for index in range(len(cjk_text) - size + 1))

    return tokens


class HashEmbeddingProvider:
    """Deterministic fallback embedding provider used only when external embeddings are unavailable."""

    def __init__(self, dimension: int | None = None):
        self.dimension = dimension or settings.embedding_dimension
        self.last_mode = "hash"

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        self.last_mode = "hash"
        return [self._embed(text) for text in texts]

    def embed_query(self, text: str) -> list[float]:
        self.last_mode = "hash"
        return self._embed(text)

    def _embed(self, text: str) -> list[float]:
        vector = [0.0] * self.dimension
        for token in tokenize_text(text):
            digest = hashlib.md5(token.encode("utf-8")).digest()
            index = int.from_bytes(digest[:4], "little") % self.dimension
            vector[index] += 1.0

        return _normalize(vector)


class DashScopeEmbeddingProvider:
    def __init__(
        self,
        model: str | None = None,
        dimension: int | None = None,
        batch_size: int | None = None,
        fallback: HashEmbeddingProvider | None = None,
    ):
        self.model = model or settings.embedding_model
        self.dimension = dimension or settings.embedding_dimension
        self.batch_size = max(1, batch_size or settings.embedding_batch_size)
        self.fallback = fallback or HashEmbeddingProvider(self.dimension)
        self.last_mode = "dashscope"

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return self._embed(texts, text_type="document")

    def embed_query(self, text: str) -> list[float]:
        return self._embed([text], text_type="query")[0]

    def _embed(self, texts: list[str], text_type: str) -> list[list[float]]:
        if not texts:
            return []
        if not settings.dashscope_api_key:
            return self._fallback(texts, "DASHSCOPE_API_KEY is not configured")

        try:
            import dashscope

            embeddings: list[list[float]] = []
            for start in range(0, len(texts), self.batch_size):
                batch = texts[start : start + self.batch_size]
                response = dashscope.TextEmbedding.call(
                    api_key=settings.dashscope_api_key,
                    model=self.model,
                    input=batch,
                    text_type=text_type,
                    dimension=self.dimension,
                )
                status_code = getattr(response, "status_code", HTTPStatus.OK)
                if status_code != HTTPStatus.OK:
                    message = getattr(response, "message", "")
                    code = getattr(response, "code", "")
                    raise RuntimeError(f"DashScope embedding failed: code={code}, message={message}")

                embeddings.extend(_extract_dashscope_embeddings(response, expected_count=len(batch)))

            self.last_mode = "dashscope"
            return [_normalize(vector) for vector in embeddings]
        except Exception as exc:
            return self._fallback(texts, str(exc))

    def _fallback(self, texts: list[str], reason: str) -> list[list[float]]:
        if not settings.embedding_fallback_to_hash:
            raise RuntimeError(reason)
        logger.warning("Falling back to hash embeddings: %s", reason)
        self.last_mode = "hash_fallback"
        return self.fallback.embed_documents(texts)


class HashEmbeddingFunction:
    """Compatibility wrapper for older Chroma calls."""

    def __init__(self, dimension: int | None = None):
        self.dimension = dimension

    def __call__(self, input: list[str]) -> list[list[float]]:  # noqa: A002 - Chroma expects this name.
        return HashEmbeddingProvider(self.dimension).embed_documents(input)


def _extract_dashscope_embeddings(response: Any, expected_count: int) -> list[list[float]]:
    output = getattr(response, "output", None)
    raw_embeddings = None
    if isinstance(output, dict):
        raw_embeddings = output.get("embeddings")
    elif output is not None:
        raw_embeddings = getattr(output, "embeddings", None)

    if not raw_embeddings:
        raise RuntimeError("DashScope embedding response did not contain embeddings")

    parsed: list[tuple[int, list[float]]] = []
    for index, item in enumerate(raw_embeddings):
        if isinstance(item, dict):
            embedding = item.get("embedding")
            text_index = int(item.get("text_index", index))
        else:
            embedding = getattr(item, "embedding", None)
            text_index = int(getattr(item, "text_index", index))
        if not embedding:
            raise RuntimeError("DashScope embedding item did not contain an embedding vector")
        parsed.append((text_index, [float(value) for value in embedding]))

    parsed.sort(key=lambda item: item[0])
    vectors = [embedding for _, embedding in parsed]
    if len(vectors) != expected_count:
        raise RuntimeError(f"DashScope returned {len(vectors)} embeddings, expected {expected_count}")
    return vectors


def _normalize(vector: list[float]) -> list[float]:
    norm = math.sqrt(sum(value * value for value in vector))
    if norm == 0:
        return vector
    return [value / norm for value in vector]


def get_embedding_provider() -> HashEmbeddingProvider | DashScopeEmbeddingProvider:
    provider = settings.embedding_provider.lower()
    if provider == "dashscope":
        return DashScopeEmbeddingProvider()
    if provider == "hash":
        return HashEmbeddingProvider()
    raise RuntimeError(f"Unsupported embedding provider: {settings.embedding_provider}")


class SupportVectorStore:
    def __init__(self, persist_dir: str | None = None):
        try:
            import chromadb
        except ImportError as exc:
            raise RuntimeError("chromadb is required for vector search") from exc

        self.persist_dir = Path(persist_dir or settings.chroma_dir)
        self.persist_dir.mkdir(parents=True, exist_ok=True)
        self.client = chromadb.PersistentClient(path=str(self.persist_dir))
        self.embedding_provider = get_embedding_provider()
        self.last_query_provider = settings.embedding_provider.lower()
        self.last_index_provider = settings.embedding_provider.lower()
        self.collection = self.client.get_or_create_collection(
            name=COLLECTION_NAME,
            metadata={
                "hnsw:space": "cosine",
                "embedding_provider": settings.embedding_provider,
                "embedding_model": settings.embedding_model,
                "embedding_dimension": settings.embedding_dimension,
            },
        )

    def reset_collection(self) -> None:
        try:
            self.client.delete_collection(name=COLLECTION_NAME)
        except Exception:
            pass
        self.collection = self.client.get_or_create_collection(
            name=COLLECTION_NAME,
            metadata={
                "hnsw:space": "cosine",
                "embedding_provider": settings.embedding_provider,
                "embedding_model": settings.embedding_model,
                "embedding_dimension": settings.embedding_dimension,
            },
        )

    def add_chunks(self, ids: list[str], documents: list[str], metadatas: list[dict[str, Any]]) -> None:
        if not ids:
            return
        embeddings = self.embedding_provider.embed_documents(documents)
        self.last_index_provider = self._provider_name()
        self.collection.add(ids=ids, documents=documents, metadatas=metadatas, embeddings=embeddings)

    def query(self, query_text: str, top_k: int = 3) -> list[dict[str, Any]]:
        if self.collection.count() == 0:
            return []

        query_embedding = self.embedding_provider.embed_query(query_text)
        self.last_query_provider = self._provider_name()
        result = self.collection.query(query_embeddings=[query_embedding], n_results=top_k)
        ids = result.get("ids", [[]])[0]
        documents = result.get("documents", [[]])[0]
        metadatas = result.get("metadatas", [[]])[0]
        distances = result.get("distances", [[]])[0]

        items: list[dict[str, Any]] = []
        for index, vector_id in enumerate(ids):
            distance = float(distances[index]) if index < len(distances) else 1.0
            score = round(max(0.0, 1.0 - max(distance, 0.0)), 4)
            items.append(
                {
                    "vector_id": vector_id,
                    "content": documents[index] if index < len(documents) else "",
                    "metadata": metadatas[index] if index < len(metadatas) else {},
                    "score": score,
                    "rank": index + 1,
                }
            )
        return items

    def _provider_name(self) -> str:
        return getattr(self.embedding_provider, "last_mode", settings.embedding_provider.lower())


def get_vector_store() -> SupportVectorStore:
    return SupportVectorStore()
