from app.db.session import SessionLocal
from app.models.models import KnowledgeChunk
from app.core.config import settings
from app.rag.vector_store import SupportVectorStore


BATCH_SIZE = 200


def main() -> None:
    db = SessionLocal()
    try:
        chunks = db.query(KnowledgeChunk).order_by(KnowledgeChunk.id.asc()).all()
        store = SupportVectorStore()
        store.reset_collection()

        for start in range(0, len(chunks), BATCH_SIZE):
            batch = chunks[start : start + BATCH_SIZE]
            store.add_chunks(
                ids=[chunk.vector_id for chunk in batch],
                documents=[chunk.content for chunk in batch],
                metadatas=[
                    {
                        "chunk_id": chunk.id,
                        "document_id": chunk.document_id,
                        "title": chunk.document.title if chunk.document else "",
                    }
                    for chunk in batch
                ],
            )

        print(
            "Reindexed "
            f"{len(chunks)} knowledge chunks into Chroma "
            f"with provider={settings.embedding_provider}, "
            f"model={settings.embedding_model}, "
            f"dimension={settings.embedding_dimension}."
        )
    finally:
        db.close()


if __name__ == "__main__":
    main()
