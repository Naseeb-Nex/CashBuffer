"""Default category seed: the 19 categories approved by the owner (Phase 2 plan, section 1a).
Edit only DEFAULT_CATEGORIES. Applied idempotently per household by ensure_default_categories()."""

DEFAULT_CATEGORIES: list[tuple[str, str]] = [  # (name, kind); kind != "spend" is NOT counted as spending
    ("Food & Dining", "spend"), ("Groceries", "spend"), ("Housing & Rent", "spend"), ("Utilities & Bills", "spend"),
    ("Transportation & Travel", "spend"), ("Shopping & Retail", "spend"), ("Entertainment & Leisure", "spend"),
    ("Healthcare & Fitness", "spend"), ("EMI & Loans", "spend"), ("Insurance", "spend"), ("Education", "spend"),
    ("Fees & Charges", "spend"), ("Cash Withdrawal", "spend"), ("Gifts & Donations", "spend"),
    ("Miscellaneous", "spend"), ("Transfers & Card Payments", "transfer"), ("Investments", "invest"),
    ("Salary & Income", "income"), ("Other Income", "income"),
]


async def seed_household_categories(conn, household_id, user_id) -> int:
    """Idempotent: inserts the missing names for the household (case-insensitive) and returns how many were added.
    Existing default-named rows still marked 'spend' get their kind (income/invest/transfer).
    shortcut: a later manual change of such a row back to 'spend' would be re-set; fine until kinds become sticky."""
    async with conn.cursor() as cur:
        # Fast path (hot GET /categories): skip 19 writes when seed already present.
        # One indexed SELECT beats 19 INSERTs + 4 UPDATEs on high-latency DBs.
        await cur.execute(
            "SELECT lower(name) AS n, kind FROM categories WHERE household_id = %s;",
            (household_id,),
        )
        have = {(r[0], r[1]) for r in await cur.fetchall()}
        if all((n.lower(), k) in have for n, k in DEFAULT_CATEGORIES):
            return 0
    inserted = 0
    async with conn.cursor() as cur:
        for i, (name, kind) in enumerate(DEFAULT_CATEGORIES):
            await cur.execute(
                "INSERT INTO categories (user_id, household_id, name, kind, sort_order) VALUES (%s, %s, %s, %s, %s) "
                "ON CONFLICT (household_id, lower(name)) WHERE household_id IS NOT NULL DO NOTHING;",
                (user_id, household_id, name, kind, i + 1),
            )
            inserted += cur.rowcount
            if kind != "spend":
                await cur.execute(
                    "UPDATE categories SET kind = %s WHERE household_id = %s AND lower(name) = lower(%s) AND kind = 'spend';",
                    (kind, household_id, name),
                )
    return inserted
