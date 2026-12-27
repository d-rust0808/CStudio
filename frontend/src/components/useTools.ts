"use client";

import { useCallback, useEffect, useState } from "react";
import { readError } from "./useStages";

/** Read one endpoint, again whenever `reload` is called and every 3 s while `isBusy` says so. */
export function useResource<T>(url: string | null, isBusy?: (data: T) => boolean) {
  const [data, setData] = useState<T | null>(null);
  const reload = useCallback(async () => {
    if (!url) return;
    try {
      const res = await fetch(url, { cache: "no-store" });
      if (res.ok) setData((await res.json()) as T);
    } catch {
      // Tried again on the next action or poll.
    }
  }, [url]);
  useEffect(() => {
    setData(null);
    reload();
  }, [reload]);
  const busy = Boolean(data && isBusy?.(data));
  useEffect(() => {
    if (!busy) return;
    const timer = setInterval(reload, 3000);
    return () => clearInterval(timer);
  }, [busy, reload]);
  return { data, reload };
}

/** Send changes one at a time, keeping the last error message. */
export function useSender(apiBase: string) {
  const [error, setError] = useState("");
  const [sending, setSending] = useState(false);
  async function send<T>(path: string, body?: unknown, method = "POST"): Promise<T | null> {
    setSending(true);
    setError("");
    try {
      const upload = body instanceof FormData;
      const res = await fetch(`${apiBase}/api/v1${path}`, {
        method,
        headers: upload || body === undefined ? undefined : { "Content-Type": "application/json" },
        body: upload ? body : body === undefined ? undefined : JSON.stringify(body),
      });
      if (res.ok) return (await res.json()) as T;
      setError(await readError(res));
    } catch {
      setError("Không kết nối được máy chủ CStudio");
    } finally {
      setSending(false);
    }
    return null;
  }
  return { send, sending, error };
}