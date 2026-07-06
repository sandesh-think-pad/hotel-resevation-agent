from datetime import date, datetime

from pydantic import BaseModel, EmailStr, field_validator

from app.db.models import ReservationStatus


class ReservationCreate(BaseModel):
    hotel_id: int
    room_id: int
    checkin: date
    checkout: date
    guests: int
    guest_name: str
    guest_email: EmailStr

    @field_validator("checkout")
    @classmethod
    def checkout_after_checkin(cls, v: date, info):
        checkin = info.data.get("checkin")
        if checkin and v <= checkin:
            raise ValueError("checkout must be after checkin")
        return v

    @field_validator("guests")
    @classmethod
    def guests_positive(cls, v: int):
        if v < 1:
            raise ValueError("guests must be at least 1")
        return v


class ReservationModify(BaseModel):
    checkin: date | None = None
    checkout: date | None = None
    room_id: int | None = None


class ReservationCancel(BaseModel):
    reason: str | None = None


class ReservationOut(BaseModel):
    id: str
    hotel_id: int
    room_id: int
    checkin_date: datetime
    checkout_date: datetime
    guests: int
    status: ReservationStatus
    hold_expires_at: datetime | None
    total_price_estimate: float
    cancellation_reason: str | None

    model_config = {"from_attributes": True}
