"use client";
import { useState, useEffect } from "react";

export function useLocalSession() {
  const [session, setSession] = useState<{ isAuthenticated: boolean; user: any | null }>({
    isAuthenticated: false,
    user: null,
  });
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    fetch("/api/local/session")
      .then((res) => {
        if (res.ok) return res.json();
        throw new Error();
      })
      .then((data) => setSession({ isAuthenticated: true, user: data.user }))
      .catch(() => setSession({ isAuthenticated: false, user: null }))
      .finally(() => setLoading(false));
  }, []);

  return { ...session, loading };
}
