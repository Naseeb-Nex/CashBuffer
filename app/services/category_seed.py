"""Default category seed. DRAFT list: not owner-approved yet, edit only this constant. Never called automatically."""

DEFAULT_CATEGORIES: list[tuple[str, str]] = [  # (name, kind)
    ("Groceries", "spend"), ("Dining Out", "spend"), ("Rent & Housing", "spend"), ("Utilities & Bills", "spend"),
    ("Transport", "spend"), ("Fuel", "spend"), ("Shopping", "spend"), ("Entertainment", "spend"),
    ("Health & Fitness", "spend"), ("Travel", "spend"), ("Education", "spend"), ("Subscriptions", "spend"),
    ("Insurance", "spend"), ("Salary", "income"), ("Other Income", "income"), ("Investments", "invest"),
    ("Transfers & Card Payments", "transfer"), ("Cash Withdrawals", "spend"), ("Miscellaneous", "spend"),
]


async def seed_household_categories(conn, household_id, user_id) -> int:
    """Idempotent: inserts missing names for the household; returns the number inserted."""
    inserted = 0
    async with conn.cursor() as cur:
        for i, (name, kind) in enumerate(DEFAULT_CATEGORIES):
            await cur.execute(
                "INSERT INTO categories (user_id, household_id, name, kind, sort_order) VALUES (%s, %s, %s, %s, %s) "
                "ON CONFLICT (household_id, lower(name)) WHERE household_id IS NOT NULL DO NOTHING;",
                (user_id, household_id, name, kind, i),
            )
            inserted += cur.rowcount
    return inserted
