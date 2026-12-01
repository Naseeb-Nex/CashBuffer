import { HttpClient, defaultHttpClient } from "@/shared/infrastructure/http-client";
import {
  GmailAuthorizeResult,
  GmailDisconnectResult,
  GmailStatus,
  IngressConfig,
  IngressRunsList,
  IngressStatus,
  IngressTriggerResult,
  UpdateIngressConfigInput,
} from "../../domain/ingress.model";
import { IngressRepository } from "../../domain/ingress.repository";
import {
  BackendGmailAuthorizeDto,
  BackendGmailDisconnectDto,
  BackendGmailStatusDto,
  BackendIngressConfigDto,
  BackendIngressRunsListDto,
  BackendIngressStatusDto,
  BackendIngressTriggerDto,
  toBackendUpdateIngressPayload,
  toDomainGmailAuthorizeResult,
  toDomainGmailDisconnectResult,
  toDomainGmailStatus,
  toDomainIngressConfig,
  toDomainIngressRunsList,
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

  async getIngressRuns(limit: number = 20, offset: number = 0, token?: string): Promise<IngressRunsList> {
    const data = await this.http.get<BackendIngressRunsListDto>("/ingress/runs", {
      params: { limit, offset },
      token,
    });
    return toDomainIngressRunsList(data);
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
}

export const defaultIngressRepository = new ApiIngressRepository();

