import test from "node:test";
import assert from "node:assert/strict";
import type {
  BackendGmailAuthorizeDto,
  BackendGmailDisconnectDto,
  BackendGmailStatusDto,
} from "./ingress.mapper.ts";
import {
  toBackendUpdateIngressPayload,
  toDomainGmailAuthorizeResult,
  toDomainGmailDisconnectResult,
  toDomainGmailStatus,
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

test("ingress.mapper: maps backend status and trigger result", () => {
  const statusDto = {
    household_id: "hh-100",
    provider: "gmail",
    status: "idle",
    is_enabled: true,
    interval_minutes: 60,
    last_run_at: null,
    next_run_at: null,
    last_error: null,
    total_processed: 120,
    last_history_id: "hist-1234",
    last_email_internal_date: null,
    checkpoint_updated_at: null,
  };
  const status = toDomainIngressStatus(statusDto);
  assert.equal(status.totalProcessed, 120);
  assert.equal(status.lastHistoryId, "hist-1234");

  const triggerDto = {
    message: "Sync triggered",
    next_run_at: "2026-11-17T11:00:00Z",
    status: "triggered",
    config: {
      id: "cfg-1",
      household_id: "hh-100",
      user_id: "usr-200",
      provider: "gmail",
      is_enabled: true,
      interval_minutes: 15,
      last_run_at: null,
      next_run_at: "2026-11-17T11:00:00Z",
      status: "running",
      last_error: null,
      created_at: null,
    },
  };
  const trigger = toDomainIngressTriggerResult(triggerDto);
  assert.equal(trigger.message, "Sync triggered");
  assert.equal(trigger.config.status, "running");
});

test("ingress.mapper: converts update inputs to snake_case payload", () => {
  const payload = toBackendUpdateIngressPayload({
    intervalMinutes: 15,
    isEnabled: false,
  });
  assert.equal(payload.interval_minutes, 15);
  assert.equal(payload.is_enabled, false);
  assert.equal(payload.provider, "gmail");
});

test("ingress.mapper: maps backend gmail status, authorize and disconnect dtos", () => {
  const connectedDto = {
    connected: true,
    status: "connected",
    account_email: "test@example.com",
    last_synced_at: "2026-11-20T00:00:00Z",
    interval_minutes: 60,
    is_enabled: true,
  };
  const connected = toDomainGmailStatus(connectedDto);
  assert.equal(connected.connected, true);
  assert.equal(connected.status, "connected");
  assert.equal(connected.accountEmail, "test@example.com");

  const reconnectDto = {
    connected: false,
    status: "needs_reconnect",
    account_email: "reconnect@example.com",
    last_synced_at: null,
    interval_minutes: 30,
    is_enabled: false,
  };
  const reconnect = toDomainGmailStatus(reconnectDto);
  assert.equal(reconnect.connected, false);
  assert.equal(reconnect.status, "needs_reconnect");
  assert.equal(reconnect.accountEmail, "reconnect@example.com");

  const notConnectedDto = {
    connected: false,
    status: "not_connected",
  };
  const notConnected = toDomainGmailStatus(notConnectedDto);
  assert.equal(notConnected.connected, false);
  assert.equal(notConnected.status, "not_connected");
  assert.equal(notConnected.accountEmail, null);

  const authDto = { authorization_url: "https://accounts.google.com/o/oauth2/v2/auth?param=1" };
  const auth = toDomainGmailAuthorizeResult(authDto);
  assert.equal(auth.authorizationUrl, "https://accounts.google.com/o/oauth2/v2/auth?param=1");

  const disconnectDto = { success: true, message: "Disconnected" };
  const disconnect = toDomainGmailDisconnectResult(disconnectDto);
  assert.equal(disconnect.success, true);
  assert.equal(disconnect.message, "Disconnected");
});



const runDto = {
  id: "r1",
  household_id: "h1",
  trigger: "manual" as const,
  started_at: "2026-12-02T10:00:00Z",
  finished_at: "2026-12-02T10:00:05Z",
  status: "failed" as const,
  emails_checked: 3,
  transactions_added: 1,
  unparsed_count: 2,
  error_kind: "rate_limit",
  error_message: "HttpError",
};

test("ingress.mapper: maps a run DTO to the domain model", () => {
  const run = toDomainIngressRun(runDto);
  assert.equal(run.householdId, "h1");
  assert.equal(run.trigger, "manual");
  assert.equal(run.emailsChecked, 3);
  assert.equal(run.transactionsAdded, 1);
  assert.equal(run.unparsedCount, 2);
  assert.equal(run.errorKind, "rate_limit");
  assert.equal(run.errorMessage, "HttpError");
});

test("ingress.mapper: maps a runs list and defaults missing counts", () => {
  const list = toDomainIngressRunsList({
    items: [{ ...runDto, error_kind: null, error_message: null }],
    total: 5,
    limit: 20,
    offset: 0,
  });
  assert.equal(list.total, 5);
  assert.equal(list.items.length, 1);
  assert.equal(list.items[0].errorKind, null);
  assert.deepEqual(toDomainIngressRunsList({ items: [], total: 0, limit: 20, offset: 0 }).items, []);
});

test("ingress.mapper: status lastRun is null when absent and mapped when present", () => {
  const base = {
    household_id: "h1", provider: "gmail", is_enabled: true, interval_minutes: 60,
    last_run_at: null, next_run_at: null, status: "idle", last_error: null,
    total_processed: 0, last_history_id: null, last_email_internal_date: null,
    checkpoint_updated_at: null,
  };
  assert.equal(toDomainIngressStatus(base as never).lastRun, null);
  assert.equal(toDomainIngressStatus({ ...base, last_run: runDto } as never).lastRun?.id, "r1");
});
