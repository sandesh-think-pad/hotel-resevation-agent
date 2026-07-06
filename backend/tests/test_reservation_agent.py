"""Tests the reservation tool functions directly (deterministic, no LLM call
needed) rather than mocking the full tool-calling agent loop — the agent loop
itself was verified live against Claude during development (see docs/architecture.md)."""

from app.agents.reservation_agent import (
    cancel_reservation,
    check_availability,
    confirm_reservation,
    get_reservation,
    hold_reservation,
    modify_reservation,
)


def test_check_availability_known_room():
    result = check_availability.invoke(
        {"hotel_id": 1, "room_type": "Standard King", "checkin": "2027-01-10", "checkout": "2027-01-12", "guests": 2}
    )
    assert "room_id=" in result
    assert "$179" in result


def test_check_availability_unknown_room_type():
    result = check_availability.invoke(
        {"hotel_id": 1, "room_type": "Presidential Suite", "checkin": "2027-01-10", "checkout": "2027-01-12", "guests": 2}
    )
    assert "not a room type" in result


def test_hold_then_confirm_then_cancel_flow():
    hold_result = hold_reservation.invoke(
        {
            "hotel_id": 1,
            "room_id": 1,
            "checkin": "2027-02-01",
            "checkout": "2027-02-03",
            "guests": 2,
            "guest_name": "Test Guest",
            "guest_email": "test-guest@example.com",
        }
    )
    assert "Held reservation" in hold_result
    reservation_id = hold_result.split("Held reservation ")[1].split(":")[0]

    lookup = get_reservation.invoke({"reservation_id": reservation_id})
    assert "HELD" in lookup

    confirm_result = confirm_reservation.invoke({"reservation_id": reservation_id})
    assert "CONFIRMED" in confirm_result

    modify_result = modify_reservation.invoke({"reservation_id": reservation_id, "new_checkin": "2027-02-02", "new_checkout": "2027-02-04"})
    assert "updated" in modify_result

    cancel_result = cancel_reservation.invoke({"reservation_id": reservation_id})
    assert "CANCELLED" in cancel_result

    final_lookup = get_reservation.invoke({"reservation_id": reservation_id})
    assert "CANCELLED" in final_lookup


def test_hold_reservation_over_capacity_fails():
    result = hold_reservation.invoke(
        {
            "hotel_id": 1,
            "room_id": 1,  # Standard King, capacity 2
            "checkin": "2027-03-01",
            "checkout": "2027-03-03",
            "guests": 5,
            "guest_name": "Too Many",
            "guest_email": "toomany@example.com",
        }
    )
    assert "Could not hold reservation" in result


def test_get_reservation_unknown_id():
    result = get_reservation.invoke({"reservation_id": "does-not-exist"})
    assert "No reservation found" in result
