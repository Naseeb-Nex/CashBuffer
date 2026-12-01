export interface IngressRun {
  id: string;
  householdId: string;
  trigger: "scheduled" | "manual";
  startedAt: string;
  finishedAt: string | null;
  status: "success" | "partial" | "failed";
  emailsChecked: number;
  transactionsAdded: number;
  unparsedCount: number;
  errorKind: string | null;
  errorMessage: string | null;
}

export interface IngressRunsList {
  items: IngressRun[];
  total: number;
  limit: number;
  offset: number;
}

export type IngressIntervalMinutes = 15 | 30 | 60 | 360 | 1440;

export interface IngressConfig {
  id: string;
  householdId: string;
  userId: string;
  provider: string;
  isEnabled: boolean;
  intervalMinutes: IngressIntervalMinutes;
  lastRunAt: string | null;
  nextRunAt: string | null;
  status: "idle" | "running" | "error" | string;
  lastError: string | null;
  createdAt: string | null;
}

export interface IngressStatus {
  householdId: string;
  provider: string;
  status: "idle" | "running" | "error" | string;
  isEnabled: boolean;
  intervalMinutes: number;
  lastRunAt: string | null;
  nextRunAt: string | null;
  lastError: string | null;
  totalProcessed: number;
  lastHistoryId: string | null;
  lastEmailInternalDate: number | null;
  checkpointUpdatedAt: string | null;
  lastRun?: IngressRun | null;
}

export interface UpdateIngressConfigInput {
  intervalMinutes?: IngressIntervalMinutes;
  isEnabled?: boolean;
  provider?: string;
}

export interface IngressTriggerResult {
  message: string;
  nextRunAt: string;
  status: string;
  config: IngressConfig;
}

export type GmailConnectionStatusType = "not_connected" | "connected" | "needs_reconnect";

export interface GmailStatus {
  connected: boolean;
  status: GmailConnectionStatusType;
  accountEmail: string | null;
  lastSyncedAt: string | null;
  intervalMinutes: number;
  isEnabled: boolean;
}

export interface GmailAuthorizeResult {
  authorizationUrl: string;
}

export interface GmailDisconnectResult {
  success: boolean;
  message: string;
}

