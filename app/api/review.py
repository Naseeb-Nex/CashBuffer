"""Phase 2 review API: inbox, resolve, undo, unparsed-email handling, recent auto-categorized."""
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel

from app.api.auth import get_current_user
from app.api.transactions import _to_response
from app.domain.models import Transaction, TransactionStatus
from app.domain.vendor_key import normalize_vendor
from app.infrastructure.persistence.deps import get_repository
from app.infrastructure.persistence.native_repository import NativeRepository
from app.infrastructure.persistence.review_repository import ReviewRepository
from app.services.review_service import resolve_review, undo_batch

router = APIRouter(prefix="/review", tags=["Review"])


class ResolveRequest(BaseModel):
    category_id: int
    remember_vendor: bool | None = None


class UndoRequest(BaseModel):
    batch_id: uuid.UUID


async def household_ctx(repo: NativeRepository = Depends(get_repository), user_id: str = Depends(get_current_user)):
    user = await repo.get_user_by_idp(user_id)
    if not user:
        user = await repo.get_or_create_user(user_id)
    hid = await repo.get_primary_household_id(user.id)
    return ReviewRepository(repo.pool), user, hid


def rule_json(rule: dict, cat_names: dict | None = None) -> dict:
    return {
        "id": rule["id"], "vendor_key": rule["vendor_key"], "display": (rule["vendor_key"] or "").title(),
        "is_inflow": rule["is_inflow"], "category_id": rule["default_category_id"],
        "category_name": (cat_names or {}).get(rule["default_category_id"]), "source": rule["source"],
        "hit_count": rule["hit_count"], "last_hit_at": rule["last_hit_at"],
        "created_from_tx_id": rule["created_from_tx_id"], "user_id": str(rule["user_id"]), "vendor_regex": None,
        "default_category_id": rule["default_category_id"],
    }


def tx_json(row: dict) -> dict:
    tx = Transaction(
        id=row["id"], user_id=str(row["user_id"]), amount=float(row["amount"]), currency=row["currency"],
        is_inflow=row["is_inflow"], record_date=row["record_date"], vendor_raw=row["vendor_raw"],
        category_id=row["category_id"], status=TransactionStatus(row["status"]), vendor_key=row["vendor_key"],
        category_source=row["category_source"], rule_id=row["rule_id"], review_reason=row["review_reason"],
        email_url=row["email_url"], raw_source=row["raw_source"])
    return _to_response(tx).model_dump(mode="json")


@router.get("/inbox", summary="Review inbox: pending transactions and unparsed emails (link only)")
async def inbox(kind: str = Query("all", pattern="^(tx|email|all)$"), reason: str | None = None,
                limit: int = Query(50, ge=1, le=100), offset: int = Query(0, ge=0), ctx=Depends(household_ctx)):
    repo, user, hid = ctx
    rows, total = await repo.review_inbox(hid, user.id, None if kind == "all" else kind, reason, limit, offset)
    items = []
    for r in rows:
        vk = normalize_vendor(r["vendor_raw"]) if r["kind"] == "tx" else None
        key = (r["vendor_key"] or (vk.key if vk else None)) if r["kind"] == "tx" else None
        suggested = None
        if r["kind"] == "tx" and r["reason"] == "first_credit" and key:
            debit = await repo.get_rule(hid, key, False)
            suggested = debit["default_category_id"] if debit else None
        items.append({
            "kind": r["kind"], "id": r["id"], "date": r["d"], "sender": None, "source": r["source"],
            "vendor_display": key.title() if key else None, "vendor_key": key, "vendor_raw": r["vendor_raw"],
            "amount": r["amount"], "currency": r["currency"], "is_inflow": r["is_inflow"],
            "is_person": bool(vk and vk.is_person), "reason": r["reason"], "email_url": r["email_url"],
            "suggested_category_id": suggested,
        })
    return {"items": items, "total": total}


@router.post("/undo", summary="Undo one categorization batch")
async def undo(payload: UndoRequest, ctx=Depends(household_ctx)):
    repo, user, hid = ctx
    n = await undo_batch(repo, hid, user.id, payload.batch_id)
    if n is None:
        raise HTTPException(status_code=404, detail="Batch not found")
    if n == -1:
        raise HTTPException(status_code=409, detail="Batch already undone")
    return {"reverted_count": n}


@router.get("/auto-recent", summary="Recently auto-categorized transactions")
async def auto_recent(limit: int = Query(50, ge=1, le=100), ctx=Depends(household_ctx)):
    repo, user, hid = ctx
    rows = await repo.list_auto_recent(hid, limit)
    return {"items": [{**tx_json(r), "category_name": r["category_name"]} for r in rows]}


@router.post("/emails/{email_id}/resolve", summary="Mark an unparsed email as handled")
async def resolve_email(email_id: int, ctx=Depends(household_ctx)):
    repo, user, hid = ctx
    if not await repo.resolve_email(hid, user.id, email_id):
        raise HTTPException(status_code=404, detail="Email not found")
    return {"resolved": True}


@router.post("/{tx_id}/resolve", summary="Categorize a pending transaction, optionally remembering the vendor")
async def resolve(tx_id: int, payload: ResolveRequest, ctx=Depends(household_ctx)):
    repo, user, hid = ctx
    try:
        res = await resolve_review(repo, hid, user.id, tx_id, payload.category_id, payload.remember_vendor)
    except ValueError:
        raise HTTPException(status_code=400, detail="Category does not exist in this household")
    if res is None:
        raise HTTPException(status_code=404, detail="Transaction not found")
    row = await repo.get_tx(hid, tx_id)
    cats = {c["id"]: c["name"] for c in await repo.list_categories_full(hid, True)}
    return {"transaction": tx_json(row), "rule": rule_json(res["rule"], cats) if res["rule"] else None,
            "updated_pending_count": res["updated_pending_count"], "batch_id": str(res["batch_id"])}
