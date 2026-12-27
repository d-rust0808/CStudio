"use client";

import React, { useCallback, useEffect, useState } from "react";
import { Film, Loader2, Square } from "lucide-react";
import { readError } from "./useStages";

const POLL_MS = 4000;

interface BotFilm {
  ready: boolean;
  running: boolean;
  busy_with: string | null;
  log: string[];
  error: string;
  film_url: string | null;
}

/** Makes the whole film from the script with the Telegram bot. What already exists is not made again. */
export function BotFilmBar({ apiBase, projectId, locked }: { apiBase: string; projectId: string; locked: boolean }) {
  const [film, setFilm] = useState<BotFilm | null>(null);
  const [error, setError] = useState("");
  const url = `${apiBase}/api/v1/bot-film/${projectId}`;

  const call = useCallback(
    async (path = "", method = "GET") => {
      try {
        const res = await fetch(`${url}${path}`, { method, cache: "no-store" });
        if (res.ok) setFilm((await res.json()) as BotFilm);
        else if (method === "POST") setError(await readError(res));
      } catch {
        if (method === "POST") setError("Không kết nối được máy chủ CStudio");
      }
    },
    [url]
  );

  useEffect(() => {
    setFilm(null);
    setError("");
    call();
  }, [call]);

  const running = film?.running ?? false;
  useEffect(() => {
    if (!running) return;
    const timer = setInterval(call, POLL_MS);
    return () => clearInterval(timer);
  }, [running, call]);

  if (!film?.ready) return null;
  return (
    <div className="stage-bar">
      <div className="stage-next">
        {running ? (
          <>
            <span className="stage-running">
              <Loader2 size={14} className="spin-icon" /> Bot đang làm: {film.log.at(-1) ?? "chuẩn bị"}
            </span>
            <button type="button" className="btn btn-sm btn-secondary" onClick={() => call("/stop", "POST")}>
              <Square size={12} /> Dừng
            </button>
          </>
        ) : (
          <button
            type="button"
            className="btn btn-secondary"
            disabled={locked || Boolean(film.busy_with)}
            onClick={() => {
              setError("");
              call("", "POST");
            }}
          >
            <Film size={14} /> {film.film_url ? "Làm phần còn thiếu và dựng lại bằng bot" : "Quay cả phim bằng bot Telegram"}
          </button>
        )}
        {film.busy_with && <span>Bot đang làm phim {film.busy_with}.</span>}
      </div>
      {(error || film.error) && <p className="stage-error">{error || film.error}</p>}
      {film.film_url && !running && <video src={`${apiBase}${film.film_url}`} preload="metadata" controls style={{ width: "100%" }} />}
    </div>
  );
}