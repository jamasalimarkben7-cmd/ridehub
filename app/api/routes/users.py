"""
User Profile Routes
"""
from fastapi import APIRouter, HTTPException, Depends
from bson import ObjectId
from datetime import datetime, timezone

from app.db.database import get_database
from app.core.security import get_current_user
from app.schemas.schemas import UpdateProfileRequest

router = APIRouter()


@router.get("/me")
async def get_my_profile(current_user: dict = Depends(get_current_user), db=Depends(get_database)):
    """Get authenticated user's profile."""
    user = await db.users.find_one({"_id": ObjectId(current_user["user_id"])}, {"password": 0})
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    user["id"] = str(user.pop("_id"))
    return user


@router.patch("/me")
async def update_my_profile(
    payload: UpdateProfileRequest,
    current_user: dict = Depends(get_current_user),
    db=Depends(get_database),
):
    """Update own profile information."""
    updates = {k: v for k, v in payload.model_dump().items() if v is not None}
    if not updates:
        raise HTTPException(status_code=400, detail="Nothing to update")
    updates["updated_at"] = datetime.now(timezone.utc)
    await db.users.update_one({"_id": ObjectId(current_user["user_id"])}, {"$set": updates})
    return {"message": "Profile updated"}


@router.get("/{user_id}/public")
async def get_public_profile(user_id: str, db=Depends(get_database)):
    """Get public profile of any user (for passengers viewing providers)."""
    user = await db.users.find_one(
        {"_id": ObjectId(user_id)},
        {"password": 0, "email": 0, "phone_number": 0}
    )
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    user["id"] = str(user.pop("_id"))

    # Attach driver info if provider
    driver = await db.drivers.find_one({"user_id": user_id}, {"license_number": 0})
    if driver:
        driver["id"] = str(driver.pop("_id"))
        user["driver_info"] = driver

    return user
