"""Hotel Search Agent: an LLM extracts structured search params from natural
language, then a deterministic SQLAlchemy query does the actual search — no
agent loop needed for a single deterministic action."""

from datetime import date, datetime, time

from langchain_core.prompts import ChatPromptTemplate
from pydantic import BaseModel

from app.db import crud
from app.db.base import SessionLocal
from app.llm.callbacks import MetricsCallbackHandler
from app.llm.router import get_router

AGENT_NAME = "search_agent"


class SearchParams(BaseModel):
    city: str | None = None
    checkin: date | None = None
    checkout: date | None = None
    guests: int | None = None
    max_price: float | None = None
    amenities: list[str] = []


SEARCH_PROMPT = ChatPromptTemplate.from_messages(
    [
        (
            "system",
            "Extract hotel search parameters as structured data from the user's message. "
            "Today's date is {today}. If the user says something relative like 'next weekend', "
            "resolve it to actual dates. Leave a field null if it isn't mentioned.",
        ),
        ("human", "{message}"),
    ]
)


def _extract_params(message: str, session_id: str) -> SearchParams:
    llm, provider, model_name = get_router().get("search")
    chain = SEARCH_PROMPT | llm.with_structured_output(SearchParams)
    handler = MetricsCallbackHandler(session_id, AGENT_NAME, provider, model_name)
    return chain.invoke(
        {"message": message, "today": date.today().isoformat()},
        config={"callbacks": [handler]},
    )


def _format_reply(results: list[dict], params: SearchParams) -> str:
    if not results:
        scope = f" in {params.city}" if params.city else ""
        return f"I couldn't find any hotels{scope} matching your criteria. Try widening the budget or dates."

    lines = ["Here's what I found:"]
    for entry in results:
        hotel = entry["hotel"]
        lines.append(f"\n**{hotel.name}** ({hotel.city}, {hotel.country}) — {hotel.star_rating}★")
        for room in entry["rooms"]:
            avail_note = f", {room['available_count']} left" if room["available_count"] is not None else ""
            lines.append(f"  - {room['room_type']}: ${room['base_price_per_night']:.0f}/night{avail_note} (room id {room['id']})")
    return "\n".join(lines)


def run(message: str, session_id: str) -> dict:
    params = _extract_params(message, session_id)
    db = SessionLocal()
    try:
        hotels = crud.list_hotels(
            db,
            city=params.city,
            max_price=params.max_price,
            min_guests=params.guests,
            amenities=params.amenities or None,
        )

        results = []
        for hotel in hotels:
            rooms_out = []
            for room in hotel.rooms:
                if params.max_price is not None and room.base_price_per_night > params.max_price:
                    continue
                if params.guests is not None and room.capacity < params.guests:
                    continue

                available_count = None
                if params.checkin and params.checkout:
                    checkin_dt = datetime.combine(params.checkin, time.min)
                    checkout_dt = datetime.combine(params.checkout, time.min)
                    available_count = crud.room_available_count(db, room.id, checkin_dt, checkout_dt)
                    if available_count <= 0:
                        continue

                rooms_out.append(
                    {
                        "id": room.id,
                        "room_type": room.room_type,
                        "capacity": room.capacity,
                        "base_price_per_night": room.base_price_per_night,
                        "available_count": available_count,
                    }
                )
            if rooms_out:
                results.append({"hotel": hotel, "rooms": rooms_out})

        reply = _format_reply(results, params)
        return {"reply": reply, "trace": [{"agent": AGENT_NAME, "tool_calls": []}], "results": results}
    finally:
        db.close()
