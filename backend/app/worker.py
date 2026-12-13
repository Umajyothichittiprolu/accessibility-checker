"""Works through the waiting scans in the background, one at a time."""

import asyncio
import logging
from contextlib import suppress

from pymongo.asynchronous.database import AsyncDatabase
from pymongo.errors import PyMongoError

from app.config import Settings
from app.database import create_indexes
from app.report import build_report
from app.scanner import EmergencyStop, ScanFailed, ScannedPage, scan_page
from app.store import INTERRUPTED, ScanStore, now

log = logging.getLogger(__name__)

RETRY_SECONDS = 5


class ScanWorker:
    def __init__(self, database: AsyncDatabase, settings: Settings):
        self.database = database
        self.store = ScanStore(database)
        self.settings = settings
        self.started_at = now()
        self._new_scan = asyncio.Event()
        self._emergency_stop: EmergencyStop | None = None
        self._is_stopping = False
        self._task: asyncio.Task | None = None

    def start(self) -> None:
        self._task = asyncio.create_task(self._run())

    def wake_up(self) -> None:
        """Tell the worker that there is a new scan in the database."""
        self._new_scan.set()

    async def stop(self) -> None:
        """Stop soon, also in the middle of a scan."""
        self._is_stopping = True
        if self._emergency_stop:
            # The scan fails at once, and the task ends after it has saved that.
            self._emergency_stop.press()
        else:
            self._task.cancel()
        with suppress(asyncio.CancelledError):
            await self._task

    async def _run(self) -> None:
        while not self._is_stopping:
            try:
                await create_indexes(self.database)
                await self.store.fail_interrupted(self.started_at)
                await self._work()
            except PyMongoError as error:
                log.error("The worker cannot use MongoDB, trying again soon: %s", error)
                await asyncio.sleep(RETRY_SECONDS)

    async def _work(self) -> None:
        while not self._is_stopping:
            self._new_scan.clear()
            while not self._is_stopping and (scan := await self.store.take_next()):
                await self._handle(scan)
            if not self._is_stopping:
                await self._new_scan.wait()

    async def _handle(self, scan: dict) -> None:
        self._emergency_stop = EmergencyStop()
        try:
            # Scanning blocks, so it runs in a thread while the API keeps answering.
            page = await asyncio.to_thread(
                scan_page, scan["url"], self.settings, self._emergency_stop
            )
            await self._save(scan, page)
        except ScanFailed as failure:
            reason = INTERRUPTED if self._is_stopping else str(failure)
            await self.store.fail(scan["_id"], reason)
        except PyMongoError:
            raise
        except Exception:
            # Scanned pages can be very strange. One bad page must not stop the worker.
            log.exception("Unexpected problem while scanning")
            await self.store.fail(scan["_id"], "Something went wrong while checking this page.")
        finally:
            self._emergency_stop = None

    async def _save(self, scan: dict, page: ScannedPage) -> None:
        report = await asyncio.to_thread(build_report, page)
        await self.store.finish(scan["_id"], page, report)
