from motor.motor_asyncio import AsyncIOMotorClient
from info import DATABASE_NAME, DATABASE_URI

if not DATABASE_URI:
    raise RuntimeError("Missing required environment variable: DATABASE_URI")

client = AsyncIOMotorClient(
    DATABASE_URI,
    serverSelectionTimeoutMS=10000,
)
db = client[DATABASE_NAME]

users = db["users"]
downloads = db["downloads"]


async def save_user(user):
    await users.update_one(
        {"_id": user.id},
        {"$set": {
            "first_name": user.first_name,
            "username": user.username,
        }},
        upsert=True,
    )


async def save_download(user_id, url, site, filename, status):
    await downloads.insert_one({
        "user_id": user_id,
        "url": url,
        "site": site,
        "filename": filename,
        "status": status,
    })
