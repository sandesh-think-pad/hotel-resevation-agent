"""Reservation Agent: a genuine tool-calling agent (LangChain 1.x `create_agent`,
LangGraph-backed under the hood) because booking is inherently multi-step and
conditional — check availability, maybe ask for missing info, hold, confirm,
modify, or cancel, with the LLM deciding which tool to call next based on
conversation state."""

from datetime import date, datetime

from langchain.agents import create_agent
from langchain_core.messages import BaseMessage, HumanMessage
from langchain_core.tools import tool

from app.db import crud
from app.db.base import SessionLocal
from app.llm.callbacks import MetricsCallbackHandler
from app.llm.router import get_router
from app.rag.query_engine import ask_policy_question

AGENT_NAME = "reservation_agent"

SYSTEM_PROMPT = (
    "You are the reservation specialist for a hotel booking assistant. "
    "Always call check_availability before hold_reservation if you don't already have "
    "a specific room_id from a prior tool result in this conversation. "
    "Confirm the key details (hotel, room, dates, guests, price) with the guest before "
    "calling hold_reservation, unless they've clearly already provided everything and asked "
    "you to proceed. A held reservation is not final — tell the guest it's held and ask them "
    "to confirm before calling confirm_reservation. Payment is stubbed for this demo: "
    "confirm_reservation always succeeds. If a policy question comes up mid-conversation "
    "(cancellation rules, pet policy, check-in times, etc.), call ask_policy_question instead "
    "of guessing — pass the hotel_id you're discussing if there is one. Be concise and friendly.\n"
    "CRITICAL: never tell the guest a reservation is confirmed, modified, or cancelled unless "
    "you actually called the corresponding tool (confirm_reservation / modify_reservation / "
    "cancel_reservation) in this turn and it returned success. If the guest says something like "
    "'yes' or 'please confirm' in reply to an offer to confirm, you must call confirm_reservation "
    "yourself before telling them it's done — do not assume a past turn already did it."
)


def _parse_date(value: str) -> date:
    return datetime.strptime(value, "%Y-%m-%d").date()


@tool
def check_availability(hotel_id: int, room_type: str, checkin: str, checkout: str, guests: int) -> str:
    """Check availability and price for a room type at a hotel over a date range.
    Dates must be in YYYY-MM-DD format. Returns the room_id to use for booking if available."""
    db = SessionLocal()
    try:
        hotel = crud.get_hotel(db, hotel_id)
        if hotel is None:
            return f"No hotel found with id {hotel_id}."
        room = next((r for r in hotel.rooms if r.room_type.lower() == room_type.lower()), None)
        if room is None:
            available_types = ", ".join(r.room_type for r in hotel.rooms)
            return f"'{room_type}' is not a room type at {hotel.name}. Available types: {available_types}."

        try:
            checkin_d, checkout_d = _parse_date(checkin), _parse_date(checkout)
        except ValueError:
            return "Dates must be in YYYY-MM-DD format."

        checkin_dt, checkout_dt = datetime.combine(checkin_d, datetime.min.time()), datetime.combine(checkout_d, datetime.min.time())
        available = crud.room_available_count(db, room.id, checkin_dt, checkout_dt)
        if available <= 0:
            return f"No {room_type} rooms available at {hotel.name} for {checkin} to {checkout}."
        nights = (checkout_d - checkin_d).days
        total = room.base_price_per_night * nights if nights > 0 else 0
        return (
            f"{room_type} at {hotel.name} (room_id={room.id}): {available} available, "
            f"${room.base_price_per_night:.0f}/night, {nights} nights = ${total:.0f} total. "
            f"Capacity {room.capacity} guests."
        )
    finally:
        db.close()


@tool
def hold_reservation(
    hotel_id: int,
    room_id: int,
    checkin: str,
    checkout: str,
    guests: int,
    guest_name: str,
    guest_email: str,
) -> str:
    """Place a 15-minute hold on a specific room_id (from check_availability) for a guest.
    Dates must be in YYYY-MM-DD format."""
    db = SessionLocal()
    try:
        checkin_d, checkout_d = _parse_date(checkin), _parse_date(checkout)
        reservation = crud.create_reservation(
            db,
            hotel_id=hotel_id,
            room_id=room_id,
            checkin=datetime.combine(checkin_d, datetime.min.time()),
            checkout=datetime.combine(checkout_d, datetime.min.time()),
            guests=guests,
            guest_name=guest_name,
            guest_email=guest_email,
        )
        return (
            f"Held reservation {reservation.id}: {checkin} to {checkout}, "
            f"total estimate ${reservation.total_price_estimate:.0f}. "
            f"Hold expires at {reservation.hold_expires_at.isoformat()}. Ask the guest to confirm."
        )
    except (crud.BookingError, ValueError) as e:
        return f"Could not hold reservation: {e}"
    finally:
        db.close()


@tool
def confirm_reservation(reservation_id: str) -> str:
    """Confirm a held reservation. Payment is stubbed for this demo and always succeeds."""
    db = SessionLocal()
    try:
        reservation = crud.confirm_reservation(db, reservation_id)
        return f"Reservation {reservation.id} is now CONFIRMED. Total: ${reservation.total_price_estimate:.0f}."
    except crud.BookingError as e:
        return f"Could not confirm reservation: {e}"
    finally:
        db.close()


@tool
def modify_reservation(
    reservation_id: str,
    new_checkin: str | None = None,
    new_checkout: str | None = None,
    new_room_id: int | None = None,
) -> str:
    """Modify the dates and/or room of an existing reservation. Dates in YYYY-MM-DD format."""
    db = SessionLocal()
    try:
        checkin_d = _parse_date(new_checkin) if new_checkin else None
        checkout_d = _parse_date(new_checkout) if new_checkout else None
        reservation = crud.modify_reservation(
            db,
            reservation_id,
            new_checkin=datetime.combine(checkin_d, datetime.min.time()) if checkin_d else None,
            new_checkout=datetime.combine(checkout_d, datetime.min.time()) if checkout_d else None,
            new_room_id=new_room_id,
        )
        return (
            f"Reservation {reservation.id} updated: {reservation.checkin_date.date()} to "
            f"{reservation.checkout_date.date()}, new total ${reservation.total_price_estimate:.0f}."
        )
    except (crud.BookingError, ValueError) as e:
        return f"Could not modify reservation: {e}"
    finally:
        db.close()


@tool
def cancel_reservation(reservation_id: str, reason: str | None = None) -> str:
    """Cancel an existing reservation."""
    db = SessionLocal()
    try:
        reservation = crud.cancel_reservation(db, reservation_id, reason=reason)
        return f"Reservation {reservation.id} is now CANCELLED."
    except crud.BookingError as e:
        return f"Could not cancel reservation: {e}"
    finally:
        db.close()


@tool
def get_reservation(reservation_id: str | None = None, guest_email: str | None = None) -> str:
    """Look up a reservation by id, or list all reservations for a guest's email."""
    db = SessionLocal()
    try:
        if reservation_id:
            reservation = crud.get_reservation(db, reservation_id)
            if reservation is None:
                return f"No reservation found with id {reservation_id}."
            return (
                f"Reservation {reservation.id}: status {reservation.status.value}, "
                f"{reservation.checkin_date.date()} to {reservation.checkout_date.date()}, "
                f"${reservation.total_price_estimate:.0f}."
            )
        if guest_email:
            reservations = crud.get_reservations_by_email(db, guest_email)
            if not reservations:
                return f"No reservations found for {guest_email}."
            return "; ".join(f"{r.id} ({r.status.value})" for r in reservations)
        return "Provide either a reservation_id or a guest_email to look up a reservation."
    finally:
        db.close()


RESERVATION_TOOLS = [
    check_availability,
    hold_reservation,
    confirm_reservation,
    modify_reservation,
    cancel_reservation,
    get_reservation,
    ask_policy_question,
]

_agent_graph = None

# Per-session thread of the *actual* agent messages (including tool calls/results),
# keyed by session_id. Reconstructing history from plain human-readable text would
# lose tool-call context and can make the model claim an action happened ("confirmed!")
# without actually calling the tool that turn — this keeps the real state faithful
# across turns within a session. In-memory only, same lifetime as orchestration/history.py.
_RESERVATION_THREADS: dict[str, list[BaseMessage]] = {}


def _get_agent_graph():
    global _agent_graph
    if _agent_graph is None:
        llm, _, _ = get_router().get("reservation")
        _agent_graph = create_agent(llm, RESERVATION_TOOLS, system_prompt=SYSTEM_PROMPT)
    return _agent_graph


def _extract_text(content) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "".join(block.get("text", "") for block in content if isinstance(block, dict) and block.get("type") == "text")
    return str(content)


def run(message: str, session_id: str) -> dict:
    graph = _get_agent_graph()
    _, provider, model_name = get_router().get("reservation")
    handler = MetricsCallbackHandler(session_id, AGENT_NAME, provider, model_name)

    thread = _RESERVATION_THREADS.setdefault(session_id, [])
    thread.append(HumanMessage(content=message))
    prior_len = len(thread)
    result = graph.invoke({"messages": thread}, config={"callbacks": [handler]})
    _RESERVATION_THREADS[session_id] = result["messages"]

    new_messages = result["messages"][prior_len:]
    tool_calls_used = [m.name for m in new_messages if type(m).__name__ == "ToolMessage"]
    reply = _extract_text(new_messages[-1].content) if new_messages else ""
    return {"reply": reply, "trace": [{"agent": AGENT_NAME, "tool_calls": tool_calls_used}]}
