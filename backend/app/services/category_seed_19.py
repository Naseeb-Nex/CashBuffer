"""Idempotent 19-category CashBuffer taxonomy seed mapped onto Securo CategoryGroup + Category."""
from __future__ import annotations

import uuid
from typing import TypedDict

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.category import Category
from app.models.category_group import CategoryGroup
from app.services.category_defaults import (
    DEFAULT_GROUPS,
    localized_name,
    name_variants,
    normalize_category_name,
)


class _CategorySpec(TypedDict, total=False):
    key: str
    name: str
    group: str
    icon: str
    color: str
    aliases: tuple[str, ...]
    treat_as_transfer: bool
    is_income: bool


# 19 CashBuffer categories mapped onto Securo's 6 CategoryGroups and Category fields.
CASHBUFFER_19_CATEGORIES: tuple[_CategorySpec, ...] = (
    {
        "key": "food",
        "name": "Food & Dining",
        "group": "food",
        "icon": "utensils",
        "color": "#F59E0B",
    },
    {
        "key": "groceries",
        "name": "Groceries",
        "group": "food",
        "icon": "shopping-cart",
        "color": "#10B981",
    },
    {
        "key": "housing",
        "name": "Housing & Rent",
        "group": "housing",
        "icon": "home",
        "color": "#8B5CF6",
        "aliases": ("Housing",),
    },
    {
        "key": "utilities_bills",
        "name": "Utilities & Bills",
        "group": "housing",
        "icon": "zap",
        "color": "#0EA5E9",
    },
    {
        "key": "transport",
        "name": "Transportation & Travel",
        "group": "transport",
        "icon": "car",
        "color": "#3B82F6",
        "aliases": ("Transport",),
    },
    {
        "key": "shopping",
        "name": "Shopping & Retail",
        "group": "other",
        "icon": "shopping-bag",
        "color": "#EC4899",
        "aliases": ("Shopping",),
    },
    {
        "key": "leisure",
        "name": "Entertainment & Leisure",
        "group": "lifestyle",
        "icon": "gamepad-2",
        "color": "#A855F7",
        "aliases": ("Leisure",),
    },
    {
        "key": "health",
        "name": "Healthcare & Fitness",
        "group": "lifestyle",
        "icon": "heart-pulse",
        "color": "#EF4444",
        "aliases": ("Health",),
    },
    {
        "key": "emi_loans",
        "name": "EMI & Loans",
        "group": "other",
        "icon": "credit-card",
        "color": "#EF4444",
    },
    {
        "key": "insurance",
        "name": "Insurance",
        "group": "other",
        "icon": "shield",
        "color": "#14B8A6",
    },
    {
        "key": "education",
        "name": "Education",
        "group": "lifestyle",
        "icon": "graduation-cap",
        "color": "#06B6D4",
    },
    {
        "key": "fees_charges",
        "name": "Fees & Charges",
        "group": "other",
        "icon": "receipt",
        "color": "#64748B",
        "aliases": ("Taxes & Fees",),
    },
    {
        "key": "cash_withdrawal",
        "name": "Cash Withdrawal",
        "group": "other",
        "icon": "banknote",
        "color": "#84CC16",
    },
    {
        "key": "donations",
        "name": "Gifts & Donations",
        "group": "other",
        "icon": "heart-handshake",
        "color": "#D946EF",
        "aliases": ("Donations",),
    },
    {
        "key": "other",
        "name": "Miscellaneous",
        "group": "other",
        "icon": "circle-help",
        "color": "#6B7280",
        "aliases": ("Other",),
    },
    {
        "key": "transfers",
        "name": "Transfers & Card Payments",
        "group": "other",
        "icon": "arrow-left-right",
        "color": "#6366F1",
        "aliases": ("Transfers",),
        "treat_as_transfer": True,
    },
    {
        "key": "investments",
        "name": "Investments",
        "group": "other",
        "icon": "trending-up",
        "color": "#10B981",
        "treat_as_transfer": True,
    },
    {
        "key": "salary",
        "name": "Salary & Income",
        "group": "income",
        "icon": "wallet",
        "color": "#22C55E",
        "is_income": True,
    },
    {
        "key": "other_income",
        "name": "Other Income",
        "group": "income",
        "icon": "plus-circle",
        "color": "#22C55E",
        "is_income": True,
    },
)


async def apply_19_category_set(
    session: AsyncSession,
    workspace_id: uuid.UUID,
    user_id: uuid.UUID,
    lang: str = "en",
) -> dict[str, int]:
    """Idempotently add any missing categories from the 19-category set to a workspace.

    Preserves all existing user/workspace categories; only adds missing ones with
    ``is_system=True``.
    """
    existing_groups_res = await session.execute(
        select(CategoryGroup).where(CategoryGroup.workspace_id == workspace_id)
    )
    existing_groups = list(existing_groups_res.scalars().all())
    group_by_key: dict[str, CategoryGroup] = {}
    group_by_name: dict[str, CategoryGroup] = {}
    for g in existing_groups:
        if g.source is None and g.source_key:
            group_by_key.setdefault(g.source_key, g)
        group_by_name.setdefault(normalize_category_name(g.name), g)

    groups_created = 0
    for gkey, gdata in DEFAULT_GROUPS.items():
        if gkey in group_by_key:
            continue
        matched = None
        for variant in name_variants(gdata):
            matched = group_by_name.get(normalize_category_name(variant))
            if matched:
                break
        if matched:
            group_by_key[gkey] = matched
            continue
        grp = CategoryGroup(
            user_id=user_id,
            workspace_id=workspace_id,
            name=localized_name(gdata, lang),
            icon=gdata["icon"],
            color=gdata["color"],
            position=gdata["position"],
            is_system=True,
            source_key=gkey,
        )
        session.add(grp)
        await session.flush()
        group_by_key[gkey] = grp
        group_by_name[normalize_category_name(grp.name)] = grp
        groups_created += 1

    existing_cats_res = await session.execute(
        select(Category).where(Category.workspace_id == workspace_id)
    )
    existing_cats = list(existing_cats_res.scalars().all())
    cat_by_key: dict[str, Category] = {}
    cat_by_name: dict[str, Category] = {}
    for c in existing_cats:
        if c.source is None and c.source_key:
            cat_by_key.setdefault(c.source_key, c)
        cat_by_name.setdefault(normalize_category_name(c.name), c)

    categories_created = 0
    for spec in CASHBUFFER_19_CATEGORIES:
        ckey = spec["key"]
        if ckey in cat_by_key:
            continue
        matched_cat = cat_by_name.get(normalize_category_name(spec["name"]))
        if matched_cat is None:
            for alias in spec.get("aliases", ()):
                matched_cat = cat_by_name.get(normalize_category_name(alias))
                if matched_cat:
                    break
        if matched_cat is not None:
            cat_by_key[ckey] = matched_cat
            continue
        grp = group_by_key.get(spec["group"])
        cat = Category(
            user_id=user_id,
            workspace_id=workspace_id,
            group_id=grp.id if grp else None,
            name=spec["name"],
            icon=spec["icon"],
            color=spec["color"],
            is_system=True,
            source_key=ckey,
            treat_as_transfer=bool(spec.get("treat_as_transfer", False)),
            is_income=bool(spec.get("is_income", False)),
        )
        session.add(cat)
        cat_by_key[ckey] = cat
        cat_by_name[normalize_category_name(cat.name)] = cat
        categories_created += 1

    await session.commit()
    return {
        "groups_created": groups_created,
        "categories_created": categories_created,
        "total_categories": len(existing_cats) + categories_created,
    }
