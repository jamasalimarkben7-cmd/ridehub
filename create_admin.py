import asyncio
import os
from datetime import datetime, timezone
from motor.motor_asyncio import AsyncIOMotorClient
from app.core.security import hash_password

# PASTE YOUR ACTUAL CONNECTION STRING HERE
# Example: "mongodb+srv://user:pass@cluster.mongodb.net/ridehub"
YOUR_ACTUAL_CONNECTION_STRING = "mongodb+srv://markcute:yQt2ZfyfQPy5JYvs@ridehub.7vkyb9z.mongodb.net/?appName=Ridehub" 

async def create_super_admin():
    # We use the string directly to avoid NameErrors
    client = AsyncIOMotorClient(YOUR_ACTUAL_CONNECTION_STRING)
    db = client.ridehub # Ensure 'ridehub' is your database name
    
    admin_email = "admin@ridehub.com"
    admin_password = "SecureAdminPassword123!" 
    
    try:
        # Test connection
        await client.admin.command('ping')
        print("📡 Connected to MongoDB Atlas...")

        existing = await db.users.find_one({"email": admin_email})
        if existing:
            print(f"⚠️ Notice: Admin {admin_email} already exists.")
            return

        admin_doc = {
            "full_name": "System Administrator",
            "email": admin_email,
            "password": hash_password(admin_password),
            "phone_number": "0000000000",
            "role": "admin",
            "trust_score": 10.0,
            "is_active": True,
            "is_verified": True,
            "created_at": datetime.now(timezone.utc),
            "updated_at": datetime.now(timezone.utc),
        }

        result = await db.users.insert_one(admin_doc)
        print(f"✅ Super Admin created successfully!")
        print(f"ID: {result.inserted_id}")
        
    except Exception as e:
        print(f"❌ Database error: {e}")
    finally:
        client.close()

if __name__ == "__main__":
    asyncio.run(create_super_admin())