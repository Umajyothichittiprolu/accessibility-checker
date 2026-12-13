"""The connection to MongoDB."""

from pymongo import ASCENDING, DESCENDING, AsyncMongoClient
from pymongo.asynchronous.database import AsyncDatabase

from app.config import Settings


def create_client(settings: Settings) -> AsyncMongoClient:
    # The client connects when it is first used. tz_aware makes dates come back as UTC dates.
    return AsyncMongoClient(settings.mongodb_url, serverSelectionTimeoutMS=3000, tz_aware=True)


async def create_indexes(database: AsyncDatabase) -> None:
    """Indexes keep these searches fast. Creating one that exists already does nothing."""
    scans = database["scans"]
    await scans.create_index([("createdAt", DESCENDING)])
    await scans.create_index([("finalUrl", ASCENDING), ("createdAt", DESCENDING)])
    await database["screenshots"].create_index("scanId", unique=True)
