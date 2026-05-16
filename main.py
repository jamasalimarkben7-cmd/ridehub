"""
RideHub - Multi-Modal Transport Booking System
FastAPI Backend Entry Point
"""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager

from app.db.database import connect_to_mongo, close_mongo_connection
from app.api.routes import auth, users, transports, bookings, reviews, admin


@asynccontextmanager
async def lifespan(app: FastAPI):
    await connect_to_mongo()
    yield
    await close_mongo_connection()


app = FastAPI(
    title="RideHub API",
    description="Multi-Modal Land and Water Transport Booking and Management System",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # In production, restrict to your Flutter app domain
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register Routers
app.include_router(auth.router,       prefix="/api/v1/auth",       tags=["Authentication"])
app.include_router(users.router,      prefix="/api/v1/users",      tags=["Users"])
app.include_router(transports.router, prefix="/api/v1/transports", tags=["Transports"])
app.include_router(bookings.router,   prefix="/api/v1/bookings",   tags=["Bookings"])
app.include_router(reviews.router,    prefix="/api/v1/reviews",    tags=["Reviews"])
app.include_router(admin.router,      prefix="/api/v1/admin",      tags=["Admin"])


@app.get("/", tags=["Health"])
async def root():
    return {"message": "RideHub API is running 🚀", "version": "1.0.0"}


@app.get("/health", tags=["Health"])
async def health_check():
    return {"status": "healthy"}
