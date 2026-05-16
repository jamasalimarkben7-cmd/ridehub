"""
Admin Routes: User management, driver verification, system stats, disputes
"""
from fastapi import APIRouter, HTTPException, Depends
from bson import ObjectId
from datetime import datetime, timezone

from app.db.database import get_database
from app.core.security import require_admin
from app.schemas.schemas import AdminUserUpdate

router = APIRouter()


@router.get("/stats")
async def get_system_stats(admin=Depends(require_admin), db=Depends(get_database)):
    """System-wide statistics dashboard."""
    total_users      = await db.users.count_documents({})
    total_providers  = await db.users.count_documents({"role": {"$in": ["provider", "both"]}})
    total_bookings   = await db.bookings.count_documents({})
    completed_trips  = await db.bookings.count_documents({"status": "completed"})
    pending_bookings = await db.bookings.count_documents({"status": "pending"})
    total_transports = await db.transports.count_documents({})

    return {
        "total_users":      total_users,
        "total_providers":  total_providers,
        "total_bookings":   total_bookings,
        "completed_trips":  completed_trips,
        "pending_bookings": pending_bookings,
        "total_transports": total_transports,
    }


@router.get("/users")
async def list_all_users(admin=Depends(require_admin), db=Depends(get_database)):
    """List all registered users."""
    users = []
    async for u in db.users.find({}, {"password": 0}).sort("created_at", -1):
        u["id"] = str(u.pop("_id"))
        users.append(u)
    return {"users": users, "total": len(users)}


@router.patch("/users/{user_id}")
async def update_user_admin(
    user_id: str,
    payload: AdminUserUpdate,
    admin=Depends(require_admin),
    db=Depends(get_database),
):
    """Admin: suspend/activate user or change role."""
    updates = {k: v for k, v in payload.model_dump().items() if v is not None}
    if not updates:
        raise HTTPException(status_code=400, detail="No fields to update")

    updates["updated_at"] = datetime.now(timezone.utc)
    result = await db.users.update_one({"_id": ObjectId(user_id)}, {"$set": updates})
    if result.matched_count == 0:
        raise HTTPException(status_code=404, detail="User not found")
    return {"message": "User updated"}


@router.get("/drivers/pending")
async def get_pending_driver_verifications(admin=Depends(require_admin), db=Depends(get_database)):
    """Admin: list driver profiles pending verification."""
    drivers = []
    async for d in db.drivers.find({"is_verified": False}):
        d["id"] = str(d.pop("_id"))
        # Attach user info
        user = await db.users.find_one({"_id": ObjectId(d["user_id"])}, {"password": 0})
        if user:
            d["user_name"]  = user.get("full_name")
            d["user_email"] = user.get("email")
        drivers.append(d)
    return {"pending_drivers": drivers}


@router.patch("/drivers/{driver_id}/verify")
async def verify_driver(
    driver_id: str,
    approve: bool,
    admin=Depends(require_admin),
    db=Depends(get_database),
):
    """Admin: approve or reject a driver profile."""
    driver = await db.drivers.find_one({"_id": ObjectId(driver_id)})
    if not driver:
        raise HTTPException(status_code=404, detail="Driver profile not found")

    await db.drivers.update_one(
        {"_id": ObjectId(driver_id)},
        {"$set": {"is_verified": approve, "verified_at": datetime.now(timezone.utc)}}
    )

    # If approved, update user role to provider
    if approve:
        await db.users.update_one(
            {"_id": ObjectId(driver["user_id"])},
            {"$set": {"role": "provider"}}
        )

    return {"message": f"Driver {'approved' if approve else 'rejected'}"}


@router.get("/bookings")
async def list_all_bookings(admin=Depends(require_admin), db=Depends(get_database)):
    """Admin: monitor all bookings."""
    bookings = []
    async for b in db.bookings.find({}).sort("created_at", -1).limit(100):
        b["id"]           = str(b.pop("_id"))
        b["passenger_id"] = str(b["passenger_id"])
        b["provider_id"]  = str(b["provider_id"])
        b["transport_id"] = str(b["transport_id"])
        bookings.append(b)
    return {"bookings": bookings}
