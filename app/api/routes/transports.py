"""
Transport Routes: Register vehicles/boats, manage availability, search
"""
from fastapi import APIRouter, HTTPException, Depends, Query
from bson import ObjectId
from datetime import datetime, timezone
from typing import Optional

from app.db.database import get_database
from app.core.security import get_current_user
from app.schemas.schemas import (
    TransportCreate, TransportResponse, TransportUpdate,
    TransportType, VehicleCategory
)

router = APIRouter()


def serialize_transport(t: dict) -> dict:
    t["id"] = str(t.pop("_id"))
    t["provider_id"] = str(t["provider_id"])
    return t


@router.post("/", status_code=201)
async def register_transport(
    payload: TransportCreate,
    current_user: dict = Depends(get_current_user),
    db=Depends(get_database),
):
    """Provider registers a vehicle or boat. Driver eligibility is verified first."""
    provider_id = current_user["user_id"]

    # Check driver profile exists and is verified
    driver = await db.drivers.find_one({"user_id": provider_id})
    if not driver:
        raise HTTPException(
            status_code=400,
            detail="Driver profile required. Please complete eligibility registration first."
        )
    if not driver.get("is_verified", False):
        raise HTTPException(
            status_code=403,
            detail="Driver profile not yet verified by admin."
        )

    doc = {
        **payload.model_dump(),
        "provider_id":  ObjectId(provider_id),
        "is_available": True,
        "created_at":   datetime.now(timezone.utc),
        "updated_at":   datetime.now(timezone.utc),
    }
    result = await db.transports.insert_one(doc)
    return {"message": "Transport registered successfully", "transport_id": str(result.inserted_id)}


@router.get("/search")
async def search_transports(
    transport_type: Optional[str] = Query(None),
    category:       Optional[str] = Query(None),
    service_area:   Optional[str] = Query(None),
    max_fare:       Optional[float] = Query(None),
    db=Depends(get_database),
):
    """Search available transports by type, category, area, and fare."""
    query: dict = {"is_available": True}

    if transport_type:
        query["transport_type"] = transport_type
    if category:
        query["category"] = category
    if service_area:
        query["service_area"] = {"$regex": service_area, "$options": "i"}
    if max_fare is not None:
        query["base_fare"] = {"$lte": max_fare}

    cursor = db.transports.find(query).limit(50)
    transports = []
    async for t in cursor:
        t["id"] = str(t.pop("_id"))
        t["provider_id"] = str(t["provider_id"])

        # Attach provider info and trust score
        provider = await db.users.find_one({"_id": ObjectId(t["provider_id"])})
        if provider:
            t["provider_name"]  = provider.get("full_name", "")
            t["provider_trust"] = provider.get("trust_score", 0.0)

        transports.append(t)

    return {"results": transports, "count": len(transports)}


@router.get("/my")
async def get_my_transports(
    current_user: dict = Depends(get_current_user),
    db=Depends(get_database),
):
    """Provider: get all their registered transports."""
    cursor = db.transports.find({"provider_id": ObjectId(current_user["user_id"])})
    items = []
    async for t in cursor:
        t["id"] = str(t.pop("_id"))
        t["provider_id"] = str(t["provider_id"])
        items.append(t)
    return {"transports": items}


@router.patch("/{transport_id}")
async def update_transport(
    transport_id: str,
    payload: TransportUpdate,
    current_user: dict = Depends(get_current_user),
    db=Depends(get_database),
):
    """Provider: update transport availability or fare."""
    transport = await db.transports.find_one({"_id": ObjectId(transport_id)})
    if not transport:
        raise HTTPException(status_code=404, detail="Transport not found")
    if str(transport["provider_id"]) != current_user["user_id"]:
        raise HTTPException(status_code=403, detail="Not your transport")

    updates = {k: v for k, v in payload.model_dump().items() if v is not None}
    updates["updated_at"] = datetime.now(timezone.utc)

    await db.transports.update_one({"_id": ObjectId(transport_id)}, {"$set": updates})
    return {"message": "Transport updated"}


@router.post("/driver-profile", status_code=201)
async def submit_driver_profile(
    age: int,
    license_number: str,
    license_expiry: str,
    current_user: dict = Depends(get_current_user),
    db=Depends(get_database),
):
    """Submit driver eligibility profile. Must be 18+ with valid license."""
    if age < 18:
        raise HTTPException(status_code=400, detail="Driver must be at least 18 years old")

    existing = await db.drivers.find_one({"user_id": current_user["user_id"]})
    if existing:
        raise HTTPException(status_code=400, detail="Driver profile already submitted")

    doc = {
        "user_id":         current_user["user_id"],
        "age":             age,
        "license_number":  license_number,
        "license_expiry":  license_expiry,
        "is_verified":     False,  # Admin must verify
        "completed_trips": 0,
        "created_at":      datetime.now(timezone.utc),
    }
    result = await db.drivers.insert_one(doc)
    return {
        "message": "Driver profile submitted. Pending admin verification.",
        "profile_id": str(result.inserted_id),
    }
