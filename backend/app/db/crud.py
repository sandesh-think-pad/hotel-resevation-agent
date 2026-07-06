from datetime import datetime, timedelta, timezone

from sqlalchemy import and_, func, or_, select
from sqlalchemy.orm import Session

from app.db.models import Hotel, MetricsEvent, Reservation, ReservationStatus, Room, User

HOLD_DURATION_MINUTES = 15

ACTIVE_STATUSES = (ReservationStatus.HELD, ReservationStatus.CONFIRMED, ReservationStatus.MODIFIED)


class BookingError(ValueError):
    """Raised for user-facing booking problems (no availability, bad state, etc.)."""


def get_or_create_user(db: Session, email: str, full_name: str) -> User:
    user = db.scalar(select(User).where(User.email == email))
    if user:
        return user
    user = User(email=email, full_name=full_name)
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def list_hotels(
    db: Session,
    city: str | None = None,
    max_price: float | None = None,
    min_guests: int | None = None,
    amenities: list[str] | None = None,
) -> list[Hotel]:
    stmt = select(Hotel)
    if city:
        stmt = stmt.where(func.lower(Hotel.city) == city.lower())
    hotels = list(db.scalars(stmt))

    if max_price is None and min_guests is None and not amenities:
        return hotels

    filtered = []
    for hotel in hotels:
        rooms = hotel.rooms
        if max_price is not None:
            rooms = [r for r in rooms if r.base_price_per_night <= max_price]
        if min_guests is not None:
            rooms = [r for r in rooms if r.capacity >= min_guests]
        if amenities:
            wanted = {a.lower() for a in amenities}
            rooms = [r for r in rooms if wanted.issubset({a.lower() for a in r.amenities})]
        if rooms:
            filtered.append(hotel)
    return filtered


def get_hotel(db: Session, hotel_id: int) -> Hotel | None:
    return db.get(Hotel, hotel_id)


def get_room(db: Session, room_id: int) -> Room | None:
    return db.get(Room, room_id)


def room_available_count(db: Session, room_id: int, checkin: datetime, checkout: datetime) -> int:
    room = db.get(Room, room_id)
    if room is None:
        return 0
    overlapping = db.scalar(
        select(func.count(Reservation.id)).where(
            Reservation.room_id == room_id,
            Reservation.status.in_(ACTIVE_STATUSES),
            or_(
                and_(Reservation.checkin_date < checkout, Reservation.checkout_date > checkin),
            ),
        )
    )
    return room.total_inventory - (overlapping or 0)


def create_reservation(
    db: Session,
    hotel_id: int,
    room_id: int,
    checkin: datetime,
    checkout: datetime,
    guests: int,
    guest_name: str,
    guest_email: str,
) -> Reservation:
    room = get_room(db, room_id)
    if room is None or room.hotel_id != hotel_id:
        raise BookingError(f"Room {room_id} does not belong to hotel {hotel_id}")
    if checkout <= checkin:
        raise BookingError("checkout date must be after checkin date")
    if guests > room.capacity:
        raise BookingError(f"Room capacity is {room.capacity}, requested {guests} guests")

    available = room_available_count(db, room_id, checkin, checkout)
    if available <= 0:
        raise BookingError("No rooms of this type available for the requested dates")

    user = get_or_create_user(db, guest_email, guest_name)
    nights = (checkout - checkin).days
    reservation = Reservation(
        user_id=user.id,
        hotel_id=hotel_id,
        room_id=room_id,
        checkin_date=checkin,
        checkout_date=checkout,
        guests=guests,
        status=ReservationStatus.HELD,
        hold_expires_at=datetime.now(timezone.utc) + timedelta(minutes=HOLD_DURATION_MINUTES),
        total_price_estimate=room.base_price_per_night * nights,
    )
    db.add(reservation)
    db.commit()
    db.refresh(reservation)
    return reservation


def get_reservation(db: Session, reservation_id: str) -> Reservation | None:
    return db.get(Reservation, reservation_id)


def get_reservations_by_email(db: Session, guest_email: str) -> list[Reservation]:
    user = db.scalar(select(User).where(User.email == guest_email))
    if user is None:
        return []
    return list(db.scalars(select(Reservation).where(Reservation.user_id == user.id)))


def confirm_reservation(db: Session, reservation_id: str) -> Reservation:
    reservation = _require_reservation(db, reservation_id)
    if reservation.status not in (ReservationStatus.HELD, ReservationStatus.MODIFIED):
        raise BookingError(f"Cannot confirm a reservation in status {reservation.status}")
    reservation.status = ReservationStatus.CONFIRMED
    reservation.hold_expires_at = None
    db.commit()
    db.refresh(reservation)
    return reservation


def modify_reservation(
    db: Session,
    reservation_id: str,
    new_checkin: datetime | None = None,
    new_checkout: datetime | None = None,
    new_room_id: int | None = None,
) -> Reservation:
    reservation = _require_reservation(db, reservation_id)
    if reservation.status == ReservationStatus.CANCELLED:
        raise BookingError("Cannot modify a cancelled reservation")

    checkin = new_checkin or reservation.checkin_date
    checkout = new_checkout or reservation.checkout_date
    room_id = new_room_id or reservation.room_id
    if checkout <= checkin:
        raise BookingError("checkout date must be after checkin date")

    room = get_room(db, room_id)
    if room is None:
        raise BookingError(f"Room {room_id} not found")

    available = room_available_count(db, room_id, checkin, checkout)
    # the reservation's own current booking occupies one unit; exclude it from the count check
    if room_id == reservation.room_id:
        available += 1
    if available <= 0:
        raise BookingError("No availability for the requested change")

    nights = (checkout - checkin).days
    reservation.checkin_date = checkin
    reservation.checkout_date = checkout
    reservation.room_id = room_id
    reservation.total_price_estimate = room.base_price_per_night * nights
    reservation.status = ReservationStatus.MODIFIED
    db.commit()
    db.refresh(reservation)
    return reservation


def cancel_reservation(db: Session, reservation_id: str, reason: str | None = None) -> Reservation:
    reservation = _require_reservation(db, reservation_id)
    if reservation.status == ReservationStatus.CANCELLED:
        return reservation
    reservation.status = ReservationStatus.CANCELLED
    reservation.cancellation_reason = reason
    db.commit()
    db.refresh(reservation)
    return reservation


def _require_reservation(db: Session, reservation_id: str) -> Reservation:
    reservation = get_reservation(db, reservation_id)
    if reservation is None:
        raise BookingError(f"Reservation {reservation_id} not found")
    return reservation


def record_metrics_event(db: Session, **fields) -> MetricsEvent:
    event = MetricsEvent(**fields)
    db.add(event)
    db.commit()
    return event
