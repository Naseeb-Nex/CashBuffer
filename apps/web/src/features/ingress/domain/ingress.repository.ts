import {
  AddAllowedSenderInput,
  AllowedSender,
  AllowedSendersResult,
  GmailAuthorizeResult,
  GmailDisconnectResult,
  GmailStatus,
  IngressConfig,
  IngressStatus,
  IngressTriggerResult,
  UpdateIngressConfigInput,
} from "./ingress.model";

export interface IngressRepository {
  getConfig(provider?: string, token?: string): Promise<IngressConfig>;
  updateConfig(input: UpdateIngressConfigInput, token?: string): Promise<IngressConfig>;
  triggerSync(provider?: string, token?: string): Promise<IngressTriggerResult>;
  getStatus(provider?: string, token?: string): Promise<IngressStatus>;
  getGmailStatus(token?: string): Promise<GmailStatus>;
  authorizeGmail(token?: string): Promise<GmailAuthorizeResult>;
  disconnectGmail(token?: string): Promise<GmailDisconnectResult>;
  getAllowedSenders(token?: string): Promise<AllowedSendersResult>;
  addAllowedSender(input: AddAllowedSenderInput, token?: string): Promise<AllowedSender>;
  deleteAllowedSender(id: string, token?: string): Promise<void>;
}

