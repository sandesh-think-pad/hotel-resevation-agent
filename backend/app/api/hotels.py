from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.db import crud
from app.db.base import get_db
from app.schemas.hotel import HotelOut, RoomOut

router = APIRouter(prefix="/api/hotels", tags=["hotels"])


@router.get("", response_model=list[HotelOut])
def search_hotels(
    city: str | None = None,
    max_price: float | None = None,
    guests: int | None = None,
    checkin: datetime | None = None,
    checkout: datetime | None = None,
    db: Session = Depends(get_db),
) -> list[HotelOut]:
    hotels = crud.list_hotels(db, city=city, max_price=max_price, min_guests=guests)
    out = []
    for hotel in hotels:
        rooms_out = []
        for room in hotel.rooms:
            available_count = None
            if checkin and checkout:
                available_count = crud.room_available_count(db, room.id, checkin, checkout)
            rooms_out.append(RoomOut.model_validate(room).model_copy(update={"available_count": available_count}))
        out.append(HotelOut.model_validate(hotel).model_copy(update={"rooms": rooms_out}))
    return out


@router.get("/{hotel_id}", response_model=HotelOut)
def get_hotel(hotel_id: int, db: Session = Depends(get_db)) -> HotelOut:
    hotel = crud.get_hotel(db, hotel_id)
    if hotel is None:
        raise HTTPException(status_code=404, detail="Hotel not found")
    return HotelOut.model_validate(hotel)
