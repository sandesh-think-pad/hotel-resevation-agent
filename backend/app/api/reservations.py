from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.db import crud
from app.db.base import get_db
from app.schemas.reservation import (
    ReservationCancel,
    ReservationCreate,
    ReservationModify,
    ReservationOut,
)

router = APIRouter(prefix="/api/reservations", tags=["reservations"])


def _to_datetime(d) -> datetime:
    return datetime.combine(d, datetime.min.time())


@router.post("", response_model=ReservationOut)
def create_reservation(payload: ReservationCreate, db: Session = Depends(get_db)) -> ReservationOut:
    try:
        reservation = crud.create_reservation(
            db,
            hotel_id=payload.hotel_id,
            room_id=payload.room_id,
            checkin=_to_datetime(payload.checkin),
            checkout=_to_datetime(payload.checkout),
            guests=payload.guests,
            guest_name=payload.guest_name,
            guest_email=payload.guest_email,
        )
    except crud.BookingError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
    return ReservationOut.model_validate(reservation)


@router.get("", response_model=list[ReservationOut])
def list_reservations(guest_email: str = Query(...), db: Session = Depends(get_db)) -> list[ReservationOut]:
    reservations = crud.get_reservations_by_email(db, guest_email)
    return [ReservationOut.model_validate(r) for r in reservations]


@router.get("/{reservation_id}", response_model=ReservationOut)
def get_reservation(reservation_id: str, db: Session = Depends(get_db)) -> ReservationOut:
    reservation = crud.get_reservation(db, reservation_id)
    if reservation is None:
        raise HTTPException(status_code=404, detail="Reservation not found")
    return ReservationOut.model_validate(reservation)


@router.post("/{reservation_id}/confirm", response_model=ReservationOut)
def confirm_reservation(reservation_id: str, db: Session = Depends(get_db)) -> ReservationOut:
    try:
        reservation = crud.confirm_reservation(db, reservation_id)
    except crud.BookingError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
    return ReservationOut.model_validate(reservation)


@router.patch("/{reservation_id}", response_model=ReservationOut)
def modify_reservation(reservation_id: str, payload: ReservationModify, db: Session = Depends(get_db)) -> ReservationOut:
    try:
        reservation = crud.modify_reservation(
            db,
            reservation_id,
            new_checkin=_to_datetime(payload.checkin) if payload.checkin else None,
            new_checkout=_to_datetime(payload.checkout) if payload.checkout else None,
            new_room_id=payload.room_id,
        )
    except crud.BookingError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
    return ReservationOut.model_validate(reservation)


@router.post("/{reservation_id}/cancel", response_model=ReservationOut)
def cancel_reservation(reservation_id: str, payload: ReservationCancel, db: Session = Depends(get_db)) -> ReservationOut:
    try:
        reservation = crud.cancel_reservation(db, reservation_id, reason=payload.reason)
    except crud.BookingError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
    return ReservationOut.model_validate(reservation)
