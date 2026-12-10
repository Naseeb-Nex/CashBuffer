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


DEFAULT_SUBCATEGORIES: dict[str, list[str]] = {
    "Food & Dining": ["Restaurants", "Cafes & Snacks", "Food Delivery"],
    "Groceries": ["Supermarket", "Vegetables & Fruits", "Dairy & Meat"],
    "Transportation & Travel": ["Fuel", "Cab & Auto", "Public Transit", "Flights & Hotels"],
    "Shopping & Retail": ["Clothing", "Electronics", "Home & Kitchen", "Online Shopping"],
    "Utilities & Bills": ["Electricity", "Mobile & Internet", "Water & Gas", "Subscriptions"],
    "Housing & Rent": ["Rent", "Maintenance", "Repairs"],
    "Healthcare & Fitness": ["Doctor & Medicines", "Gym & Sports"],
    "Entertainment & Leisure": ["Movies & Events", "Games & Apps", "Hobbies"],
    "Education": ["Fees", "Courses", "Books"],
    "Insurance": ["Health", "Vehicle", "Life"],
    "EMI & Loans": ["Home Loan", "Personal Loan", "Credit Card EMI"],
    "Investments": ["Mutual Funds", "Stocks", "Savings & Deposits"],
    "Fees & Charges": ["Bank Charges", "Taxes", "Late Fees"],
    "Gifts & Donations": ["Gifts", "Charity"],
    "Salary & Income": ["Salary", "Business Income"],
    "Other Income": ["Interest", "Refunds & Cashback"],
}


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
    parent_placeholders = ", ".join(["(%s, %s, %s)"] * len(DEFAULT_CATEGORIES))
    parent_params: list = []
    for i, (name, kind) in enumerate(DEFAULT_CATEGORIES):
        parent_params.extend([name, kind, i + 1])

    non_spend = [(name, kind) for name, kind in DEFAULT_CATEGORIES if kind != "spend"]
    non_spend_placeholders = ", ".join(["(%s, %s)"] * len(non_spend))
    non_spend_params: list = []
    for name, kind in non_spend:
        non_spend_params.extend([name, kind])

    sub_rows = [
        (parent_name, child_name, j + 1)
        for parent_name, children in DEFAULT_SUBCATEGORIES.items()
        for j, child_name in enumerate(children)
    ]
    sub_placeholders = ", ".join(["(%s, %s, %s)"] * len(sub_rows))
    sub_params: list = []
    for parent_name, child_name, order in sub_rows:
        sub_params.extend([parent_name, child_name, order])

    async with conn.cursor() as cur:
        await cur.execute(
            f"WITH seeds(name, kind, sort_order) AS (VALUES {parent_placeholders}) "
            "INSERT INTO categories (user_id, household_id, name, kind, sort_order) "
            "SELECT %s, %s, s.name, s.kind, s.sort_order FROM seeds s "
            "WHERE NOT EXISTS ("
            "  SELECT 1 FROM categories c WHERE c.household_id = %s AND c.parent_id IS NULL AND lower(c.name) = lower(s.name)"
            ") ON CONFLICT DO NOTHING;",
            (*parent_params, user_id, household_id, household_id),
        )
        inserted += cur.rowcount

        if non_spend:
            await cur.execute(
                f"WITH kinds(name, kind) AS (VALUES {non_spend_placeholders}) "
                "UPDATE categories c SET kind = k.kind FROM kinds k "
                "WHERE c.household_id = %s AND c.parent_id IS NULL "
                "AND lower(c.name) = lower(k.name) AND c.kind = 'spend';",
                (*non_spend_params, household_id),
            )

        if sub_rows:
            await cur.execute(
                f"WITH sub_seeds(parent_name, child_name, sort_order) AS (VALUES {sub_placeholders}) "
                "INSERT INTO categories (user_id, household_id, name, kind, parent_id, sort_order) "
                "SELECT %s, %s, s.child_name, p.kind, p.id, s.sort_order "
                "FROM sub_seeds s "
                "JOIN categories p ON p.household_id = %s AND p.parent_id IS NULL AND lower(p.name) = lower(s.parent_name) "
                "WHERE NOT EXISTS ("
                "  SELECT 1 FROM categories c WHERE c.household_id = %s AND c.parent_id = p.id AND lower(c.name) = lower(s.child_name)"
                ") ON CONFLICT DO NOTHING;",
                (*sub_params, user_id, household_id, household_id, household_id),
            )
            inserted += cur.rowcount
    return inserted
