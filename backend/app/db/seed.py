"""Idempotent mock data seed. Run automatically at startup (see app/main.py)."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Hotel, Room

HOTELS = [
    {
        "slug": "grand_plaza",
        "name": "Grand Plaza Hotel",
        "city": "Austin",
        "country": "USA",
        "star_rating": 4.5,
        "amenities": ["pool", "gym", "spa", "free_wifi", "parking"],
        "description": "A upscale downtown hotel near the convention center.",
        "rooms": [
            {"room_type": "Standard King", "capacity": 2, "base_price_per_night": 179.0, "total_inventory": 12, "amenities": ["free_wifi", "tv"]},
            {"room_type": "Deluxe Suite", "capacity": 4, "base_price_per_night": 289.0, "total_inventory": 6, "amenities": ["free_wifi", "tv", "minibar", "balcony"]},
        ],
    },
    {
        "slug": "seaside_inn",
        "name": "Seaside Inn",
        "city": "San Diego",
        "country": "USA",
        "star_rating": 4.0,
        "amenities": ["beach_access", "free_wifi", "pet_friendly", "parking"],
        "description": "A relaxed boutique inn two blocks from the beach.",
        "rooms": [
            {"room_type": "Ocean View Double", "capacity": 2, "base_price_per_night": 219.0, "total_inventory": 8, "amenities": ["free_wifi", "ocean_view"]},
            {"room_type": "Family Suite", "capacity": 5, "base_price_per_night": 329.0, "total_inventory": 4, "amenities": ["free_wifi", "kitchenette", "ocean_view"]},
        ],
    },
    {
        "slug": "mountain_lodge",
        "name": "Mountain Lodge",
        "city": "Denver",
        "country": "USA",
        "star_rating": 3.5,
        "amenities": ["free_wifi", "parking", "fireplace"],
        "description": "A cozy lodge-style hotel with mountain views, budget-friendly rates.",
        "rooms": [
            {"room_type": "Standard Queen", "capacity": 2, "base_price_per_night": 129.0, "total_inventory": 15, "amenities": ["free_wifi"]},
            {"room_type": "Loft Suite", "capacity": 4, "base_price_per_night": 199.0, "total_inventory": 5, "amenities": ["free_wifi", "fireplace"]},
        ],
    },
]


def seed_if_empty(db: Session) -> None:
    existing = db.scalar(select(Hotel.id).limit(1))
    if existing is not None:
        return

    for hotel_data in HOTELS:
        fields = {k: v for k, v in hotel_data.items() if k != "rooms"}
        hotel = Hotel(**fields)
        hotel.rooms = [Room(**room_data) for room_data in hotel_data["rooms"]]
        db.add(hotel)
    db.commit()
