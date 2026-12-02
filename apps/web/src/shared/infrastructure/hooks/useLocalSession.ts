"use client";
import { useState, useEffect } from "react";

export function useLocalSession(enabled = true, refreshKey?: string) {
  const [session, setSession] = useState<{ isAuthenticated: boolean; user: any | null }>({
    isAuthenticated: false,
    user: null,
  });
  const [loading, setLoading] = useState(enabled);

  useEffect(() => {
    if (!enabled) {
      setSession({ isAuthenticated: false, user: null });
      setLoading(false);
      return;
    }

    let cancelled = false;
    setLoading(true);
    fetch("/api/local/session")
      .then((res) => {
        if (res.ok) return res.json();
        throw new Error();
      })
      .then((data) => {
        if (!cancelled) setSession({ isAuthenticated: true, user: data.user });
      })
      .catch(() => {
        if (!cancelled) setSession({ isAuthenticated: false, user: null });
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, [enabled, refreshKey]);

  return { ...session, loading };
}
