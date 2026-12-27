"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import type { RerenderKind, StageOverview } from "@/types/stages";

const POLL_MS = 3000;

export interface StageActions {
  overview: StageOverview | null;
  /** True while anything is rendering or a request is in flight: every change is refused then. */
  locked: boolean;
  error: string;
  approve: () => void;
  resume: () => void;
  stop: () => void;
  rerender: (kind: RerenderKind, ids: string[]) => void;
  selectTake: (shotId: string, takeId: string) => void;
  editShot: (shotId: string, changes: Record<string, string>) => Promise<boolean>;
  undo: () => Promise<boolean>;
  extendTail: (shotId: string) => void;
  /** Takes minutes, so it does not lock the other buttons. */
  deepCheck: (shotId: string) => Promise<boolean>;
  reload: () => void;
}

export async function readError(res: Response): Promise<string> {
  const body = await res.json().catch(() => null);
  return typeof body?.detail === "string" ? body.detail : `Máy chủ báo lỗi ${res.status}`;
}

/** Follows one episode through its approval stages. `onFinished` runs when a stage stops running. */
export function useStages(
  apiBase: string,
  projectId: string | null,
  onFinished?: () => void
): StageActions {
  const [overview, setOverview] = useState<StageOverview | null>(null);
  const [error, setError] = useState("");
  const [sending, setSending] = useState(false);
  const wasRunning = useRef(false);
  const currentId = useRef(projectId);
  const finished = useRef(onFinished);
  finished.current = onFinished;

  const load = useCallback(async () => {
    if (!projectId) return;
    try {
      const res = await fetch(`${apiBase}/api/v1/staged/${projectId}`, { cache: "no-store" });
      const next = res.ok ? ((await res.json()) as StageOverview) : null;
      if (currentId.current !== projectId) return;
      setOverview(next);
      const running = next?.status === "running";
      if (wasRunning.current && !running) finished.current?.();
      wasRunning.current = running;
    } catch {
      // The backend is restarting; the next poll tries again.
    }
  }, [apiBase, projectId]);

  useEffect(() => {
    currentId.current = projectId;
    wasRunning.current = false;
    setOverview(null);
    setError("");
    load();
  }, [projectId, load]);

  const busy = Boolean(overview?.busy_with) || overview?.status === "running";
  useEffect(() => {
    if (!busy) return;
    const timer = setInterval(load, POLL_MS);
    return () => clearInterval(timer);
  }, [busy, load]);

  const send = useCallback(
    async (path: string, body?: unknown, method = "POST", lock = true): Promise<boolean> => {
      if (!projectId) return false;
      if (lock) setSending(true);
      setError("");
      try {
        const res = await fetch(`${apiBase}/api/v1/staged/${projectId}${path}`, {
          method,
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(body ?? {}),
        });
        if (!res.ok) setError(await readError(res));
        await load();
        return res.ok;
      } catch {
        setError("Không kết nối được máy chủ CStudio");
        return false;
      } finally {
        if (lock) setSending(false);
      }
    },
    [apiBase, projectId, load]
  );

  return {
    overview,
    locked: busy || sending,
    error,
    approve: () => void (overview && send("/approve", { stage: overview.stage })),
    resume: () => void send("/resume"),
    stop: () => void send("/stop"),
    rerender: (kind, ids) => void send("/rerender", { kind, ids }),
    selectTake: (shotId, takeId) => void send("/take", { shot_id: shotId, take_id: takeId }),
    editShot: (shotId, changes) => send(`/shots/${shotId}`, changes, "PATCH"),
    undo: () => send("/undo"),
    extendTail: (shotId) => void send(`/shots/${shotId}/extend-tail`),
    deepCheck: (shotId) => send(`/shots/${shotId}/deep-check`, undefined, "POST", false),
    reload: load,
  };
}
