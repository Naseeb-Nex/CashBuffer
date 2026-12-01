"""P2-N4: categorization API (categories, rules, review inbox, resolve/undo). Real DB, synthetic vendors."""
import uuid

API = "/api/v1"


async def _cats(client, h):
    return {c["name"]: c for c in (await client.get(f"{API}/categories", headers=h)).json()}


async def _ingest(client, h, vendor, amount=10.0, is_inflow=False, day="2026-12-01"):
    r = await client.post(f"{API}/ingestion/direct", headers=h,
                          json={"amount": amount, "vendor_raw": vendor, "is_inflow": is_inflow, "record_date": day})
    assert r.status_code == 200, r.text
    return r.json()


async def test_auth_required(client):
    for method, path in (("get", "/review/inbox"), ("post", "/review/undo"), ("get", "/review/auto-recent"),
                         ("get", "/categories"), ("get", "/rules")):
        r = await getattr(client, method)(f"{API}{path}")
        assert r.status_code == 401


async def test_categories_crud_kind_delete_and_isolation(client, auth_headers_alice, auth_headers_bob):
    cats = await _cats(client, auth_headers_alice)
    assert any(c["kind"] == "transfer" for c in cats.values())  # "Not spending" target exists for every user
    assert cats["Investments"]["kind"] == "invest" and cats["Salary & Income"]["kind"] == "income"
    r = await client.post(f"{API}/categories", headers=auth_headers_alice, json={"name": "Fuel", "kind": "spend"})
    assert r.status_code == 200 and r.json()["kind"] == "spend" and r.json()["tx_count"] == 0
    fuel = r.json()
    dup = await client.post(f"{API}/categories", headers=auth_headers_alice, json={"name": "fuel"})
    assert dup.status_code == 409
    # Bob has the same names available and cannot touch Alice's category
    assert (await client.post(f"{API}/categories", headers=auth_headers_bob, json={"name": "Fuel"})).status_code == 200
    assert (await client.patch(f"{API}/categories/{fuel['id']}", headers=auth_headers_bob,
                               json={"is_archived": True})).status_code == 404
    p = await client.patch(f"{API}/categories/{fuel['id']}", headers=auth_headers_alice,
                           json={"name": "Petrol", "kind": "transfer", "is_archived": True})
    assert p.status_code == 200 and (p.json()["name"], p.json()["kind"], p.json()["is_archived"]) == ("Petrol", "transfer", True)
    assert "Petrol" not in await _cats(client, auth_headers_alice)
    assert (await client.get(f"{API}/categories?include_archived=true", headers=auth_headers_alice)).json()
    # in use -> 409, with reassign_to -> moved
    other = cats["Groceries"]
    tx = await _ingest(client, auth_headers_alice, "UPI/P2M/1/SHOPX")
    await client.patch(f"{API}/transactions/{tx['id']}", headers=auth_headers_alice, json={"category_id": fuel["id"]})
    assert (await client.delete(f"{API}/categories/{fuel['id']}", headers=auth_headers_alice)).status_code == 409
    d = await client.delete(f"{API}/categories/{fuel['id']}?reassign_to={other['id']}", headers=auth_headers_alice)
    assert d.status_code == 200 and d.json()["reassigned"] == 1
    assert (await client.delete(f"{API}/categories/{fuel['id']}", headers=auth_headers_alice)).status_code == 404


async def test_inbox_resolve_remember_bulk_and_undo(client, auth_headers_alice, auth_headers_bob):
    h = auth_headers_alice
    groceries = (await _cats(client, h))["Groceries"]["id"]
    t1 = await _ingest(client, h, "UPI/P2M/412398765432/NEWSHOP", day="2026-12-01")
    t2 = await _ingest(client, h, "UPI/P2M/987654321098/NEWSHOP", amount=11.0, day="2026-12-02")
    t3 = await _ingest(client, h, "UPI/P2M/1/OTHERSHOP", day="2026-12-03")
    assert t1["status"] == "needs_review" and t1["review_reason"] == "new_vendor" and t1["vendor_key"] == "newshop"

    inbox = (await client.get(f"{API}/review/inbox?kind=tx", headers=h)).json()
    assert inbox["total"] == 3 and [i["id"] for i in inbox["items"]] == [t3["id"], t2["id"], t1["id"]]
    item = inbox["items"][2]
    assert (item["vendor_key"], item["vendor_display"], item["reason"], item["is_person"]) == ("newshop", "Newshop", "new_vendor", False)
    page = (await client.get(f"{API}/review/inbox?limit=1&offset=1", headers=h)).json()
    assert page["total"] == 3 and len(page["items"]) == 1
    assert (await client.get(f"{API}/review/inbox?reason=first_credit", headers=h)).json()["total"] == 0

    # Bob cannot see or resolve Alice's rows
    assert (await client.get(f"{API}/review/inbox", headers=auth_headers_bob)).json()["total"] == 0
    assert (await client.post(f"{API}/review/{t1['id']}/resolve", headers=auth_headers_bob,
                              json={"category_id": groceries})).status_code in (400, 404)

    res = await client.post(f"{API}/review/{t1['id']}/resolve", headers=h,
                            json={"category_id": groceries, "remember_vendor": True})
    assert res.status_code == 200
    body = res.json()
    assert body["transaction"]["category_source"] == "manual" and body["transaction"]["status"] == "categorized"
    assert body["rule"]["vendor_key"] == "newshop" and body["rule"]["source"] == "manual"
    assert body["updated_pending_count"] == 1 and body["batch_id"]
    after = (await client.get(f"{API}/review/inbox?kind=tx", headers=h)).json()
    assert [i["id"] for i in after["items"]] == [t3["id"]]  # t2 followed the rule
    recent = (await client.get(f"{API}/review/auto-recent", headers=h)).json()["items"]
    assert [i["id"] for i in recent] == [t2["id"]] and recent[0]["category_source"] == "rule" and recent[0]["category_name"] == "Groceries"

    # new ingestion of the same vendor is now auto-categorized (rule created by the review)
    t4 = await _ingest(client, h, "UPI/P2M/5/NEWSHOP", day="2026-12-04")
    assert t4["status"] == "categorized" and t4["category_source"] == "rule"

    # undo the batch: both rows back to needs_review, rule created by the batch is gone; second undo -> 409
    u = await client.post(f"{API}/review/undo", headers=h, json={"batch_id": body["batch_id"]})
    assert u.status_code == 200 and u.json()["reverted_count"] == 2
    assert (await client.post(f"{API}/review/undo", headers=h, json={"batch_id": body["batch_id"]})).status_code == 409
    assert (await client.post(f"{API}/review/undo", headers=auth_headers_bob, json={"batch_id": body["batch_id"]})).status_code == 404
    assert (await client.post(f"{API}/review/undo", headers=h, json={"batch_id": str(uuid.uuid4())})).status_code == 404
    again = (await client.get(f"{API}/review/inbox?kind=tx", headers=h)).json()
    assert {i["id"] for i in again["items"]} == {t1["id"], t2["id"], t3["id"]}
    assert not [r for r in (await client.get(f"{API}/rules", headers=h)).json() if r["vendor_key"] == "newshop"]
    for t in (t1, t2):  # nothing was ever deleted
        assert (await client.get(f"{API}/transactions/{t['id']}", headers=h)).status_code == 200


async def test_person_defaults_to_no_remember_and_first_credit(client, auth_headers_alice):
    h = auth_headers_alice
    cats = await _cats(client, h)
    p1 = await _ingest(client, h, "UPI/P2A/123456789012/RAMESH KUMAR/HDFC BANK", day="2026-12-01")
    p2 = await _ingest(client, h, "UPI/P2A/123456789013/RAMESH KUMAR/HDFC BANK", amount=12.0, day="2026-12-02")
    item = [i for i in (await client.get(f"{API}/review/inbox", headers=h)).json()["items"] if i["id"] == p1["id"]][0]
    assert item["is_person"] is True
    r = await client.post(f"{API}/review/{p1['id']}/resolve", headers=h, json={"category_id": cats["Miscellaneous"]["id"]})
    assert r.json()["rule"] is None and r.json()["updated_pending_count"] == 0
    assert (await client.get(f"{API}/transactions/{p2['id']}", headers=h)).json()["status"] == "needs_review"

    d = await _ingest(client, h, "UPI/P2M/1/SOMESHOP", day="2026-12-03")
    await client.post(f"{API}/review/{d['id']}/resolve", headers=h, json={"category_id": cats["Shopping & Retail"]["id"]})
    c = await _ingest(client, h, "UPI/P2M/2/SOMESHOP", is_inflow=True, day="2026-12-04")
    assert c["review_reason"] == "first_credit"
    inbox = {i["id"]: i for i in (await client.get(f"{API}/review/inbox?reason=first_credit", headers=h)).json()["items"]}
    assert inbox[c["id"]]["suggested_category_id"] == cats["Shopping & Retail"]["id"]


async def test_rules_api_apply_patch_delete_isolation(client, auth_headers_alice, auth_headers_bob):
    h = auth_headers_alice
    cats = await _cats(client, h)
    t = await _ingest(client, h, "UPI/P2M/1/RULESHOP")
    r = await client.post(f"{API}/rules", headers=h, json={"vendor_key": "RULESHOP", "is_inflow": False,
                                                           "category_id": cats["Shopping & Retail"]["id"]})
    assert r.status_code == 200
    b = r.json()
    assert b["rule"]["vendor_key"] == "ruleshop" and b["updated_count"] == 1 and b["batch_id"]
    assert (await client.get(f"{API}/transactions/{t['id']}", headers=h)).json()["category_source"] == "rule"
    assert (await client.post(f"{API}/rules", headers=h, json={"vendor_key": "x", "category_id": 1})).status_code == 422
    assert (await client.post(f"{API}/rules", headers=h, json={"vendor_key": "ruleshop", "category_id": 999999})).status_code == 400
    rid = b["rule"]["id"]
    assert (await client.patch(f"{API}/rules/{rid}", headers=auth_headers_bob, json={"category_id": 1})).status_code in (400, 404)
    assert (await client.delete(f"{API}/rules/{rid}", headers=auth_headers_bob)).status_code == 404
    assert [x["id"] for x in (await client.get(f"{API}/rules?q=ruleSH", headers=h)).json()] == [rid]
    assert (await client.get(f"{API}/rules?q=ruleSH", headers=auth_headers_bob)).json() == []
    p = await client.patch(f"{API}/rules/{rid}", headers=h, json={"category_id": cats["Groceries"]["id"]})
    assert p.status_code == 200 and p.json()["category_id"] == cats["Groceries"]["id"] and p.json()["source"] == "manual"
    d = await client.delete(f"{API}/rules/{rid}", headers=h)
    assert d.status_code == 200
    tx = (await client.get(f"{API}/transactions/{t['id']}", headers=h)).json()
    assert tx["category_id"] is not None and tx["rule_id"] is None  # transaction keeps its category


async def test_unparsed_email_items_never_expose_text(client, auth_headers_alice, auth_headers_bob, native_repo, unique_user_alice):
    secret = "SECRET-BODY-12345 account number"
    user = await native_repo.get_or_create_user(unique_user_alice)
    q = await native_repo.add_quarantined_email(user.id, secret, "No parser matched")
    inbox = await client.get(f"{API}/review/inbox?kind=email", headers=auth_headers_alice)
    assert inbox.status_code == 200 and secret not in inbox.text and "email_text" not in inbox.text
    item = inbox.json()["items"][0]
    assert (item["kind"], item["id"], item["reason"], item["amount"]) == ("email", q.id, "unparsed_email", None)
    assert (await client.get(f"{API}/review/inbox", headers=auth_headers_bob)).json()["total"] == 0
    assert (await client.post(f"{API}/review/emails/{q.id}/resolve", headers=auth_headers_bob)).status_code == 404
    assert (await client.post(f"{API}/review/emails/{q.id}/resolve", headers=auth_headers_alice)).json() == {"resolved": True}
    assert (await client.get(f"{API}/review/inbox?kind=email", headers=auth_headers_alice)).json()["total"] == 0


async def test_re_evaluate_uses_engine_and_transactions_expose_new_fields(client, auth_headers_alice):
    h = auth_headers_alice
    cats = await _cats(client, h)
    t = await _ingest(client, h, "UPI/P2M/1/LATERSHOP")
    assert t["status"] == "needs_review"
    # a rule created without apply_to_pending, then re-evaluate
    await client.post(f"{API}/rules", headers=h, json={"vendor_key": "latershop", "category_id": cats["Shopping & Retail"]["id"],
                                                       "apply_to_pending": False})
    rr = await client.post(f"{API}/ingestion/re-evaluate", headers=h)
    assert rr.status_code == 200 and rr.json()["updated_count"] == 1
    lst = (await client.get(f"{API}/transactions", headers=h)).json()
    tx = [x for x in lst if x["id"] == t["id"]][0]
    assert (tx["status"], tx["category_source"], tx["vendor_key"]) == ("categorized", "rule", "latershop")
    assert "email_url" in tx and "source" in tx and tx["sender"] is None


async def test_inbox_total_past_end_and_legacy_claim_is_safe(client, auth_headers_alice, auth_headers_bob, native_repo,
                                                             unique_user_alice, unique_user_bob):
    h = auth_headers_alice
    for i in range(3):
        await _ingest(client, h, f"UPI/P2M/1/PAGESHOP{i}", day=f"2026-12-0{i + 1}")
    far = (await client.get(f"{API}/review/inbox?limit=10&offset=50", headers=h)).json()
    assert far["items"] == [] and far["total"] == 3

    alice = await native_repo.get_or_create_user(unique_user_alice)
    bob = await native_repo.get_or_create_user(unique_user_bob)
    async with native_repo.pool.connection() as conn:  # legacy rows without household, incl. duplicate names
        for uid, name in ((alice.id, "Legacy One"), (alice.id, "legacy one"), (alice.id, "Legacy Two"), (bob.id, "Bob Legacy")):
            await conn.execute("INSERT INTO categories (user_id, household_id, name) VALUES (%s, NULL, %s);", (uid, name))

    async def legacy_left(uid):
        async with native_repo.pool.connection() as conn:
            cur = await conn.execute("SELECT name FROM categories WHERE user_id = %s AND household_id IS NULL ORDER BY id;", (uid,))
            return [r[0] for r in await cur.fetchall()]

    first = await client.get(f"{API}/categories", headers=h)
    assert first.status_code == 200
    names = [c["name"] for c in first.json()]
    assert "Legacy One" in names and "Legacy Two" in names and "legacy one" not in names
    assert await legacy_left(alice.id) == ["legacy one"]  # duplicate stays unclaimed, no error
    assert await legacy_left(bob.id) == ["Bob Legacy"]  # another user's legacy row untouched
    second = await client.get(f"{API}/categories", headers=h)
    assert [c["id"] for c in second.json()] == [c["id"] for c in first.json()]  # idempotent
    assert await legacy_left(alice.id) == ["legacy one"] and await legacy_left(bob.id) == ["Bob Legacy"]
