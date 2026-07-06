"""Ingests the markdown policy/FAQ documents into a persisted Chroma collection.

Idempotent: running it again is a no-op unless the collection is empty or
--rebuild is passed. Run via `python -m app.rag.ingest [--rebuild]`.
"""

import argparse
import re
from pathlib import Path

import chromadb
import yaml
from llama_index.core import Settings, StorageContext, VectorStoreIndex
from llama_index.core.node_parser import SentenceSplitter
from llama_index.core.schema import Document
from llama_index.embeddings.huggingface import HuggingFaceEmbedding
from llama_index.vector_stores.chroma import ChromaVectorStore

from app.config import get_settings

DOCUMENTS_DIR = Path(__file__).parent / "documents"
COLLECTION_NAME = "hotel_policies"
EMBEDDING_MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"

# Chroma metadata values can't be None, so global (non-hotel-specific) documents
# use this sentinel instead of a null hotel_id.
GLOBAL_HOTEL_ID = "global"

_FRONT_MATTER_RE = re.compile(r"^---\n(.*?)\n---\n(.*)$", re.DOTALL)


def _load_documents() -> list[Document]:
    documents = []
    for path in sorted(DOCUMENTS_DIR.glob("*.md")):
        text = path.read_text()
        match = _FRONT_MATTER_RE.match(text)
        if match:
            front_matter_text, body = match.groups()
            metadata = yaml.safe_load(front_matter_text) or {}
        else:
            metadata, body = {}, text

        metadata["hotel_id"] = metadata.get("hotel_id") or GLOBAL_HOTEL_ID
        metadata["policy_type"] = metadata.get("policy_type") or "general"
        metadata["source_file"] = path.name
        documents.append(Document(text=body.strip(), metadata=metadata))
    return documents


def _get_chroma_collection(persist_dir: str, rebuild: bool):
    client = chromadb.PersistentClient(path=persist_dir)
    if rebuild:
        try:
            client.delete_collection(COLLECTION_NAME)
        except Exception:
            pass
    return client.get_or_create_collection(COLLECTION_NAME)


def ingest(rebuild: bool = False) -> None:
    settings = get_settings()
    Settings.embed_model = HuggingFaceEmbedding(model_name=EMBEDDING_MODEL_NAME)

    collection = _get_chroma_collection(settings.chroma_persist_dir, rebuild)
    if not rebuild and collection.count() > 0:
        print(
            f"Chroma collection '{COLLECTION_NAME}' already has {collection.count()} "
            "chunks; skipping (pass --rebuild to force)."
        )
        return

    documents = _load_documents()
    vector_store = ChromaVectorStore(chroma_collection=collection)
    storage_context = StorageContext.from_defaults(vector_store=vector_store)
    splitter = SentenceSplitter(chunk_size=512, chunk_overlap=50)

    VectorStoreIndex.from_documents(
        documents,
        storage_context=storage_context,
        transformations=[splitter],
    )
    print(
        f"Ingested {len(documents)} documents into Chroma collection "
        f"'{COLLECTION_NAME}' at {settings.chroma_persist_dir}."
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--rebuild", action="store_true")
    args = parser.parse_args()
    ingest(rebuild=args.rebuild)
