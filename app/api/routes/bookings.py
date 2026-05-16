"""
Booking Routes: Create, Accept, Reject, Cancel, Complete bookings
Full booking lifecycle with status management
"""
from fastapi import APIRouter, HTTPException, Depends
from bson import ObjectId
from datetime import datetime, timezone

from app.db.database import get_database
from app.core.security import get_current_user
from app.schemas.schemas import BookingCreate, BookingStatusUpdate, BookingStatus

router = APIRouter()

VALID_TRANSITIONS = {
    BookingStatus.pending:     [BookingStatus.accepted, BookingStatus.rejected, BookingStatus.cancelled],
    BookingStatus.accepted:    [BookingStatus.in_progress, BookingStatus.cancelled],
    BookingStatus.in_progress: [BookingStatus.completed],
    BookingStatus.completed:   [],
    BookingStatus.cancelled:   [],
    BookingStatus.rejected:    [],
}


def serialize_booking(b: dict) -> dict:
    b["id"]           = str(b.pop("_id"))
    b["passenger_id"] = str(b["passenger_id"])
    b["provider_id"]  = str(b["provider_id"])
    b["transport_id"] = str(b["transport_id"])
    return b


@router.post("/", status_code=201)
async def create_booking(
    payload: BookingCreate,
    current_user: dict = Depends(get_current_user),
    db=Depends(get_database),
):
    """Passenger creates a new booking request."""
    # Validate transport exists and is available
    transport = await db.transports.find_one({"_id": ObjectId(payload.transport_id)})
    if not transport:
        raise HTTPException(status_code=404, detail="Transport not found")
    if not transport.get("is_available", False):
        raise HTTPException(status_code=400, detail="Transport is not available")

    doc = {
        "passenger_id":      ObjectId(current_user["user_id"]),
        "provider_id":       ObjectId(payload.provider_id),
        "transport_id":      ObjectId(payload.transport_id),
        "pickup_location":   payload.pickup_location,
        "dropoff_location":  payload.dropoff_location,
        "scheduled_time":    payload.scheduled_time,
        "notes":             payload.notes,
        "status":            BookingStatus.pending.value,
        "fare":              None,
        "created_at":        datetime.now(timezone.utc),
        "updated_at":        datetime.now(timezone.utc),
    }

    result = await db.bookings.insert_one(doc)
    # Mark transport as temporarily unavailable
    await db.transports.update_one(
        {"_id": ObjectId(payload.transport_id)},
        {"$set": {"is_available": False}}
    )
    return {"message": "Booking created", "booking_id": str(result.inserted_id), "status": "pending"}


@router.get("/my/passenger")
async def get_my_bookings_passenger(
    current_user: dict = Depends(get_current_user),
    db=Depends(get_database),
):
    """Passenger: view all their bookings."""
    cursor = db.bookings.find({"passenger_id": ObjectId(current_user["user_id"])}).sort("created_at", -1)
    bookings = []
    async for b in cursor:
        bookings.append(serialize_booking(b))
    return {"bookings": bookings}


@router.get("/my/provider")
async def get_my_bookings_provider(
    current_user: dict = Depends(get_current_user),
    db=Depends(get_database),
):
    """Provider: view all booking requests for their transports."""
    cursor = db.bookings.find({"provider_id": ObjectId(current_user["user_id"])}).sort("created_at", -1)
    bookings = []
    async for b in cursor:
        bookings.append(serialize_booking(b))
    return {"bookings": bookings}


@router.get("/{booking_id}")
async def get_booking(
    booking_id: str,
    current_user: dict = Depends(get_current_user),
    db=Depends(get_database),
):
    """Get a single booking detail."""
    booking = await db.bookings.find_one({"_id": ObjectId(booking_id)})
    if not booking:
        raise HTTPException(status_code=404, detail="Booking not found")

    uid = current_user["user_id"]
    if str(booking["passenger_id"]) != uid and str(booking["provider_id"]) != uid:
        raise HTTPException(status_code=403, detail="Access denied")

    return serialize_booking(booking)


@router.patch("/{booking_id}/status")
async def update_booking_status(
    booking_id: str,
    payload: BookingStatusUpdate,
    current_user: dict = Depends(get_current_user),
    db=Depends(get_database),
):
    """Update booking status with validation of allowed transitions."""
    booking = await db.bookings.find_one({"_id": ObjectId(booking_id)})
    if not booking:
        raise HTTPException(status_code=404, detail="Booking not found")

    current_status = BookingStatus(booking["status"])
    new_status     = payload.status

    # Validate transition
    if new_status not in VALID_TRANSITIONS.get(current_status, []):
        raise HTTPException(
            status_code=400,
            detail=f"Cannot transition from '{current_status.value}' to '{new_status.value}'"
        )

    uid = current_user["user_id"]
    is_provider  = str(booking["provider_id"])  == uid
    is_passenger = str(booking["passenger_id"]) == uid

    # Authorization per action
    provider_actions  = [BookingStatus.accepted, BookingStatus.rejected, BookingStatus.in_progress, BookingStatus.completed]
    passenger_actions = [BookingStatus.cancelled]

    if new_status in provider_actions and not is_provider:
        raise HTTPException(status_code=403, detail="Only provider can perform this action")
    if new_status in passenger_actions and not is_passenger:
        raise HTTPException(status_code=403, detail="Only passenger can cancel")

    updates = {
        "status":     new_status.value,
        "updated_at": datetime.now(timezone.utc),
    }
    if payload.fare is not None:
        updates["fare"] = payload.fare

    await db.bookings.update_one({"_id": ObjectId(booking_id)}, {"$set": updates})

    # If completed, update driver trip count and free the transport
    if new_status == BookingStatus.completed:
        await db.drivers.update_one(
            {"user_id": str(booking["provider_id"])},
            {"$inc": {"completed_trips": 1}}
        )
        await db.transports.update_one(
            {"_id": booking["transport_id"]},
            {"$set": {"is_available": True}}
        )
        # Save transaction record
        await db.transactions.insert_one({
            "booking_id":   ObjectId(booking_id),
            "passenger_id": booking["passenger_id"],
            "provider_id":  booking["provider_id"],
            "fare":         payload.fare or booking.get("fare", 0),
            "status":       "completed",
            "timestamp":    datetime.now(timezone.utc),
        })

    # If rejected/cancelled, free transport
    if new_status in [BookingStatus.rejected, BookingStatus.cancelled]:
        await db.transports.update_one(
            {"_id": booking["transport_id"]},
            {"$set": {"is_available": True}}
        )

    return {"message": f"Booking status updated to '{new_status.value}'"}
