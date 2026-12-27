"use client";

import React, { useState } from "react";
import { Copy, Film, Globe, Image as ImageIcon, Loader2, Plus, Scissors, Square } from "lucide-react";
import { useResource, useSender } from "./useTools";

interface EpisodeSummary {
  id: string;
  title: string;
  country: string;
  topic: string;
  film_url: string | null;
  running: boolean;
}

interface Episode extends EpisodeSummary {
  errors: string[];
  advice: string[];
  sources: string[];
  about: string;
  folder: string;
  busy_with: string | null;
  step: string;
  log: string[];
  error: string;
  tips: {
    id: string;
    narration: string;
    narration_vi: string;
    frame_url: string | null;
    clip_url: string | null;
    needs_clip: boolean;
  }[];
}

const DOING: Record<string, string> = {
  frames: "Bot đang vẽ ảnh khung đầu",
  clips: "Bot đang quay",
  cut: "Đang thu giọng và dựng",
};

/** The channel's episodes: watch the film, see every scene, and run each step of making it. */
export function TipWorkspace({ apiBase }: { apiBase: string }) {
  const [picked, setPicked] = useState<string | null>(null);
  const [country, setCountry] = useState("");
  const [topic, setTopic] = useState("");
  const [copied, setCopied] = useState(false);
  const { send, sending, error } = useSender(apiBase);
  const list = useResource<{ episodes: EpisodeSummary[] }>(`${apiBase}/api/v1/tips`);
  const openId = picked ?? list.data?.episodes[0]?.id ?? null;
  const { data: episode, reload } = useResource<Episode>(
    openId ? `${apiBase}/api/v1/tips/${openId}` : null,
    (e) => e.running
  );

  async function run(step: string) {
    await send(`/tips/${openId}/${step}`);
    reload();
  }

  const scenes = episode?.tips.filter((t) => t.needs_clip) ?? [];
  const frames = scenes.filter((t) => t.frame_url).length;
  const clips = scenes.filter((t) => t.clip_url).length;
  const locked = sending || !episode || episode.running || Boolean(episode.busy_with) || episode.errors.length > 0;
  const order = episode ? `Đọc file AGENTS.md rồi làm tập ${episode.id} (nước ${episode.country}, chủ đề ${episode.topic}).` : "";

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: "18px" }}>
      <section className="surface-panel">
        <div className="panel-header">
          <div className="panel-heading">
            <Globe size={16} strokeWidth={1.75} />
            <span>Các tập của kênh ({list.data?.episodes.length ?? 0})</span>
          </div>
          <form
            style={{ display: "flex", gap: "8px" }}
            onSubmit={async (e) => {
              e.preventDefault();
              const created = await send<Episode>("/tips", { country, topic });
              if (!created) return;
              setTopic("");
              setPicked(created.id);
              list.reload();
            }}
          >
            <input
              className="field-input"
              style={{ width: "170px" }}
              placeholder="Tên nước, ví dụ Peru"
              aria-label="Tên nước của tập mới"
              value={country}
              onChange={(e) => setCountry(e.target.value)}
            />
            <input
              className="field-input"
              style={{ width: "240px" }}
              placeholder="Chủ đề, ví dụ mẹo nhà bếp"
              aria-label="Chủ đề của tập mới"
              value={topic}
              onChange={(e) => setTopic(e.target.value)}
            />
            <button type="submit" className="btn btn-accent btn-sm" disabled={sending || country.trim().length < 2 || topic.trim().length < 3}>
              <Plus size={14} /> Tạo tập
            </button>
          </form>
        </div>
        <div className="panel-body">
          {[...new Set(list.data?.episodes.map((e) => e.country || "Nhiều nước"))].map((place) => (
            <div key={place} className="shot-card-actions" style={{ marginBottom: "8px", alignItems: "center" }}>
              <strong style={{ minWidth: "96px" }}>{place}</strong>
              {list.data?.episodes
                .filter((e) => (e.country || "Nhiều nước") === place)
                .map((e) => (
                  <button
                    key={e.id}
                    type="button"
                    className={`btn btn-sm ${e.id === openId ? "btn-primary" : "btn-secondary"}`}
                    onClick={() => setPicked(e.id)}
                  >
                    {e.film_url ? <Film size={12} /> : null} {e.topic || e.id.replaceAll("_", " ")}
                  </button>
                ))}
            </div>
          ))}
          {error && <p className="stage-error">{error}</p>}
        </div>
      </section>

      {episode && (
        <section className="surface-panel">
          <div className="panel-header">
            <div className="panel-heading">
              <span>{episode.title}</span>
            </div>
          </div>
          <div className="panel-body">
            {episode.film_url ? (
              <video
                key={episode.film_url}
                src={`${apiBase}${episode.film_url}`}
                controls
                preload="metadata"
                style={{ width: "100%", maxHeight: "62vh", background: "#000", borderRadius: "8px" }}
              />
            ) : (
              <p>Tập này chưa có video.</p>
            )}

            <div className="shot-card-actions" style={{ marginTop: "12px" }}>
              <button type="button" className="btn btn-secondary btn-sm" disabled={locked || frames === scenes.length} onClick={() => run("frames")}>
                <ImageIcon size={13} /> 1. Vẽ ảnh ({frames}/{scenes.length})
              </button>
              <button type="button" className="btn btn-secondary btn-sm" disabled={locked || clips === scenes.length} onClick={() => run("clips")}>
                <Film size={13} /> 2. Quay ({clips}/{scenes.length})
              </button>
              <button type="button" className="btn btn-accent btn-sm" disabled={locked || clips < scenes.length} onClick={() => run("cut")}>
                <Scissors size={13} /> 3. {episode.film_url ? "Dựng lại" : "Dựng phim"}
              </button>
              {episode.running && (
                <button type="button" className="btn btn-secondary btn-sm" disabled={sending} onClick={() => run("stop")}>
                  <Square size={12} /> Dừng
                </button>
              )}
            </div>

            {episode.running && (
              <p className="stage-running">
                <Loader2 size={14} className="spin-icon" /> {DOING[episode.step]}. {episode.log.at(-1)}
              </p>
            )}
            {episode.busy_with && <p>Đang làm tập {episode.busy_with}, đợi xong mới làm được tập này.</p>}
            {episode.error && !episode.running && <p className="stage-error">{episode.error}</p>}
            {episode.errors.length > 0 && (
              <>
                <p className="stage-error">Chưa làm được: {episode.errors.join("; ")}.</p>
                <p>
                  Nhờ AI viết: mở Gemini, Grok hoặc Claude ở thư mục dự án rồi dán câu này: <strong>{order}</strong>{" "}
                  <button
                    type="button"
                    className="btn btn-secondary btn-sm"
                    onClick={() => {
                      navigator.clipboard.writeText(order).then(() => setCopied(true), () => {});
                      setTimeout(() => setCopied(false), 1800);
                    }}
                  >
                    <Copy size={12} /> {copied ? "Đã chép" : "Chép câu lệnh"}
                  </button>
                </p>
              </>
            )}
            {episode.advice.length > 0 && <p>Nên sửa: {episode.advice.join("; ")}.</p>}
          </div>
        </section>
      )}

      {episode && (
        <section className="surface-panel">
          <div className="panel-header">
            <div className="panel-heading">
              <span>Lời kể và cảnh quay</span>
            </div>
          </div>
          <div className="panel-body">
            <div className="shot-grid">
              {episode.tips.map((tip, n) => (
                <article key={tip.id} className="shot-card">
                  {tip.clip_url ? (
                    <video
                      key={tip.clip_url}
                      src={`${apiBase}${tip.clip_url}`}
                      poster={tip.frame_url ? `${apiBase}${tip.frame_url}` : undefined}
                      preload={tip.frame_url ? "none" : "metadata"}
                      controls
                      muted
                    />
                  ) : tip.frame_url ? (
                    <img src={`${apiBase}${tip.frame_url}`} alt={`Ảnh khung đầu ${tip.id}`} style={{ width: "100%" }} />
                  ) : null}
                  <div className="shot-card-body">
                    <div className="shot-card-head">
                      <strong className="mono">
                        {n + 1}. {tip.id}
                      </strong>
                    </div>
                    <p>{tip.narration_vi}</p>
                    <p style={{ opacity: 0.65 }}>{tip.narration}</p>
                  </div>
                </article>
              ))}
            </div>
            {episode.about && (
              <details style={{ marginTop: "14px" }}>
                <summary>Mô tả để dán vào YouTube</summary>
                <pre style={{ whiteSpace: "pre-wrap", overflowWrap: "anywhere" }}>{episode.about}</pre>
              </details>
            )}
            <p className="mono" style={{ marginTop: "12px", opacity: 0.65 }}>
              {episode.folder}
            </p>
          </div>
        </section>
      )}
    </div>
  );
}