from app.rag import query_engine


def test_query_uses_retrieved_context_and_fake_llm(fake_router):
    fake_router(query_engine, "Free cancellation up to 48 hours before check-in.")

    result = query_engine.query_hotel_policy("what is your cancellation policy?", session_id="test-rag-1")

    assert result["answer"] == "Free cancellation up to 48 hours before check-in."
    assert any("cancellation" in s["doc_id"] for s in result["sources"])


def test_hotel_scoping_excludes_other_hotel_faqs(fake_router):
    fake_router(query_engine, "answer")

    result = query_engine.query_hotel_policy("do you allow pets?", session_id="test-rag-2", hotel_id="seaside_inn")

    doc_ids = {s["doc_id"] for s in result["sources"]}
    assert "hotel_grand_plaza_faq.md" not in doc_ids


def test_policy_type_filter_narrows_sources(fake_router):
    fake_router(query_engine, "answer")

    result = query_engine.query_hotel_policy(
        "tell me about your policies", session_id="test-rag-3", policy_type="pets"
    )

    doc_ids = {s["doc_id"] for s in result["sources"]}
    assert doc_ids <= {"pet_policy.md"}


def test_hotel_named_in_query_is_found_without_explicit_hotel_id(fake_router):
    """Regression test: without an explicit hotel_id, the filter used to scope to
    global-only docs, silently excluding every hotel-specific FAQ — so asking about
    a hotel by name (with no hotel_id argument) never found that hotel's FAQ."""
    fake_router(query_engine, "answer")

    result = query_engine.query_hotel_policy("does seaside inn allow pets?", session_id="test-rag-4")

    doc_ids = {s["doc_id"] for s in result["sources"]}
    assert "hotel_seaside_inn_faq.md" in doc_ids
