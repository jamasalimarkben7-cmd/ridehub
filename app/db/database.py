"""
MongoDB Atlas Connection via Motor (async driver)
Collections: users, transports, bookings, reviews, drivers, transactions
"""
import motor.motor_asyncio
from app.core.config import settings

client: motor.motor_asyncio.AsyncIOMotorClient = None
db = None


async def connect_to_mongo():
    global client, db
    client = motor.motor_asyncio.AsyncIOMotorClient(settings.MONGODB_URL)
    db = client[settings.DATABASE_NAME]

    # Create indexes for performance
    await db.users.create_index("email", unique=True)
    await db.bookings.create_index("passenger_id")
    await db.bookings.create_index("provider_id")
    await db.bookings.create_index("status")
    await db.transports.create_index("provider_id")
    await db.reviews.create_index("booking_id", unique=True)

    print(f"✅ Connected to MongoDB Atlas — Database: {settings.DATABASE_NAME}")


async def close_mongo_connection():
    global client
    if client:
        client.close()
        print("🔌 MongoDB connection closed")


def get_database():
    return db
