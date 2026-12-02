"""Idempotently index already processed document versions after migration."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_engine
from app.document_processing import parse_document
from app.indexing import index_document_resilient
from app.models import DocumentVersion
from app.providers import embedding_provider
from app.storage import LocalStorage


def reindex_documents(db: Session, storage: LocalStorage, *, with_embeddings: bool = False) -> int:
    provider = embedding_provider() if with_embeddings else None
    count = 0
    for document in db.scalars(select(DocumentVersion).where(DocumentVersion.status == "completed")):
        pages = parse_document(storage.read(document.storage_key), "." + document.storage_key.rsplit(".", 1)[-1])
        index_document_resilient(db, document, pages, provider)
        count += 1
    db.commit()
    return count


if __name__ == "__main__":
    with Session(get_engine()) as session:
        count = reindex_documents(session, LocalStorage(), with_embeddings=True)
    print(f"Indexed {count} completed document versions")
