-- Migration: 018_subcategories_seed
-- Description: Scope category name uniqueness by (household_id, parent_id) and seed default subcategories idempotently per household.

DROP INDEX IF EXISTS uq_categories_household_lower_name;
CREATE UNIQUE INDEX IF NOT EXISTS uq_categories_household_parent_lower_name
    ON categories (household_id, coalesce(parent_id, 0), lower(name))
    WHERE household_id IS NOT NULL;

WITH sub_seeds(parent_name, child_name, sort_order) AS (
    VALUES
        ('Food & Dining', 'Restaurants', 1),
        ('Food & Dining', 'Cafes & Snacks', 2),
        ('Food & Dining', 'Food Delivery', 3),
        ('Groceries', 'Supermarket', 1),
        ('Groceries', 'Vegetables & Fruits', 2),
        ('Groceries', 'Dairy & Meat', 3),
        ('Transportation & Travel', 'Fuel', 1),
        ('Transportation & Travel', 'Cab & Auto', 2),
        ('Transportation & Travel', 'Public Transit', 3),
        ('Transportation & Travel', 'Flights & Hotels', 4),
        ('Shopping & Retail', 'Clothing', 1),
        ('Shopping & Retail', 'Electronics', 2),
        ('Shopping & Retail', 'Home & Kitchen', 3),
        ('Shopping & Retail', 'Online Shopping', 4),
        ('Utilities & Bills', 'Electricity', 1),
        ('Utilities & Bills', 'Mobile & Internet', 2),
        ('Utilities & Bills', 'Water & Gas', 3),
        ('Utilities & Bills', 'Subscriptions', 4),
        ('Housing & Rent', 'Rent', 1),
        ('Housing & Rent', 'Maintenance', 2),
        ('Housing & Rent', 'Repairs', 3),
        ('Healthcare & Fitness', 'Doctor & Medicines', 1),
        ('Healthcare & Fitness', 'Gym & Sports', 2),
        ('Entertainment & Leisure', 'Movies & Events', 1),
        ('Entertainment & Leisure', 'Games & Apps', 2),
        ('Entertainment & Leisure', 'Hobbies', 3),
        ('Education', 'Fees', 1),
        ('Education', 'Courses', 2),
        ('Education', 'Books', 3),
        ('Insurance', 'Health', 1),
        ('Insurance', 'Vehicle', 2),
        ('Insurance', 'Life', 3),
        ('EMI & Loans', 'Home Loan', 1),
        ('EMI & Loans', 'Personal Loan', 2),
        ('EMI & Loans', 'Credit Card EMI', 3),
        ('Investments', 'Mutual Funds', 1),
        ('Investments', 'Stocks', 2),
        ('Investments', 'Savings & Deposits', 3),
        ('Fees & Charges', 'Bank Charges', 1),
        ('Fees & Charges', 'Taxes', 2),
        ('Fees & Charges', 'Late Fees', 3),
        ('Gifts & Donations', 'Gifts', 1),
        ('Gifts & Donations', 'Charity', 2),
        ('Salary & Income', 'Salary', 1),
        ('Salary & Income', 'Business Income', 2),
        ('Other Income', 'Interest', 1),
        ('Other Income', 'Refunds & Cashback', 2)
)
INSERT INTO categories (user_id, household_id, name, kind, parent_id, sort_order)
SELECT p.user_id, p.household_id, s.child_name, p.kind, p.id, s.sort_order
FROM sub_seeds s
JOIN categories p
  ON p.household_id IS NOT NULL
 AND p.parent_id IS NULL
 AND lower(p.name) = lower(s.parent_name)
WHERE NOT EXISTS (
    SELECT 1
    FROM categories c
    WHERE c.household_id = p.household_id
      AND c.parent_id = p.id
      AND lower(c.name) = lower(s.child_name)
)
ON CONFLICT DO NOTHING;
