"""Knowledge Agent's retrieval engine: loads the persisted Chroma index once and
answers policy/FAQ questions with metadata-filtered RAG. Exposed as a single
LangChain @tool (ask_policy_question) so it's callable both directly by the
Supervisor (pure FAQ questions) and from inside the Reservation Agent's toolset
(mid-booking policy questions).

LlamaIndex is used for what it's best at here — chunking, embedding, and
metadata-filtered retrieval. Answer synthesis is a plain LangChain chain over
the retrieved context instead of LlamaIndex's LangChain LLM bridge: that bridge
(`llama-index-llms-langchain`) depends on legacy `langchain.callbacks`/
`langchain_classic` import paths that no longer exist in LangChain 1.x, so it's
broken with this project's pinned versions. Doing synthesis directly in
LangChain also keeps metrics-callback wiring consistent with every other agent.
"""

import chromadb
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.tools import tool
from llama_index.core import Settings, VectorStoreIndex
from llama_index.core.vector_stores import (
    FilterCondition,
    FilterOperator,
    MetadataFilter,
    MetadataFilters,
)
from llama_index.embeddings.huggingface import HuggingFaceEmbedding
from llama_index.vector_stores.chroma import ChromaVectorStore

from app.config import get_settings
from app.llm.callbacks import MetricsCallbackHandler
from app.llm.router import get_router
from app.rag.ingest import COLLECTION_NAME, EMBEDDING_MODEL_NAME, GLOBAL_HOTEL_ID

AGENT_NAME = "knowledge_agent"

RAG_SYNTHESIS_PROMPT = ChatPromptTemplate.from_messages(
    [
        (
            "system",
            "Answer the guest's question using ONLY the hotel policy context provided below. "
            "If a hotel-specific document directly answers the question, state that hotel's answer "
            "plainly instead of hedging with general/other-property caveats. "
            "If the context doesn't contain the answer, say you don't have that information and "
            "suggest they contact the hotel directly. Be concise and friendly.\n\nContext:\n{context}",
        ),
        ("human", "{question}"),
    ]
)

_index: VectorStoreIndex | None = None


def _get_index() -> VectorStoreIndex:
    global _index
    if _index is None:
        settings = get_settings()
        Settings.embed_model = HuggingFaceEmbedding(model_name=EMBEDDING_MODEL_NAME)
        client = chromadb.PersistentClient(path=settings.chroma_persist_dir)
        collection = client.get_or_create_collection(COLLECTION_NAME)
        vector_store = ChromaVectorStore(chroma_collection=collection)
        _index = VectorStoreIndex.from_vector_store(vector_store)
    return _index


def _build_filters(hotel_id: str | None, policy_type: str | None) -> MetadataFilters | None:
    # When hotel_id is unknown, don't restrict to global-only docs — search the
    # whole corpus (global + every hotel's FAQ) and let semantic similarity find
    # the right hotel-specific document (e.g. a question naming "Seaside Inn" by
    # name should still surface hotel_seaside_inn_faq.md even with no explicit
    # hotel_id argument). Only scope to a single hotel when hotel_id IS known
    # (e.g. from reservation context).
    top_level_filters = []
    if hotel_id:
        hotel_scope = MetadataFilters(
            filters=[
                MetadataFilter(key="hotel_id", value=v, operator=FilterOperator.EQ)
                for v in (GLOBAL_HOTEL_ID, hotel_id)
            ],
            condition=FilterCondition.OR,
        )
        top_level_filters.append(hotel_scope)
    if policy_type:
        top_level_filters.append(MetadataFilter(key="policy_type", value=policy_type, operator=FilterOperator.EQ))

    if not top_level_filters:
        return None

    return MetadataFilters(filters=top_level_filters, condition=FilterCondition.AND)


def query_hotel_policy(
    question: str,
    session_id: str = "rag",
    hotel_id: str | None = None,
    policy_type: str | None = None,
) -> dict:
    index = _get_index()
    filters = _build_filters(hotel_id, policy_type)
    retriever = index.as_retriever(similarity_top_k=3, filters=filters)
    nodes = retriever.retrieve(question)

    context = "\n\n".join(node.get_text() for node in nodes) or "No relevant policy information found."

    llm, provider, model_name = get_router().get("rag")
    handler = MetricsCallbackHandler(session_id, AGENT_NAME, provider, model_name)
    chain = RAG_SYNTHESIS_PROMPT | llm
    response = chain.invoke(
        {"context": context, "question": question},
        config={"callbacks": [handler]},
    )

    sources = [
        {"doc_id": node.metadata.get("source_file"), "snippet": node.get_text()[:200], "score": node.score}
        for node in nodes
    ]
    return {"answer": response.content, "sources": sources}


@tool
def ask_policy_question(question: str, hotel_id: str | None = None, policy_type: str | None = None) -> str:
    """Answer a hotel policy or FAQ question (cancellation, check-in/out times, pets,
    amenities, etc.) using the hotel knowledge base. Pass hotel_id (e.g. 'grand_plaza',
    'seaside_inn', 'mountain_lodge') to scope the answer to a specific hotel's FAQ in
    addition to general policies, and policy_type (e.g. 'cancellation', 'pets', 'checkin')
    to narrow further."""
    result = query_hotel_policy(question, hotel_id=hotel_id, policy_type=policy_type)
    return result["answer"]
