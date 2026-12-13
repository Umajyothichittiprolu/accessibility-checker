"""Everything about scans: start, list, read, delete."""

import asyncio
from typing import Annotated
from urllib.parse import urlsplit

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response

from app.addresses import PRIVATE_ADDRESS, AddressError, clean_address, is_private_name
from app.report import compare
from app.rules import RULES_BY_ID
from app.schemas import (
    Issue,
    NewScan,
    PassedRule,
    PreviousScan,
    RuleInfo,
    RuleResult,
    Scan,
    ScanPage,
    ScanSummary,
    ScreenshotInfo,
    TrendPoint,
)
from app.store import ScanStore

router = APIRouter(prefix="/scans", tags=["scans"])


def get_store(request: Request) -> ScanStore:
    return ScanStore(request.app.state.database)


Store = Annotated[ScanStore, Depends(get_store)]


async def get_scan_document(scan_id: str, store: Store) -> dict:
    scan = await store.find(scan_id)
    if scan is None:
        raise HTTPException(404, "This scan does not exist. It may have been deleted.")
    return scan


ScanDocument = Annotated[dict, Depends(get_scan_document)]


def to_summary(scan: dict) -> ScanSummary:
    return ScanSummary(id=str(scan["_id"]), **scan)


def to_issue(result: dict) -> Issue:
    info = RuleInfo.from_rule(RULES_BY_ID[result["ruleId"]])
    return Issue(**info.model_dump(), total=result["total"], elements=result["elements"])


def to_previous(scan: dict, earlier: dict) -> PreviousScan:
    now = [RuleResult(**result) for result in scan["issues"]]
    before = [RuleResult(**result) for result in earlier["issues"]]
    new_count, fixed_count = compare(now, before)
    return PreviousScan(
        id=str(earlier["_id"]),
        score=earlier["score"],
        created_at=earlier["createdAt"],
        new_count=new_count,
        fixed_count=fixed_count,
    )


def to_scan(scan: dict, earlier: dict | None) -> Scan:
    scan_id = str(scan["_id"])
    screenshot = scan["screenshot"]
    return Scan(
        **to_summary(scan).model_dump(),
        issues=[to_issue(result) for result in scan["issues"]],
        needs_review=[to_issue(result) for result in scan["needsReview"]],
        passed_rules=[
            PassedRule(rule_id=rule_id, title=RULES_BY_ID[rule_id].title)
            for rule_id in scan["passedRules"]
        ],
        screenshot=ScreenshotInfo(url=f"/api/scans/{scan_id}/screenshot", **screenshot)
        if screenshot
        else None,
        previous=to_previous(scan, earlier) if earlier else None,
    )


@router.post("", status_code=202, summary="Start a scan")
async def start_scan(new_scan: NewScan, request: Request, store: Store) -> ScanSummary:
    state = request.app.state
    if not state.throttle.allows(request.client.host):
        raise HTTPException(
            429, "You started many scans in a short time. Please wait a minute and try again."
        )
    allow_local = state.settings.allow_local_sites
    try:
        url = clean_address(new_scan.url, allow_local)
    except AddressError as error:
        raise HTTPException(422, str(error)) from None
    # This gives a quick answer. The real protection is the proxy, which checks every connection.
    if not allow_local and await asyncio.to_thread(is_private_name, urlsplit(url).hostname):
        raise HTTPException(422, PRIVATE_ADDRESS)

    # The lock makes sure that two requests do not take the last free place together.
    async with state.queue_lock:
        if await store.count_waiting() >= state.settings.max_waiting_scans:
            raise HTTPException(429, "Many scans are waiting already. Please try again soon.")
        scan = await store.add(url)
    state.worker.wake_up()
    return to_summary(scan)


@router.get("", summary="List scans, newest first")
async def list_scans(
    store: Store,
    page: Annotated[int, Query(ge=1, le=1_000_000)] = 1,
    page_size: Annotated[int, Query(alias="pageSize", ge=1, le=100)] = 10,
    search: Annotated[str, Query(max_length=200)] = "",
) -> ScanPage:
    scans, total = await store.list(page, page_size, search)
    items = [to_summary(scan) for scan in scans]
    return ScanPage(items=items, total=total, page=page, page_size=page_size)


@router.get("/{scan_id}", summary="Read one scan with its issues")
async def get_scan(scan: ScanDocument, store: Store) -> Scan:
    return to_scan(scan, await store.find_previous(scan))


@router.delete("/{scan_id}", status_code=204, summary="Delete a scan")
async def delete_scan(scan: ScanDocument, store: Store) -> None:
    if not await store.delete(scan["_id"]):
        raise HTTPException(409, "This scan is still running. Please wait until it is finished.")


@router.get("/{scan_id}/trend", summary="The scores of this page over time")
async def get_trend(scan: ScanDocument, store: Store) -> list[TrendPoint]:
    return [TrendPoint(id=str(point["_id"]), **point) for point in await store.find_trend(scan)]


@router.get("/{scan_id}/screenshot", summary="The picture of the page", response_class=Response)
async def get_screenshot(scan: ScanDocument, store: Store) -> Response:
    data = await store.find_screenshot(scan["_id"])
    if data is None:
        raise HTTPException(404, "There is no screenshot of this scan.")
    headers = {"X-Content-Type-Options": "nosniff", "Cache-Control": "private, max-age=3600"}
    return Response(data, media_type="image/jpeg", headers=headers)
