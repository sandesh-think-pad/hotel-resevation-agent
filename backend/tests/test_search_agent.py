from app.agents import search_agent
from app.agents.search_agent import SearchParams


def test_search_finds_matching_hotel(fake_router):
    fake_router(search_agent, SearchParams(city="Austin", guests=2, max_price=250))

    result = search_agent.run("find me a hotel in austin", "test-session-1")

    assert result["trace"] == [{"agent": "search_agent", "tool_calls": []}]
    assert "Grand Plaza Hotel" in result["reply"]
    assert len(result["results"]) == 1
    room_types = {r["room_type"] for r in result["results"][0]["rooms"]}
    assert room_types == {"Standard King"}  # Deluxe Suite ($289) is over budget


def test_search_no_matches_gives_friendly_message(fake_router):
    fake_router(search_agent, SearchParams(city="Nowhereville"))

    result = search_agent.run("find me a hotel in nowhereville", "test-session-2")

    assert result["results"] == []
    assert "couldn't find" in result["reply"].lower()


def test_search_filters_by_availability_window(fake_router):
    from datetime import date

    fake_router(
        search_agent,
        SearchParams(city="Denver", checkin=date(2026, 8, 1), checkout=date(2026, 8, 3)),
    )

    result = search_agent.run("hotel in denver aug 1-3", "test-session-3")

    assert len(result["results"]) == 1
    for room in result["results"][0]["rooms"]:
        assert room["available_count"] is not None
        assert room["available_count"] > 0
