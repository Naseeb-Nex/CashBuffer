import {
  GmailAuthorizeResult,
  GmailDisconnectResult,
  GmailStatus,
  IngressConfig,
  IngressRunsList,
  IngressStatus,
  IngressTriggerResult,
  UpdateIngressConfigInput,
} from "./ingress.model";

export interface IngressRepository {
  getConfig(provider?: string, token?: string): Promise<IngressConfig>;
  updateConfig(input: UpdateIngressConfigInput, token?: string): Promise<IngressConfig>;
  triggerSync(provider?: string, token?: string): Promise<IngressTriggerResult>;
  getStatus(provider?: string, token?: string): Promise<IngressStatus>;
  getIngressRuns(limit?: number, offset?: number, token?: string): Promise<IngressRunsList>;
  getGmailStatus(token?: string): Promise<GmailStatus>;
  authorizeGmail(token?: string): Promise<GmailAuthorizeResult>;
  disconnectGmail(token?: string): Promise<GmailDisconnectResult>;
}

