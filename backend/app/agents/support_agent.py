from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from sqlalchemy.orm import Session

from app.llm.support_client import qwen_client
from app.models.models import KnowledgeChunk
from app.rag.vector_store import get_vector_store
from app.schemas.document import KnowledgeSource

try:
    from langchain_core.tools import StructuredTool
except ImportError:  # pragma: no cover - keeps local demo usable before dependencies are installed.
    StructuredTool = None


@dataclass(slots=True)
class RetrievedKnowledge:
    contexts: list[str] = field(default_factory=list)
    sources: list[KnowledgeSource] = field(default_factory=list)
    matched_chunks: list[tuple[KnowledgeChunk, float, int]] = field(default_factory=list)
    confidence: float = 0.0
    embedding_provider: str = "unknown"


@dataclass(slots=True)
class SupportAgentResult:
    answer: str
    contexts: list[str]
    sources: list[KnowledgeSource]
    matched_chunks: list[tuple[KnowledgeChunk, float, int]]
    confidence: float
    embedding_provider: str
    tool_trace: list[dict[str, Any]]


class SupportAgent:
    """LangChain-tool based support agent for evidence retrieval and answer drafting."""

    def __init__(self, db: Session):
        self.db = db

    def run(self, question: str, top_k: int) -> SupportAgentResult:
        retrieved, tool_trace = self._call_retrieval_tool(question, top_k)
        answer = qwen_client.generate_answer(question, retrieved.contexts)
        return SupportAgentResult(
            answer=answer,
            contexts=retrieved.contexts,
            sources=retrieved.sources,
            matched_chunks=retrieved.matched_chunks,
            confidence=retrieved.confidence,
            embedding_provider=retrieved.embedding_provider,
            tool_trace=tool_trace,
        )

    def _call_retrieval_tool(self, question: str, top_k: int) -> tuple[RetrievedKnowledge, list[dict[str, Any]]]:
        captured: dict[str, RetrievedKnowledge] = {}

        def retrieve_support_knowledge(question: str, top_k: int = 8) -> dict[str, Any]:
            retrieved = self._retrieve_support_knowledge(question, top_k)
            captured["retrieved"] = retrieved
            return {
                "confidence": retrieved.confidence,
                "embedding_provider": retrieved.embedding_provider,
                "sources": [
                    {
                        "chunk_id": source.chunk_id,
                        "document_id": source.document_id,
                        "document_title": source.document_title,
                        "score": source.score,
                        "rank": source.rank,
                        "preview": source.preview,
                    }
                    for source in retrieved.sources
                ],
            }

        if StructuredTool is None:
            tool_output = retrieve_support_knowledge(question, top_k)
            return captured["retrieved"], [{"tool": "retrieve_support_knowledge", "backend": "local", "output": tool_output}]

        tool = StructuredTool.from_function(
            func=retrieve_support_knowledge,
            name="retrieve_support_knowledge",
            description=(
                "Search the robot support knowledge base with semantic vector retrieval. "
                "Use this before drafting a support answer."
            ),
        )
        tool_output = tool.invoke({"question": question, "top_k": top_k})
        return captured["retrieved"], [{"tool": tool.name, "backend": "langchain", "output": tool_output}]

    def _retrieve_support_knowledge(self, question: str, top_k: int) -> RetrievedKnowledge:
        vector_store = get_vector_store()
        vector_results = vector_store.query(question, top_k=top_k)

        contexts: list[str] = []
        sources: list[KnowledgeSource] = []
        matched_chunks: list[tuple[KnowledgeChunk, float, int]] = []

        for item in vector_results:
            vector_id = item["vector_id"]
            chunk = self.db.query(KnowledgeChunk).filter(KnowledgeChunk.vector_id == vector_id).first()
            if not chunk:
                continue

            score = float(item["score"])
            rank = int(item["rank"])
            contexts.append(chunk.content)
            matched_chunks.append((chunk, score, rank))
            sources.append(
                KnowledgeSource(
                    chunk_id=chunk.id,
                    document_id=chunk.document_id,
                    document_title=chunk.document.title,
                    score=score,
                    rank=rank,
                    preview=chunk.content[:160],
                )
            )

        confidence = max((score for _, score, _ in matched_chunks), default=0.0)
        return RetrievedKnowledge(
            contexts=contexts,
            sources=sources,
            matched_chunks=matched_chunks,
            confidence=confidence,
            embedding_provider=vector_store.last_query_provider,
        )
