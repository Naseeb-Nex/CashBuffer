import test from "node:test";
import assert from "node:assert/strict";
import {
  toDomainIngressConfig,
  toDomainIngressRun,
  toDomainIngressRunsList,
  toDomainIngressStatus,
  toDomainIngressTriggerResult,
} from "./ingress.mapper.ts";

test("ingress.mapper: maps backend ingress config DTO to domain model", () => {
  const dto = {
    id: "cfg-1",
    household_id: "hh-100",
    user_id: "usr-200",
    provider: "gmail",
    is_enabled: true,
    interval_minutes: 30,
    last_run_at: "2026-11-17T10:00:00Z",
    next_run_at: "2026-11-17T10:30:00Z",
    status: "idle",
    last_error: null,
    created_at: "2026-11-01T00:00:00Z",
  };

  const domain = toDomainIngressConfig(dto);
  assert.equal(domain.id, "cfg-1");
  assert.equal(domain.householdId, "hh-100");
  assert.equal(domain.isEnabled, true);
  assert.equal(domain.intervalMinutes, 30);
  assert.equal(domain.lastRunAt, "2026-11-17T10:00:00Z");
});

test("ingress.mapper: maps ingress runs and status with last_run", () => {
  const runDto = {
    id: "run-1",
    household_id: "hh-100",
    trigger: "manual" as const,
    started_at: "2026-11-17T10:00:00Z",
    finished_at: "2026-11-17T10:00:05Z",
    status: "success" as const,
    emails_checked: 5,
    transactions_added: 2,
    unparsed_count: 0,
    error_kind: null,
    error_message: null,
  };

  const runDomain = toDomainIngressRun(runDto);
  assert.equal(runDomain.id, "run-1");
  assert.equal(runDomain.trigger, "manual");
  assert.equal(runDomain.transactionsAdded, 2);

  const listDto = {
    items: [runDto],
    total: 1,
    limit: 20,
    offset: 0,
  };
  const listDomain = toDomainIngressRunsList(listDto);
  assert.equal(listDomain.total, 1);
  assert.equal(listDomain.items.length, 1);
  assert.equal(listDomain.items[0].id, "run-1");

  const statusDto = {
    household_id: "hh-100",
    provider: "gmail",
    status: "idle",
    is_enabled: true,
    interval_minutes: 60,
    last_run_at: "2026-11-17T10:00:00Z",
    next_run_at: null,
    last_error: null,
    total_processed: 10,
    last_history_id: null,
    last_email_internal_date: null,
    checkpoint_updated_at: null,
    last_run: runDto,
  };
  const statusDomain = toDomainIngressStatus(statusDto);
  assert.ok(statusDomain.lastRun);
  assert.equal(statusDomain.lastRun?.id, "run-1");
});
