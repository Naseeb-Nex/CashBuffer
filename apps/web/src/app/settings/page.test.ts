import test from "node:test";
import assert from "node:assert/strict";
import { validateTransactionInput } from "../../features/transactions/domain/transaction.service.ts";
import { toBackendCreatePayload } from "../../features/transactions/infrastructure/mappers/transaction.mapper.ts";

test("settings direct-ingestion form rejects invalid input", () => {
  assert.equal(validateTransactionInput(Number.NaN, "Vendor"), "Amount must be a positive number");
  assert.equal(validateTransactionInput(12, "  "), "Vendor/Description is required");
});

test("settings direct-ingestion form builds successful create payload", () => {
  const vendorRaw = "E2E vendor";
  const amount = 12.5;
  assert.equal(validateTransactionInput(amount, vendorRaw), null);
  assert.deepEqual(toBackendCreatePayload({ amount, vendorRaw, isInflow: false, currency: "INR", autoCategorize: true }), {
    amount,
    vendor_raw: vendorRaw,
    is_inflow: false,
    currency: "INR",
    record_date: new Date().toISOString().slice(0, 10),
    category_id: null,
    auto_categorize: true,
  });
});
