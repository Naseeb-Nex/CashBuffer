import { HttpClient, defaultHttpClient } from "@/shared/infrastructure/http-client";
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
} from "../../domain/ingress.model";
import { IngressRepository } from "../../domain/ingress.repository";
import {
  BackendAllowedSenderDto,
  BackendAllowedSendersListDto,
  BackendGmailAuthorizeDto,
  BackendGmailDisconnectDto,
  BackendGmailStatusDto,
  BackendIngressConfigDto,
  BackendIngressStatusDto,
  BackendIngressTriggerDto,
  toBackendAddAllowedSenderPayload,
  toBackendUpdateIngressPayload,
  toDomainAllowedSender,
  toDomainAllowedSendersResult,
  toDomainGmailAuthorizeResult,
  toDomainGmailDisconnectResult,
  toDomainGmailStatus,
  toDomainIngressConfig,
  toDomainIngressStatus,
  toDomainIngressTriggerResult,
} from "../mappers/ingress.mapper";

export class ApiIngressRepository implements IngressRepository {
  constructor(private readonly http: HttpClient = defaultHttpClient) {}

  async getConfig(provider: string = "gmail", token?: string): Promise<IngressConfig> {
    const data = await this.http.get<BackendIngressConfigDto>("/ingress/config", {
      params: { provider },
      token,
    });
    return toDomainIngressConfig(data);
  }

  async updateConfig(input: UpdateIngressConfigInput, token?: string): Promise<IngressConfig> {
    const payload = toBackendUpdateIngressPayload(input);
    const data = await this.http.patch<BackendIngressConfigDto>("/ingress/config", payload, {
      token,
    });
    return toDomainIngressConfig(data);
  }

  async triggerSync(provider: string = "gmail", token?: string): Promise<IngressTriggerResult> {
    const data = await this.http.post<BackendIngressTriggerDto>("/ingress/trigger", null, {
      params: { provider },
      token,
    });
    return toDomainIngressTriggerResult(data);
  }

  async getStatus(provider: string = "gmail", token?: string): Promise<IngressStatus> {
    const data = await this.http.get<BackendIngressStatusDto>("/ingress/status", {
      params: { provider },
      token,
    });
    return toDomainIngressStatus(data);
  }

  async getGmailStatus(token?: string): Promise<GmailStatus> {
    const data = await this.http.get<BackendGmailStatusDto>("/ingress/gmail/status", {
      token,
    });
    return toDomainGmailStatus(data);
  }

  async authorizeGmail(token?: string): Promise<GmailAuthorizeResult> {
    const data = await this.http.get<BackendGmailAuthorizeDto>("/ingress/gmail/authorize", {
      token,
    });
    return toDomainGmailAuthorizeResult(data);
  }

  async disconnectGmail(token?: string): Promise<GmailDisconnectResult> {
    const data = await this.http.post<BackendGmailDisconnectDto>("/ingress/gmail/disconnect", null, {
      token,
    });
    return toDomainGmailDisconnectResult(data);
  }

  async getAllowedSenders(token?: string): Promise<AllowedSendersResult> {
    const data = await this.http.get<BackendAllowedSendersListDto>("/ingress/allowed-senders", {
      token,
    });
    return toDomainAllowedSendersResult(data);
  }

  async addAllowedSender(input: AddAllowedSenderInput, token?: string): Promise<AllowedSender> {
    const payload = toBackendAddAllowedSenderPayload(input);
    const data = await this.http.post<BackendAllowedSenderDto>("/ingress/allowed-senders", payload, {
      token,
    });
    return toDomainAllowedSender(data);
  }

  async deleteAllowedSender(id: string, token?: string): Promise<void> {
    await this.http.delete(`/ingress/allowed-senders/${encodeURIComponent(id)}`, {
      token,
    });
  }
}

export const defaultIngressRepository = new ApiIngressRepository();

