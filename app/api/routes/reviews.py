"""
Reviews & Trust Score Routes
Passengers rate providers after completed trips.
Trust score is recalculated on each new review.
"""
from fastapi import APIRouter, HTTPException, Depends
from bson import ObjectId
from datetime import datetime, timezone

from app.db.database import get_database
from app.core.security import get_current_user
from app.schemas.schemas import ReviewCreate, BookingStatus

router = APIRouter()


async def recalculate_trust_score(provider_id: str, db) -> float:
    """
    Trust Score Formula:
      - Average rating contributes 60%
      - Completion rate contributes 40%
      - Score scaled to 0.0 – 5.0
    """
    # Get all reviews for this provider
    ratings = []
    async for r in db.reviews.find({"provider_id": provider_id}):
        ratings.append(r["rating"])

    avg_rating = sum(ratings) / len(ratings) if ratings else 0.0

    # Count completed vs total (excluding pending)
    total     = await db.bookings.count_documents({"provider_id": ObjectId(provider_id), "status": {"$ne": "pending"}})
    completed = await db.bookings.count_documents({"provider_id": ObjectId(provider_id), "status": "completed"})
    completion_rate = (completed / total) if total > 0 else 0.0

    trust_score = round((avg_rating * 0.6) + (completion_rate * 5 * 0.4), 2)
    return trust_score


@router.post("/", status_code=201)
async def create_review(
    payload: ReviewCreate,
    current_user: dict = Depends(get_current_user),
    db=Depends(get_database),
):
    """Passenger submits a review after a completed trip."""
    booking = await db.bookings.find_one({"_id": ObjectId(payload.booking_id)})
    if not booking:
        raise HTTPException(status_code=404, detail="Booking not found")

    if str(booking["passenger_id"]) != current_user["user_id"]:
        raise HTTPException(status_code=403, detail="You can only review your own bookings")

    if booking["status"] != BookingStatus.completed.value:
        raise HTTPException(status_code=400, detail="Can only review completed trips")

    existing = await db.reviews.find_one({"booking_id": ObjectId(payload.booking_id)})
    if existing:
        raise HTTPException(status_code=400, detail="You have already reviewed this trip")

    review_doc = {
        "booking_id":   ObjectId(payload.booking_id),
        "passenger_id": current_user["user_id"],
        "provider_id":  payload.provider_id,
        "rating":       payload.rating,
        "comment":      payload.comment,
        "created_at":   datetime.now(timezone.utc),
    }
    await db.reviews.insert_one(review_doc)

    # Recalculate and update trust score
    new_score = await recalculate_trust_score(payload.provider_id, db)
    await db.users.update_one(
        {"_id": ObjectId(payload.provider_id)},
        {"$set": {"trust_score": new_score, "updated_at": datetime.now(timezone.utc)}}
    )

    return {"message": "Review submitted", "new_trust_score": new_score}


@router.get("/provider/{provider_id}")
async def get_provider_reviews(provider_id: str, db=Depends(get_database)):
    """Get all reviews for a provider with average rating."""
    reviews = []
    async for r in db.reviews.find({"provider_id": provider_id}).sort("created_at", -1):
        r["id"]         = str(r.pop("_id"))
        r["booking_id"] = str(r["booking_id"])
        reviews.append(r)

    avg = sum(r["rating"] for r in reviews) / len(reviews) if reviews else 0.0
    return {
        "provider_id":    provider_id,
        "total_reviews":  len(reviews),
        "average_rating": round(avg, 2),
        "reviews":        reviews,
    }
