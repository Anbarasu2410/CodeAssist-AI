from motor.motor_asyncio import AsyncIOMotorClient
from app.config import settings

client: AsyncIOMotorClient = None
db = None


async def connect_mongo():
    global client, db
    client = AsyncIOMotorClient(
        settings.mongodb_url,
        serverSelectionTimeoutMS=5000,
        connectTimeoutMS=5000,
        socketTimeoutMS=10000,
    )
    db = client[settings.mongodb_db]
    # Create indexes
    await db.repositories.create_index("repo_id", unique=True)
    await db.chunks.create_index("repo_id")
    await db.chunks.create_index("chunk_id", unique=True)
    await db.conversations.create_index("session_id")
    print("MongoDB connected")


async def disconnect_mongo():
    if client:
        client.close()


def get_db():
    return db
