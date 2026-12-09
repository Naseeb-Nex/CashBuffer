"use client";

import { useCallback, useEffect, useState } from "react";
import {
  AddAllowedSenderInput,
  AllowedSender,
  GmailStatus,
  IngressConfig,
  IngressStatus,
  ParserOption,
  UpdateIngressConfigInput,
} from "../../domain/ingress.model";
import { defaultIngressRepository } from "../api/ingress.api-repository";

export function useIngress(provider: string = "gmail") {
  const [config, setConfig] = useState<IngressConfig | null>(null);
  const [status, setStatus] = useState<IngressStatus | null>(null);
  const [gmailStatus, setGmailStatus] = useState<GmailStatus | null>(null);
  const [gmailConfigError, setGmailConfigError] = useState<unknown | null>(null);
  const [allowedSenders, setAllowedSenders] = useState<AllowedSender[]>([]);
  const [availableParsers, setAvailableParsers] = useState<ParserOption[]>([]);
  const [allowedSendersLoading, setAllowedSendersLoading] = useState<boolean>(true);
  const [allowedSendersError, setAllowedSendersError] = useState<string | null>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [syncing, setSyncing] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const fetchData = useCallback(async () => {
    setLoading(true);
    setAllowedSendersLoading(true);
    setError(null);
    setGmailConfigError(null);
    setAllowedSendersError(null);
    try {
      const [cfg, stat, gStat, allowlist] = await Promise.all([
        defaultIngressRepository.getConfig(provider),
        defaultIngressRepository.getStatus(provider),
        defaultIngressRepository.getGmailStatus().catch((err: unknown) => {
          setGmailConfigError(err);
          return null;
        }),
        defaultIngressRepository.getAllowedSenders().catch((err: unknown) => {
          setAllowedSendersError(err instanceof Error ? err.message : "Failed to load allowed senders");
          return null;
        }),
      ]);
      setConfig(cfg);
      setStatus(stat);
      setGmailStatus(gStat);
      if (allowlist) {
        setAllowedSenders(allowlist.items);
        setAvailableParsers(allowlist.parsers);
      }
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to load email settings");
    } finally {
      setLoading(false);
      setAllowedSendersLoading(false);
    }
  }, [provider]);

  useEffect(() => {
    fetchData();
  }, [fetchData]);


  const updateConfig = async (input: UpdateIngressConfigInput) => {
    setError(null);
    try {
      const updated = await defaultIngressRepository.updateConfig({
        ...input,
        provider,
      });
      setConfig(updated);
      setNotice("Email check settings updated successfully.");
      // Refresh status as well
      defaultIngressRepository.getStatus(provider).then(setStatus).catch(() => {});
      return updated;
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to update configuration");
      throw err;
    }
  };

  const triggerSync = async () => {
    setSyncing(true);
    setError(null);
    try {
      const result = await defaultIngressRepository.triggerSync(provider);
      setNotice(result.message || "Email check completed successfully.");
      setConfig(result.config);
      await fetchData();
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to check email");
    } finally {
      setSyncing(false);
    }
  };

  const connectGmail = async (): Promise<string> => {
    try {
      const res = await defaultIngressRepository.authorizeGmail();
      return res.authorizationUrl;
    } catch (err: unknown) {
      setGmailConfigError(err);
      throw err;
    }
  };


  const disconnectGmail = async (): Promise<void> => {
    await defaultIngressRepository.disconnectGmail();
    await fetchData();
  };

  const addAllowedSender = async (input: AddAllowedSenderInput): Promise<AllowedSender> => {
    setAllowedSendersError(null);
    try {
      const created = await defaultIngressRepository.addAllowedSender(input);
      setAllowedSenders((prev) => [...prev, created]);
      setNotice(`Added ${created.senderAddress} to allowed senders.`);
      return created;
    } catch (err: unknown) {
      const message = err instanceof Error ? err.message : "Failed to add allowed sender";
      setAllowedSendersError(message);
      throw err;
    }
  };

  const deleteAllowedSender = async (id: string): Promise<void> => {
    setAllowedSendersError(null);
    try {
      await defaultIngressRepository.deleteAllowedSender(id);
      setAllowedSenders((prev) => prev.filter((item) => item.id !== id));
      setNotice("Removed sender from allowlist.");
    } catch (err: unknown) {
      const message = err instanceof Error ? err.message : "Failed to remove allowed sender";
      setAllowedSendersError(message);
      throw err;
    }
  };

  return {
    config,
    status,
    gmailStatus,
    gmailConfigError,
    allowedSenders,
    availableParsers,
    allowedSendersLoading,
    allowedSendersError,
    loading,
    syncing,
    error,
    notice,
    refresh: fetchData,
    updateConfig,
    triggerSync,
    connectGmail,
    disconnectGmail,
    addAllowedSender,
    deleteAllowedSender,
  };
}


