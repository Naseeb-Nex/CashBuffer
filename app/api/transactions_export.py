from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse

from app.api.auth import get_current_user
from app.domain.models import TransactionStatus
from app.infrastructure.persistence.deps import get_repository
from app.infrastructure.persistence.native_repository import NativeRepository
from app.services.explorer import stream_csv

router = APIRouter(prefix="/transactions", tags=["Transactions"])


@router.get("/export.csv", summary="Export the filtered transactions as CSV (same filters as the list)")
async def export_csv(
    repo: NativeRepository = Depends(get_repository),
    user_id: str = Depends(get_current_user),
    status_filter: TransactionStatus | None = Query(None, alias="status"),
    category_id: int | None = Query(None),
    start_date: date | None = Query(None),
    end_date: date | None = Query(None),
    search: str | None = Query(None),
    q: str | None = Query(None),
    min_amount: float | None = Query(None),
    max_amount: float | None = Query(None),
    uncategorized: bool = Query(False),
    direction: str | None = Query(None, pattern="^(in|out)$"),
):
    if uncategorized and category_id is not None:
        raise HTTPException(422, "uncategorized and category_id are mutually exclusive")
    return StreamingResponse(
        stream_csv(repo, user_id, status=status_filter, category_id=category_id, start_date=start_date,
                   end_date=end_date, search=search or q, min_amount=min_amount, max_amount=max_amount,
                   uncategorized=uncategorized, direction=direction),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": "attachment; filename=transactions.csv"},
    )
