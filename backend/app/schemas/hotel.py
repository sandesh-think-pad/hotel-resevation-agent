from pydantic import BaseModel


class RoomOut(BaseModel):
    id: int
    room_type: str
    capacity: int
    base_price_per_night: float
    amenities: list[str]
    available_count: int | None = None

    model_config = {"from_attributes": True}


class HotelOut(BaseModel):
    id: int
    slug: str
    name: str
    city: str
    country: str
    star_rating: float
    amenities: list[str]
    description: str
    rooms: list[RoomOut] = []

    model_config = {"from_attributes": True}
