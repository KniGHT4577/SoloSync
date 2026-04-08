import logging

from fastapi import HTTPException, status
from pymongo import ASCENDING, DESCENDING
from pymongo.errors import PyMongoError
from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase

from app.core.config import settings

logger = logging.getLogger(__name__)

client: AsyncIOMotorClient | None = None
database: AsyncIOMotorDatabase | None = None
indexes_initialized = False


async def connect_to_mongo() -> AsyncIOMotorDatabase:
    global client, database, indexes_initialized

    if database is not None:
        return database

    client = AsyncIOMotorClient(
        settings.MONGO_URI,
        serverSelectionTimeoutMS=5000,
    )
    database = client.get_default_database()
    try:
        await database.command("ping")
        if not indexes_initialized:
            await database["users"].create_index([("email", ASCENDING)], unique=True)
            await database["users"].create_index([("followers", ASCENDING)])
            await database["users"].create_index([("following", ASCENDING)])
            await database["users"].create_index([("createdAt", ASCENDING)])
            await database["posts"].create_index([("userId", ASCENDING)])
            await database["posts"].create_index([("userId", ASCENDING), ("createdAt", DESCENDING)])
            await database["posts"].create_index([("createdAt", DESCENDING)])
            await database["messages"].create_index([("senderId", ASCENDING)])
            await database["messages"].create_index([("receiverId", ASCENDING)])
            await database["messages"].create_index(
                [("senderId", ASCENDING), ("receiverId", ASCENDING), ("createdAt", ASCENDING)]
            )
            await database["notifications"].create_index([("userId", ASCENDING)])
            await database["notifications"].create_index([("userId", ASCENDING), ("createdAt", DESCENDING)])
            await database["trips"].create_index([("creatorId", ASCENDING)])
            await database["trips"].create_index([("location", ASCENDING)])
            await database["trips"].create_index([("createdAt", DESCENDING)])
            await database["trips"].create_index([("location", ASCENDING), ("createdAt", DESCENDING)])
            indexes_initialized = True
    except PyMongoError as exc:
        client.close()
        client = None
        database = None
        logger.warning("MongoDB connection failed: %s", exc)
        raise

    return database


async def close_mongo_connection() -> None:
    global client, database, indexes_initialized

    if client is not None:
        client.close()
    client = None
    database = None
    indexes_initialized = False


async def get_database() -> AsyncIOMotorDatabase:
    if database is not None:
        return database
    try:
        return await connect_to_mongo()
    except PyMongoError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database is unavailable. Please try again later.",
        ) from exc


async def get_db() -> AsyncIOMotorDatabase:
    return await get_database()
