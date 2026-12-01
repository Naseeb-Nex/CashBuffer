"use client";

import { useCallback, useEffect, useState } from "react";
import {
  GmailStatus,
  IngressConfig,
  IngressRun,
  IngressStatus,
  UpdateIngressConfigInput,
} from "../../domain/ingress.model";
import { defaultIngressRepository } from "../api/ingress.api-repository";

export function useIngress(provider: string = "gmail") {
  const [config, setConfig] = useState<IngressConfig | null>(null);
  const [status, setStatus] = useState<IngressStatus | null>(null);
  const [gmailStatus, setGmailStatus] = useState<GmailStatus | null>(null);
  const [gmailConfigError, setGmailConfigError] = useState<unknown | null>(null);
  const [runs, setRuns] = useState<IngressRun[]>([]);
  const [totalRuns, setTotalRuns] = useState<number>(0);
  const [runsLoading, setRunsLoading] = useState<boolean>(true);
  const [loading, setLoading] = useState<boolean>(true);
  const [syncing, setSyncing] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const fetchRuns = useCallback(async (limit: number = 20, offset: number = 0) => {
    setRunsLoading(true);
    try {
      const data = await defaultIngressRepository.getIngressRuns(limit, offset);
      if (offset === 0) {
        setRuns(data.items);
      } else {
        setRuns((prev) => [...prev, ...data.items]);
      }
      setTotalRuns(data.total);
    } catch {
      // Ignore
    } finally {
      setRunsLoading(false);
    }
  }, []);

  const fetchData = useCallback(async () => {
    setLoading(true);
    setError(null);
    setGmailConfigError(null);
    try {
      const [cfg, stat, gStat] = await Promise.all([
        defaultIngressRepository.getConfig(provider),
        defaultIngressRepository.getStatus(provider),
        defaultIngressRepository.getGmailStatus().catch((err: unknown) => {
          setGmailConfigError(err);
          return null;
        }),
      ]);
      setConfig(cfg);
      setStatus(stat);
      setGmailStatus(gStat);
      fetchRuns();
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to load email settings");
    } finally {
      setLoading(false);
    }
  }, [provider, fetchRuns]);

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

  return {
    runs,
    totalRuns,
    runsLoading,
    fetchRuns,
    config,
    status,
    gmailStatus,
    gmailConfigError,
    loading,
    syncing,
    error,
    notice,
    refresh: fetchData,
    updateConfig,
    triggerSync,
    connectGmail,
    disconnectGmail,
  };
}


