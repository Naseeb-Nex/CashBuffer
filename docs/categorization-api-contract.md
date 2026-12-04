# Categorization API contract (Phase 2, P2-N4)

Base path `/api/v1`, same auth as the rest of the API (`Authorization: Bearer <token>`), everything scoped to the caller's household. Synthetic example values only. Status codes: 401 no/invalid auth, 404 not found **or belongs to another household**, 422 validation, 409 conflict.

Deviations from `phase2-plan.md` section (g) are listed at the end. Everything not listed is exactly the plan's shape.

## Shared objects

```jsonc
// Transaction (GET /transactions items, resolve response). New fields are additive; old clients keep working.
{ "id": 101, "user_id": "uuid", "amount": 250.0, "currency": "INR", "is_inflow": false,
  "record_date": "2026-12-01", "vendor_raw": "UPI/P2M/412398765432/ZOMATO", "category_id": 7,
  "status": "categorized",              // parsed | needs_review | categorized
  "vendor_key": "zomato",               // null when not computed or unusable
  "category_source": "rule",            // rule | manual | null
  "rule_id": 12,                        // null when manual or none
  "review_reason": null,                // new_vendor | no_vendor | first_credit | conflict | null
  "email_url": "https://mail.google.com/mail/u/0/#all/abc123",   // Gmail link, null for manual rows
  "source": "gmail_axis",               // stored raw_source
  "sender": null }                      // null until the sender registry (PR #33) lands; UI shows source / "Bank alert"

// Category
{ "id": 7, "user_id": "uuid", "name": "Dining Out", "kind": "spend",   // spend | income | transfer | invest (only spend counts as spending)
  "parent_id": null, "sort_order": 1, "is_archived": false, "tx_count": 14 }

// Rule
{ "id": 12, "vendor_key": "zomato", "display": "Zomato", "is_inflow": false,
  "category_id": 7, "category_name": "Dining Out", "source": "manual",   // manual | learned | seed
  "hit_count": 3, "last_hit_at": "2026-12-02T09:30:00Z", "created_from_tx_id": 101,
  "user_id": "uuid", "vendor_regex": null, "default_category_id": 7 }     // last 3: legacy aliases, see deviations
```

## Categories

| Method | Path | Body | Response |
|---|---|---|---|
| GET | `/categories?include_archived=false` | - | `[Category]` (default categories are created lazily; every household always has at least one non-archived `kind: "transfer"` category named "Transfers & Card Payments" for "Not spending", and the default "Salary & Income" / "Investments" get kinds income / invest) |
| POST | `/categories` | `{"name":"Fuel","kind":"spend","parent_id":null}` (`kind` optional, default `spend`) | `Category` (409 if the name exists in the household, case-insensitive) |
| PATCH | `/categories/{id}` | `{"name"?:"..","kind"?:"..","is_archived"?:true}` | `Category` |
| DELETE | `/categories/{id}?reassign_to=<id>` | - | `{"status":"success","deleted_id":7,"reassigned":14}`; if the category has transactions or rules and no `reassign_to` is given: 409 `{"detail":"Category in use; pass reassign_to"}` |

## Rules (exact vendor_key rules)

| Method | Path | Body | Response |
|---|---|---|---|
| GET | `/rules?source=&q=&limit=100&offset=0` | - | `[Rule]` (new vendor_key rules only; legacy regex rules are returned too with `vendor_key: null`) |
| POST | `/rules` | `{"vendor_key":"zomato","is_inflow":false,"category_id":7,"apply_to_pending":true}` | `{"rule":Rule,"updated_count":2,"batch_id":"uuid"|null}` (`batch_id` null when nothing was updated). A body with `vendor_regex` + `default_category_id` still works as before (legacy). |
| PATCH | `/rules/{id}` | `{"category_id":9}` | `Rule` (source becomes `manual`) |
| DELETE | `/rules/{id}` | - | `{"status":"success","deleted_id":12}` (transactions keep their category; their `rule_id` becomes null) |

## Review inbox

`GET /review/inbox?kind=tx|email|all&reason=&limit=50&offset=0` (default `kind=all`, newest first, `limit` 1..100)

```json
{ "items": [
  { "kind": "tx", "id": 101, "date": "2026-12-01", "sender": null, "source": "gmail_axis",
    "vendor_display": "Zomato", "vendor_key": "zomato", "vendor_raw": "UPI/P2M/412398765432/ZOMATO",
    "amount": 250.0, "currency": "INR", "is_inflow": false, "is_person": false,
    "reason": "new_vendor", "email_url": "https://mail.google.com/mail/u/0/#all/abc123",
    "suggested_category_id": null },
  { "kind": "email", "id": 5, "date": "2026-12-02T08:00:00Z", "sender": null, "source": null,
    "vendor_display": null, "vendor_key": null, "vendor_raw": null, "amount": null, "currency": null,
    "is_inflow": null, "is_person": false, "reason": "unparsed_email",
    "email_url": "https://mail.google.com/mail/u/0/#all/def456", "suggested_category_id": null }
 ], "total": 2 }
```
`reason` for tx = `review_reason` (computed on the fly for old rows: `no_vendor` / `new_vendor`); `reason` filter applies to both kinds (`unparsed_email` for emails). `suggested_category_id` is only set for `first_credit` (the debit rule's category). `sender` is null until the sender registry (PR #33) lands; `source` is the stored `raw_source`. Email items **never contain email text**.

## Resolve, undo, emails, auto-recent

`POST /review/{tx_id}/resolve`  body `{"category_id":7,"remember_vendor":true}` (`remember_vendor` optional: default `true` for normal vendors, `false` for person-to-person and for rows without a vendor_key; a person row can still be remembered by sending `true`)

```json
{ "transaction": {Transaction, "status":"categorized", "category_source":"manual"},
  "rule": {Rule} , "updated_pending_count": 3, "batch_id": "uuid" }
```
`rule` is null when not remembered; `updated_pending_count` = other pending (`needs_review`) transactions of the same household + vendor_key + direction that were categorized with the rule (`category_source: "rule"`); all changes share one `batch_id` (null only if nothing at all changed). 404 for another household's tx; 400 if the category is not in the household. Nothing is ever deleted by this endpoint.

`POST /review/undo`  body `{"batch_id":"uuid"}` -> `{"reverted_count":4}`. Restores every transaction of the batch to its previous category/status/source, and deletes a rule that this batch created. 404 for an unknown batch or another household's; calling it twice returns 409.

`POST /review/emails/{id}/resolve` -> `{"resolved":true}` (marks the quarantined email handled; 404 otherwise).

`GET /review/auto-recent?limit=50` -> `{"items":[{Transaction, "category_name":"Dining Out"}]}` the last automatically categorized transactions (`category_source = "rule"`).

## Other changed endpoints
- `GET /transactions`, `GET /transactions/{id}`, `/ingestion/*` responses gain `vendor_key`, `category_source`, `rule_id`, `review_reason` (additive).
- `POST /ingestion/re-evaluate` now runs the exact-key engine first (then the legacy matcher for old regex rules); response unchanged.

## Deviations from the plan
1. `GET /rules` items also carry `user_id`, `vendor_regex`, `default_category_id` (legacy aliases) so existing clients keep working; `GET /rules` supports `offset`.
2. `POST /rules` returns `batch_id: null` when no pending transaction was updated.
3. Review inbox items add `source`, `vendor_raw`, `is_person`; `sender` is null for now (not stored yet).
4. Inbox email items use `reason: "unparsed_email"`.
5. `/categories` list items also carry `user_id` (legacy).
6. `POST /review/undo` returns 409 when the batch was already undone; the plan's 10-minute undo window is **not enforced server-side** (UI can hide the button).
7. Undo restores transactions and removes a rule created by that batch; a rule that already existed and was only re-pointed is not restored.

8. Transaction objects also carry `email_url`, `source`, `sender` (null) everywhere (UI request).
9. `POST /review/{id}/resolve`: `batch_id` is always a string (never null). `POST /rules` still returns null when nothing pending was updated.
10. `GET /categories` guarantees a transfer-kind category even before the (unapproved) full category seed exists.
