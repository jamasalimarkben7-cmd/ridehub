"""
RideHub Pydantic Schemas — ULTIMATE COMPLETE VERSION
Fixed: EmailStr removed, Missing Admin & Update models added.
"""
from pydantic import BaseModel, Field, field_validator, ConfigDict
from typing import Optional, List, Any
from enum import Enum
from datetime import datetime

# ─────────────────────────────────────────
# ENUMS
# ─────────────────────────────────────────
class UserRole(str, Enum):
    passenger = "passenger"
    provider  = "provider"
    admin     = "admin"

class TransportType(str, Enum):
    land  = "land"
    water = "water"

class VehicleCategory(str, Enum):
    motorcycle    = "motorcycle"
    jeepney       = "jeepney"
    tricycle      = "tricycle"
    private_car   = "private_car"
    van           = "van"
    multicab      = "multicab"
    boat          = "boat"
    ferry         = "ferry"

class BookingStatus(str, Enum):
    pending      = "pending"
    accepted     = "accepted"
    arrived      = "arrived"
    in_progress  = "in_progress"
    completed    = "completed"
    cancelled    = "cancelled"
    rejected     = "rejected"

# ─────────────────────────────────────────
# BASE CONFIG
# ─────────────────────────────────────────
class BaseSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True, populate_by_name=True)

# ─────────────────────────────────────────
# AUTH SCHEMAS
# ─────────────────────────────────────────
class RegisterRequest(BaseModel):
    full_name:    str      = Field(..., min_length=2, max_length=100)
    email:        str      
    password:     str      = Field(..., min_length=8)
    phone_number: str      = Field(..., pattern=r'^\+?1?\d{9,15}$') 
    role:         UserRole = UserRole.passenger

    @field_validator("password")
    @classmethod
    def password_strength(cls, v):
        if not any(c.isdigit() for c in v):
            raise ValueError("Password must contain at least one digit")
        if not any(c.isupper() for c in v):
            raise ValueError("Password must contain at least one uppercase letter")
        return v

class LoginRequest(BaseModel):
    email:    str
    password: str

class TokenResponse(BaseSchema):
    access_token: str
    token_type:   str = "bearer"
    user_id:      str
    role:         str
    full_name:    str

# ─────────────────────────────────────────
# USER & DRIVER SCHEMAS
# ─────────────────────────────────────────
class UserResponse(BaseSchema):
    id:           str = Field(..., alias="_id")
    full_name:    str
    email:        str
    phone_number: str
    role:         UserRole
    trust_score:  float = 5.0
    is_active:    bool  = True
    created_at:   datetime

class UpdateProfileRequest(BaseModel):
    full_name:    Optional[str] = None
    phone_number: Optional[str] = None

class DriverProfileCreate(BaseModel):
    age:            int    = Field(..., ge=18, le=80)
    license_number: str    = Field(..., min_length=5)
    license_expiry: str    
    vehicle_id:     Optional[str] = None

class DriverProfileResponse(BaseSchema):
    id:              str = Field(..., alias="_id")
    user_id:         str
    is_verified:     bool = False
    completed_trips: int = 0
    rating_average:  float = 0.0

# ─────────────────────────────────────────
# TRANSPORT SCHEMAS
# ─────────────────────────────────────────
class TransportCreate(BaseModel):
    vehicle_name:    str = Field(..., example="Suzuki Carry")
    brand_model:     str = Field(..., example="Toyota Vios 2022")
    category:        VehicleCategory
    transport_type:  TransportType
    plate_number:    str = Field(..., min_length=3)
    capacity:        int = Field(..., ge=1, le=60)
    base_fare:       float = Field(..., gt=0)
    service_area:    str

class TransportUpdate(BaseModel):
    is_available: Optional[bool]  = None
    base_fare:    Optional[float] = None
    description:  Optional[str]  = None

class TransportResponse(BaseSchema):
    id:             str = Field(..., alias="_id")
    provider_id:    str
    vehicle_name:   str
    brand_model:    str
    category:       VehicleCategory
    transport_type: TransportType
    plate_number:   str
    capacity:       int
    base_fare:      float
    service_area:   str
    is_available:   bool
    rating_avg:     float = 0.0

# ─────────────────────────────────────────
# BOOKING SCHEMAS
# ─────────────────────────────────────────
class BookingCreate(BaseModel):
    transport_id:     str
    provider_id:      str
    pickup_location:  str = Field(..., min_length=2)
    dropoff_location: str = Field(..., min_length=2)
    scheduled_time:   Optional[datetime] = Field(default_factory=datetime.now)
    passenger_count:  int = Field(1, ge=1)
    notes:            Optional[str] = None

class BookingStatusUpdate(BaseModel):
    status: BookingStatus
    fare:   Optional[float] = None

class BookingResponse(BaseSchema):
    id:               str = Field(..., alias="_id")
    passenger_id:     str
    passenger_name:   Optional[str] = None
    provider_id:      str
    transport_id:     str
    vehicle_details:  Optional[str] = None
    pickup_location:  str
    dropoff_location: str
    status:           BookingStatus
    fare:             float
    scheduled_time:   datetime
    created_at:       datetime

# ─────────────────────────────────────────
# REVIEW SCHEMAS
# ─────────────────────────────────────────
class ReviewCreate(BaseModel):
    booking_id:  str
    provider_id: str
    rating:      int     = Field(..., ge=1, le=5)
    comment:     Optional[str] = None

class ReviewResponse(BaseSchema):
    id:          str = Field(..., alias="_id")
    booking_id:  str
    passenger_id: str
    provider_id: str
    rating:      int
    comment:     Optional[str]
    created_at:  datetime

# ─────────────────────────────────────────
# ADMIN SCHEMAS
# ─────────────────────────────────────────
class AdminUserUpdate(BaseModel):
    full_name:    Optional[str] = None
    role:         Optional[UserRole] = None
    is_active:    Optional[bool] = None
    trust_score:  Optional[float] = None

class AdminTransportUpdate(BaseModel):
    is_verified:  Optional[bool] = None
    is_available: Optional[bool] = None

# ─────────────────────────────────────────
# SYSTEM & SEARCH
# ─────────────────────────────────────────
class TransportSearchParams(BaseModel):
    transport_type: Optional[TransportType]    = None
    category:       Optional[VehicleCategory]  = None
    service_area:   Optional[str]              = None
    min_capacity:   Optional[int]              = None
    max_fare:       Optional[float]            = None

class SystemStats(BaseSchema):
    total_users:      int
    active_providers: int
    ongoing_rides:    int
    today_revenue:    float = 0.0