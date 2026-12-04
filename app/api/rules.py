import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel

from app.api.auth import get_current_user
from app.api.review import rule_json
from app.domain.vendor_key import normalize_vendor
from app.infrastructure.persistence.deps import get_repository
from app.infrastructure.persistence.native_repository import NativeRepository
from app.infrastructure.persistence.review_repository import ReviewRepository
from app.services.categorization import create_or_update_vendor_rule, matches_pattern
from app.services.review_service import apply_rule_to_pending

router = APIRouter(prefix="/rules", tags=["Rules"])


class CreateRuleRequest(BaseModel):
    # new exact-key rule
    vendor_key: str | None = None
    is_inflow: bool = False
    category_id: int | None = None
    apply_to_pending: bool = True
    # legacy regex rule
    vendor_regex: str | None = None
    default_category_id: int | None = None
    re_evaluate_pending: bool = True


class PatchRuleRequest(BaseModel):
    category_id: int


class TestRuleRequest(BaseModel):
    pattern: str
    vendor_text: str


async def _ctx(repo: NativeRepository, user_id: str):
    user = await repo.get_user_by_idp(user_id)
    if not user:
        user = await repo.get_or_create_user(user_id)
    return ReviewRepository(repo.pool), user, await repo.get_primary_household_id(user.id)


@router.get("", summary="List vendor rules (exact vendor_key rules and legacy regex rules)")
async def list_rules(
    source: str | None = Query(None),
    q: str | None = Query(None),
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    repo: NativeRepository = Depends(get_repository),
    user_id: str = Depends(get_current_user),
):
    cr, user, hid = await _ctx(repo, user_id)
    cats = {c["id"]: c["name"] for c in await cr.list_categories_full(hid, True)}
    out = [rule_json(r, cats) for r in await cr.list_rules(hid, source, q, limit, offset)]
    if source is None and q is None and offset == 0:  # legacy regex rules stay visible to old clients
        for r in await repo.get_vendor_rules(user.id):
            out.append({"id": r.id, "vendor_key": None, "display": r.vendor_regex, "is_inflow": None,
                        "category_id": r.default_category_id, "category_name": cats.get(r.default_category_id),
                        "source": "legacy", "hit_count": 0, "last_hit_at": None, "created_from_tx_id": None,
                        "user_id": r.user_id, "vendor_regex": r.vendor_regex,
                        "default_category_id": r.default_category_id})
    return out


@router.post("", summary="Create or update a vendor rule")
async def create_rule(
    payload: CreateRuleRequest,
    repo: NativeRepository = Depends(get_repository),
    user_id: str = Depends(get_current_user),
):
    cr, user, hid = await _ctx(repo, user_id)
    cats = {c["id"]: c["name"] for c in await cr.list_categories_full(hid, True)}

    if payload.vendor_regex is not None:  # legacy path, unchanged behaviour
        if payload.default_category_id is None:
            raise HTTPException(status_code=422, detail="default_category_id is required")
        cat = await repo.get_category_by_id(user.id, payload.default_category_id)
        if not cat:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Referenced category does not exist")
        rule = await create_or_update_vendor_rule(
            repo=repo, user_id=user.id, vendor_pattern=payload.vendor_regex,
            category_id=payload.default_category_id, re_evaluate_pending=payload.re_evaluate_pending)
        return {"id": rule.id, "user_id": rule.user_id, "vendor_regex": rule.vendor_regex,
                "default_category_id": rule.default_category_id, "category_name": cat.name}

    key = normalize_vendor(payload.vendor_key).key if payload.vendor_key else None
    if key is None or payload.category_id is None:
        raise HTTPException(status_code=422, detail="vendor_key (usable) and category_id are required")
    if payload.category_id not in cats:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Referenced category does not exist")
    rule = await cr.upsert_rule(hid, user.id, key, payload.is_inflow, payload.category_id, "manual")
    updated, batch_id = 0, None
    if payload.apply_to_pending:
        batch = uuid.uuid4()
        updated = await apply_rule_to_pending(cr, hid, user.id, rule, batch)
        batch_id = str(batch) if updated else None
    return {"rule": rule_json(rule, cats), "updated_count": updated, "batch_id": batch_id}


@router.patch("/{rule_id}", summary="Point a rule at another category")
async def patch_rule(
    rule_id: int,
    payload: PatchRuleRequest,
    repo: NativeRepository = Depends(get_repository),
    user_id: str = Depends(get_current_user),
):
    cr, user, hid = await _ctx(repo, user_id)
    cats = {c["id"]: c["name"] for c in await cr.list_categories_full(hid, True)}
    if payload.category_id not in cats:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Referenced category does not exist")
    rule = await cr.update_rule_category(hid, rule_id, payload.category_id)
    if rule is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Rule not found")
    return rule_json(rule, cats)


@router.delete("/{rule_id}", summary="Delete a vendor rule")
async def delete_rule(
    rule_id: int,
    repo: NativeRepository = Depends(get_repository),
    user_id: str = Depends(get_current_user),
):
    cr, user, hid = await _ctx(repo, user_id)
    success = await cr.delete_rule(hid, rule_id) or await repo.delete_vendor_rule(user.id, rule_id)
    if not success:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Rule not found")
    return {"status": "success", "deleted_id": rule_id}


@router.post("/test", summary="Test vendor rule matching logic")
async def test_rule(payload: TestRuleRequest):
    matched = matches_pattern(payload.pattern, payload.vendor_text)
    return {"pattern": payload.pattern, "vendor_text": payload.vendor_text, "matched": matched}
