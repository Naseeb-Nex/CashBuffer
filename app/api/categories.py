from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel

from app.api.auth import get_current_user
from app.infrastructure.persistence.deps import get_repository
from app.infrastructure.persistence.native_repository import NativeRepository
from app.infrastructure.persistence.review_repository import _UNSET, CategoryInUse, ReviewRepository
from app.services.categorization import ensure_default_categories

router = APIRouter(prefix="/categories", tags=["Categories"])

Kind = Literal["spend", "income", "transfer", "invest"]


class CategoryResponse(BaseModel):
    id: int
    user_id: str
    name: str
    kind: str = "spend"
    parent_id: int | None = None
    sort_order: int | None = None
    is_archived: bool = False
    tx_count: int = 0

    model_config = {"from_attributes": True}


class CreateCategoryRequest(BaseModel):
    name: str
    kind: Kind = "spend"
    parent_id: int | None = None


class UpdateCategoryRequest(BaseModel):
    name: str | None = None
    kind: Kind | None = None
    is_archived: bool | None = None
    parent_id: int | None = None


def _out(c: dict) -> CategoryResponse:
    return CategoryResponse(id=c["id"], user_id=str(c["user_id"]), name=c["name"], kind=c["kind"],
                            parent_id=c["parent_id"], sort_order=c["sort_order"], is_archived=c["is_archived"],
                            tx_count=c.get("tx_count", 0))


async def _ctx(repo: NativeRepository, user_id: str):
    user = await repo.get_user_by_idp(user_id)
    if not user:
        user = await repo.get_or_create_user(user_id)
    hid = await repo.get_primary_household_id(user.id)
    return ReviewRepository(repo.pool), user, hid


@router.get("", response_model=list[CategoryResponse], summary="List household categories")
async def list_categories(
    include_archived: bool = Query(False),
    repo: NativeRepository = Depends(get_repository),
    user_id: str = Depends(get_current_user),
):
    cr, user, hid = await _ctx(repo, user_id)
    # Pass hid to avoid re-fetching household_id in ensure_default_categories
    await ensure_default_categories(repo, user_id, hid)
    await cr.claim_legacy_categories(hid, user.id)
    return [_out(c) for c in await cr.list_categories_full(hid, include_archived)]


async def _validate_parent(cr: ReviewRepository, hid, parent_id: int, child_kind: str) -> dict:
    parent = await cr.get_category(hid, parent_id)
    if parent is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Parent category not found")
    if parent["parent_id"] is not None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Two category levels max")
    if parent["kind"] != child_kind:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Subcategory must match parent kind")
    return parent


@router.post("", response_model=CategoryResponse, summary="Create a new category")
async def create_category(
    payload: CreateCategoryRequest,
    repo: NativeRepository = Depends(get_repository),
    user_id: str = Depends(get_current_user),
):
    cr, user, hid = await _ctx(repo, user_id)
    name = payload.name.strip()
    if not name:
        raise HTTPException(status_code=422, detail="Name is required")
    if payload.parent_id is not None:
        await _validate_parent(cr, hid, payload.parent_id, payload.kind)
    if await cr.name_exists(hid, name, parent_id=payload.parent_id):
        raise HTTPException(status_code=409, detail="Category name already exists")
    return _out(await cr.create_category(hid, user.id, name, payload.kind, payload.parent_id))


@router.patch("/{category_id}", response_model=CategoryResponse, summary="Rename, change kind or archive")
async def update_category(
    category_id: int,
    payload: UpdateCategoryRequest,
    repo: NativeRepository = Depends(get_repository),
    user_id: str = Depends(get_current_user),
):
    cr, user, hid = await _ctx(repo, user_id)
    cat = await cr.get_category(hid, category_id)
    if cat is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Category not found")

    parent_set = "parent_id" in payload.model_fields_set
    target_parent_id = payload.parent_id if parent_set else cat["parent_id"]
    target_kind = payload.kind if payload.kind is not None else cat["kind"]

    if parent_set and payload.parent_id is not None:
        if payload.parent_id == category_id:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Category cannot be its own parent")
        if await cr.has_children(hid, category_id):
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Category with subcategories cannot have a parent")
        await _validate_parent(cr, hid, payload.parent_id, target_kind)
    elif payload.kind is not None and payload.kind != cat["kind"]:
        if await cr.has_children(hid, category_id):
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Cannot change kind of a parent with subcategories")
        if target_parent_id is not None:
            await _validate_parent(cr, hid, target_parent_id, target_kind)

    if payload.is_archived is False and target_parent_id is not None:
        parent = await cr.get_category(hid, target_parent_id)
        if parent and parent["is_archived"]:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Cannot unarchive subcategory while parent is archived")

    name = payload.name.strip() if payload.name is not None else None
    if name is not None:
        if not name:
            raise HTTPException(status_code=422, detail="Name is required")
        if await cr.name_exists(hid, name, parent_id=target_parent_id, exclude_id=category_id):
            raise HTTPException(status_code=409, detail="Category name already exists")
    cat = await cr.update_category(
        hid, category_id,
        name=name if name is not None else _UNSET,
        kind=payload.kind if payload.kind is not None else _UNSET,
        is_archived=payload.is_archived if payload.is_archived is not None else _UNSET,
        parent_id=payload.parent_id if parent_set else _UNSET)
    return _out(cat)


@router.delete("/{category_id}", summary="Delete a category (reassign_to when it is in use)")
async def delete_category(
    category_id: int,
    reassign_to: int | None = Query(None),
    repo: NativeRepository = Depends(get_repository),
    user_id: str = Depends(get_current_user),
):
    cr, user, hid = await _ctx(repo, user_id)
    try:
        moved = await cr.delete_category(hid, category_id, reassign_to)
    except CategoryInUse:
        raise HTTPException(status_code=409, detail="Category in use; pass reassign_to")
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    if moved is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Category not found")
    return {"status": "success", "deleted_id": category_id, "reassigned": moved}
