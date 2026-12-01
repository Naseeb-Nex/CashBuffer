import type {
  GmailAuthorizeResult,
  GmailConnectionStatusType,
  GmailDisconnectResult,
  GmailStatus,
  IngressConfig,
  IngressIntervalMinutes,
  IngressStatus,
  IngressTriggerResult,
  UpdateIngressConfigInput,
} from "../../domain/ingress.model";

export interface BackendIngressConfigDto {
  id: string;
  household_id: string;
  user_id: string;
  provider: string;
  is_enabled: boolean;
  interval_minutes: number;
  last_run_at: string | null;
  next_run_at: string | null;
  status: string;
  last_error: string | null;
  created_at: string | null;
}

export interface BackendIngressStatusDto {
  household_id: string;
  provider: string;
  status: string;
  is_enabled: boolean;
  interval_minutes: number;
  last_run_at: string | null;
  next_run_at: string | null;
  last_error: string | null;
  total_processed: number;
  last_history_id: string | null;
  last_email_internal_date: number | null;
  checkpoint_updated_at: string | null;
}

export interface BackendIngressTriggerDto {
  message: string;
  next_run_at: string;
  status: string;
  config: BackendIngressConfigDto;
}

export interface BackendGmailStatusDto {
  connected: boolean;
  status: string;
  account_email?: string | null;
  last_synced_at?: string | null;
  interval_minutes?: number;
  is_enabled?: boolean;
}

export interface BackendGmailAuthorizeDto {
  authorization_url: string;
}

export interface BackendGmailDisconnectDto {
  success: boolean;
  message: string;
}

export function toDomainIngressConfig(dto: BackendIngressConfigDto): IngressConfig {
  return {
    id: dto.id,
    householdId: dto.household_id,
    userId: dto.user_id,
    provider: dto.provider,
    isEnabled: dto.is_enabled,
    intervalMinutes: dto.interval_minutes as IngressIntervalMinutes,
    lastRunAt: dto.last_run_at,
    nextRunAt: dto.next_run_at,
    status: dto.status,
    lastError: dto.last_error,
    createdAt: dto.created_at,
  };
}

export function toDomainIngressStatus(dto: BackendIngressStatusDto): IngressStatus {
  return {
    householdId: dto.household_id,
    provider: dto.provider,
    status: dto.status,
    isEnabled: dto.is_enabled,
    intervalMinutes: dto.interval_minutes,
    lastRunAt: dto.last_run_at,
    nextRunAt: dto.next_run_at,
    lastError: dto.last_error,
    totalProcessed: dto.total_processed,
    lastHistoryId: dto.last_history_id,
    lastEmailInternalDate: dto.last_email_internal_date,
    checkpointUpdatedAt: dto.checkpoint_updated_at,
  };
}

export function toDomainIngressTriggerResult(dto: BackendIngressTriggerDto): IngressTriggerResult {
  return {
    message: dto.message,
    nextRunAt: dto.next_run_at,
    status: dto.status,
    config: toDomainIngressConfig(dto.config),
  };
}

export function toDomainGmailStatus(dto: BackendGmailStatusDto): GmailStatus {
  let mappedStatus: GmailConnectionStatusType = "not_connected";
  if (dto.status === "connected") {
    mappedStatus = "connected";
  } else if (dto.status === "needs_reconnect") {
    mappedStatus = "needs_reconnect";
  }

  return {
    connected: Boolean(dto.connected),
    status: mappedStatus,
    accountEmail: dto.account_email ?? null,
    lastSyncedAt: dto.last_synced_at ?? null,
    intervalMinutes: typeof dto.interval_minutes === "number" ? dto.interval_minutes : 60,
    isEnabled: Boolean(dto.is_enabled),
  };
}

export function toDomainGmailAuthorizeResult(dto: BackendGmailAuthorizeDto): GmailAuthorizeResult {
  return {
    authorizationUrl: dto.authorization_url,
  };
}

export function toDomainGmailDisconnectResult(dto: BackendGmailDisconnectDto): GmailDisconnectResult {
  return {
    success: Boolean(dto.success),
    message: dto.message || "Gmail account disconnected",
  };
}

export function toBackendUpdateIngressPayload(input: UpdateIngressConfigInput): Record<string, unknown> {

  const payload: Record<string, unknown> = {
    provider: input.provider || "gmail",
  };
  if (input.intervalMinutes !== undefined) {
    payload.interval_minutes = input.intervalMinutes;
  }
  if (input.isEnabled !== undefined) {
    payload.is_enabled = input.isEnabled;
  }
  return payload;
}
