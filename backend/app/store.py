"""Reading and writing scans in MongoDB. Nothing else in the app knows how they are stored.

Field names in the database are the same as in the JSON of the API.
"""

import re
from datetime import UTC, datetime
from urllib.parse import urlsplit

from bson import ObjectId
from bson.errors import InvalidId
from pymongo import ASCENDING, DESCENDING, ReturnDocument
from pymongo.asynchronous.database import AsyncDatabase

from app.report import Report
from app.scanner import ScannedPage

INTERRUPTED = "The scan was interrupted because the service was restarted. Please try again."
MAX_TREND_POINTS = 20
# Lists show only the summary, so they leave out the large parts.
SUMMARY_FIELDS = {"issues": 0, "needsReview": 0, "passedRules": 0, "screenshot": 0}


def now() -> datetime:
    return datetime.now(UTC)


def to_object_id(text: str) -> ObjectId | None:
    try:
        return ObjectId(text)
    except InvalidId:
        return None


class ScanStore:
    def __init__(self, database: AsyncDatabase):
        self.scans = database["scans"]
        self.screenshots = database["screenshots"]

    async def add(self, url: str) -> dict:
        scan = {
            "url": url,
            "finalUrl": None,
            "pageTitle": None,
            "host": urlsplit(url).hostname,
            "status": "queued",
            "error": None,
            "createdAt": now(),
            "finishedAt": None,
            "score": None,
            "counts": {"critical": 0, "serious": 0, "moderate": 0},
            "issues": [],
            "needsReview": [],
            "passedRules": [],
            "screenshot": None,
        }
        await self.scans.insert_one(scan)  # this also adds the _id to the dictionary
        return scan

    async def count_waiting(self) -> int:
        return await self.scans.count_documents({"status": "queued"})

    async def find(self, scan_id: str) -> dict | None:
        object_id = to_object_id(scan_id)
        return await self.scans.find_one({"_id": object_id}) if object_id else None

    async def list(self, page: int, page_size: int, search: str) -> tuple[list[dict], int]:
        wanted = {}
        if text := search.replace("\0", "").strip():  # MongoDB cannot search for a null character
            # re.escape: people type plain text, so "." must not mean "any character".
            pattern = {"$regex": re.escape(text), "$options": "i"}
            wanted = {"$or": [{field: pattern} for field in ("url", "finalUrl", "pageTitle")]}
        cursor = (
            self.scans.find(wanted, SUMMARY_FIELDS)
            .sort([("createdAt", DESCENDING), ("_id", DESCENDING)])
            .skip((page - 1) * page_size)
            .limit(page_size)
        )
        return await cursor.to_list(), await self.scans.count_documents(wanted)

    async def delete(self, scan_id: ObjectId) -> bool:
        """Delete a scan with its screenshot, unless it is running."""
        result = await self.scans.delete_one({"_id": scan_id, "status": {"$ne": "running"}})
        if result.deleted_count == 0:
            return False
        await self.screenshots.delete_one({"scanId": scan_id})
        return True

    async def find_screenshot(self, scan_id: ObjectId) -> bytes | None:
        screenshot = await self.screenshots.find_one({"scanId": scan_id})
        return screenshot["data"] if screenshot else None

    async def find_previous(self, scan: dict) -> dict | None:
        """The last finished scan of the same page before this one."""
        if scan["status"] != "done":
            return None
        earlier = {
            "finalUrl": scan["finalUrl"],
            "status": "done",
            "createdAt": {"$lt": scan["createdAt"]},
        }
        return await self.scans.find_one(earlier, sort=[("createdAt", DESCENDING)])

    async def find_trend(self, scan: dict) -> list[dict]:
        """The newest finished scans of the same page, with the oldest first."""
        same_page = {"finalUrl": scan["finalUrl"], "status": "done"}
        cursor = (
            self.scans.find(same_page, {"createdAt": 1, "score": 1})
            .sort("createdAt", DESCENDING)
            .limit(MAX_TREND_POINTS)
        )
        newest_first = await cursor.to_list()
        return newest_first[::-1]

    # ---------- For the worker ----------

    async def take_next(self) -> dict | None:
        """Find the oldest waiting scan and mark it as running, in one step."""
        return await self.scans.find_one_and_update(
            {"status": "queued"},
            {"$set": {"status": "running"}},
            sort=[("createdAt", ASCENDING)],
            return_document=ReturnDocument.AFTER,
        )

    async def finish(self, scan_id: ObjectId, page: ScannedPage, report: Report) -> None:
        screenshot = None
        if page.screenshot:
            await self.screenshots.insert_one({"scanId": scan_id, "data": page.screenshot.data})
            screenshot = {"width": page.screenshot.width, "height": page.screenshot.height}
        result = {
            "status": "done",
            "finalUrl": page.final_url,
            "pageTitle": page.snapshot.title.strip()[:300] or None,
            "host": urlsplit(page.final_url).hostname,
            "finishedAt": now(),
            "score": report.score,
            "counts": report.counts.model_dump(),
            "issues": [issue.model_dump(by_alias=True) for issue in report.issues],
            "needsReview": [issue.model_dump(by_alias=True) for issue in report.needs_review],
            "passedRules": report.passed_rules,
            "screenshot": screenshot,
        }
        await self.scans.update_one({"_id": scan_id}, {"$set": result})

    async def fail(self, scan_id: ObjectId, reason: str) -> None:
        result = {"status": "failed", "error": reason, "finishedAt": now()}
        await self.scans.update_one({"_id": scan_id}, {"$set": result})

    async def fail_interrupted(self, started_at: datetime) -> None:
        """Nobody works on scans that an earlier run of the app left behind."""
        left_behind = {
            "$or": [{"status": "running"}, {"status": "queued", "createdAt": {"$lt": started_at}}]
        }
        result = {"status": "failed", "error": INTERRUPTED, "finishedAt": now()}
        await self.scans.update_many(left_behind, {"$set": result})
