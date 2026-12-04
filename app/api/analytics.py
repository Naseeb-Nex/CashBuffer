from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query

from app.api.auth import get_current_user
from app.infrastructure.persistence.deps import get_repository
from app.infrastructure.persistence.native_repository import NativeRepository
from app.services import analytics as svc
from app.services import merchants as merchants_svc

router = APIRouter(prefix="/analytics", tags=["Analytics"])


def _range(from_: date | None, to: date | None, max_days: int) -> tuple[date, date]:
    now = svc.today()
    d1, d2 = from_ or now.replace(day=1), to or now
    if d1 > d2:
        raise HTTPException(422, "'from' must not be after 'to'")
    if (d2 - d1).days + 1 > max_days:
        raise HTTPException(422, f"range too long (max {max_days} days)")
    return d1, d2


@router.get("/overview", summary="KPI totals, previous-period delta, projection")
async def get_overview(
    from_: date | None = Query(None, alias="from"),
    to: date | None = None,
    currency: str | None = Query(None, min_length=3, max_length=3),
    compare: str | None = Query(None, pattern="^prev$"),
    repo: NativeRepository = Depends(get_repository),
    user: str = Depends(get_current_user),
):
    d1, d2 = _range(from_, to, 1830)
    return await svc.overview(repo, user, d1, d2, currency, compare == "prev")


@router.get("/timeseries", summary="Zero-filled inflow/outflow per day, week or month")
async def get_timeseries(
    from_: date | None = Query(None, alias="from"),
    to: date | None = None,
    currency: str | None = Query(None, min_length=3, max_length=3),
    granularity: str = Query("day", pattern="^(day|week|month)$"),
    repo: NativeRepository = Depends(get_repository),
    user: str = Depends(get_current_user),
):
    d1, d2 = _range(from_, to, 366 if granularity == "day" else 1830)
    return await svc.timeseries(repo, user, d1, d2, currency, granularity)


@router.get("/categories", summary="Totals per category, Uncategorized included")
async def get_categories(
    from_: date | None = Query(None, alias="from"),
    to: date | None = None,
    currency: str | None = Query(None, min_length=3, max_length=3),
    compare: str | None = Query(None, pattern="^prev$"),
    direction: str = Query("out", pattern="^(out|in)$"),
    repo: NativeRepository = Depends(get_repository),
    user: str = Depends(get_current_user),
):
    d1, d2 = _range(from_, to, 1830)
    return await svc.categories(repo, user, d1, d2, currency, compare == "prev", direction)


@router.get("/merchants", summary="Top merchants by total, grouped by normalized vendor")
async def get_merchants(
    from_: date | None = Query(None, alias="from"),
    to: date | None = None,
    currency: str | None = Query(None, min_length=3, max_length=3),
    direction: str = Query("out", pattern="^(out|in)$"),
    limit: int = Query(10, ge=1, le=50),
    repo: NativeRepository = Depends(get_repository),
    user: str = Depends(get_current_user),
):
    d1, d2 = _range(from_, to, 1830)
    return await merchants_svc.merchants(repo, user, d1, d2, currency, direction, limit)


@router.get("/recurring", summary="Subscriptions and other recurring payments (last 12 months)")
async def get_recurring(
    currency: str | None = Query(None, min_length=3, max_length=3),
    repo: NativeRepository = Depends(get_repository),
    user: str = Depends(get_current_user),
):
    return await merchants_svc.recurring(repo, user, currency)
