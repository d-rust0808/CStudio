"use client";

import React, { useCallback, useEffect, useState } from "react";
import { Loader2, RotateCcw, Send, Sparkles, Square } from "lucide-react";
import type { DirectorOperation, DirectorView } from "@/types/tools";
import { confirmRerender } from "./StagePanel";
import { readError, type StageActions } from "./useStages";

const EXAMPLES = [
  "Soát lời thoại: câu nào sáo rỗng hoặc lặp ý thì viết lại cho tự nhiên.",
  "Đoạn mở đầu chưa đủ cuốn, làm 3 shot đầu căng hơn.",
  "Tìm chỗ hành động hoặc đồ vật không khớp giữa hai shot liền nhau và sửa lại.",
];

const STATUS: Record<DirectorOperation["status"], string> = {
  running: "Đang làm",
  done: "Xong",
  failed: "Lỗi",
  cancelled: "Đã dừng",
  interrupted: "Bị ngắt giữa chừng",
};

export function DirectorConsole({
  apiBase,
  projectId,
  stages,
}: {
  apiBase: string;
  projectId: string | null;
  stages: StageActions;
}) {
  const [view, setView] = useState<DirectorView | null>(null);
  const [text, setText] = useState("");
  const [error, setError] = useState("");
  const { overview, reload } = stages;

  const load = useCallback(async () => {
    if (!projectId) return;
    try {
      const res = await fetch(`${apiBase}/api/v1/director/${projectId}`, { cache: "no-store" });
      setView(res.ok ? ((await res.json()) as DirectorView) : null);
    } catch {
      // Tried again on the next poll or action.
    }
  }, [apiBase, projectId]);

  useEffect(() => {
    setView(null);
    setError("");
    load();
  }, [load]);

  const running = view?.operations.some((op) => op.status === "running") ?? false;
  useEffect(() => {
    if (!running) return;
    const timer = setInterval(load, 2500);
    return () => {
      clearInterval(timer);
      reload(); // the director may have changed the script
    };
  }, [running, load, reload]);

  async function call(path: string, body: Record<string, unknown> = {}): Promise<boolean> {
    setError("");
    try {
      const res = await fetch(`${apiBase}/api/v1/director/${path}`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ project_id: projectId, ...body }),
      });
      if (!res.ok) setError(await readError(res));
      await load();
      return res.ok;
    } catch {
      setError("Không kết nối được máy chủ CStudio");
      return false;
    }
  }

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    // The id makes a repeated request harmless.
    const id = `${Date.now()}-${Math.random().toString(36).slice(2, 10)}`;
    if (await call(running ? "steer" : "send", { directive: text.trim(), operation_id: id })) setText("");
  }

  if (!projectId || !overview) {
    return (
      <div className="empty-state">
        <Sparkles size={20} strokeWidth={1.5} />
        <span>Chọn hoặc tạo một tập phim đã có kịch bản để làm việc với đạo diễn AI.</span>
      </div>
    );
  }

  const undoable = view?.undo[0];
  return (
    <section className="surface-panel">
      <div className="panel-header">
        <div className="panel-heading">
          <Sparkles size={15} strokeWidth={1.75} />
          <span>{overview.title}</span>
        </div>
        {undoable && (
          <button
            type="button"
            className="btn btn-sm btn-secondary"
            disabled={stages.locked || running}
            onClick={async () => {
              if (await stages.undo()) load();
            }}
          >
            <RotateCcw size={12} /> Hoàn tác lần sửa {undoable.shot_id} ({undoable.author === "ai" ? "AI" : "bạn"})
          </button>
        )}
      </div>
      <div className="panel-body">
        {!view?.operations.length && (
          <div style={{ display: "flex", flexWrap: "wrap", gap: "6px" }}>
            {EXAMPLES.map((example) => (
              <button key={example} type="button" className="btn btn-sm btn-secondary" onClick={() => setText(example)}>
                {example}
              </button>
            ))}
          </div>
        )}
        {view?.operations.map((op) => (
          <article key={op.operation_id} className="shot-card">
            <div className="shot-card-body">
              <div className="shot-card-head">
                <strong style={{ whiteSpace: "pre-wrap" }}>{op.directive}</strong>
                <span className={`badge ${op.status === "done" ? "badge-ok" : op.status === "running" ? "" : "badge-warn"}`}>
                  {op.status === "running" && <Loader2 size={11} className="spin-icon" />} {STATUS[op.status]}
                </span>
              </div>
              {op.log.flatMap((step) => step.results).map((result, i) => (
                <p key={i} className={result.ok ? "" : "stage-error"}>
                  {result.ok ? `Đã sửa ${result.shot_id}` : `Không sửa được ${result.shot_id}: ${result.error}`}
                </p>
              ))}
              {op.reply && <p style={{ whiteSpace: "pre-wrap" }}>{op.reply}</p>}
              {op.error && <p className="stage-error">{op.error}</p>}
              {op.remake.map((item, i) => (
                <div key={i} className="shot-card-actions">
                  <button
                    type="button"
                    className="btn btn-sm btn-secondary"
                    disabled={stages.locked || running}
                    onClick={() => {
                      const what = `${item.kind === "shot" ? "video" : "khung hình"} ${item.shot_ids.join(", ")}`;
                      if (confirmRerender(overview, item.kind, item.shot_ids, what)) stages.rerender(item.kind, item.shot_ids);
                    }}
                  >
                    Làm lại {item.kind === "shot" ? "video" : "khung hình"} {item.shot_ids.join(", ")}
                  </button>
                  <span>{item.reason}</span>
                </div>
              ))}
              {(op.status === "interrupted" || op.status === "failed") && (
                <div className="shot-card-actions">
                  <button
                    type="button"
                    className="btn btn-sm btn-primary"
                    disabled={running}
                    onClick={() => call(`resume/${op.operation_id}`)}
                  >
                    Làm tiếp
                  </button>
                </div>
              )}
            </div>
          </article>
        ))}
        {(error || stages.error) && <p className="stage-error">{error || stages.error}</p>}
        <form onSubmit={submit} style={{ display: "flex", flexDirection: "column", gap: "10px" }}>
          <label className="field-group">
            <span className="field-label">{running ? "Bẻ lái lệnh đang chạy" : "Bảo đạo diễn sửa gì"}</span>
            <textarea
              className="field-textarea"
              rows={3}
              maxLength={4000}
              value={text}
              onChange={(e) => setText(e.target.value)}
              placeholder="Ví dụ: shot 12 để cô ấy im lặng, chỉ đặt tờ giấy xuống bàn"
            />
          </label>
          <div className="shot-card-actions" style={{ justifyContent: "flex-end" }}>
            {running && (
              <button type="button" className="btn btn-secondary" onClick={() => call("cancel")}>
                <Square size={12} /> Dừng
              </button>
            )}
            <button type="submit" className="btn btn-accent" disabled={text.trim().length < 3 || (stages.locked && !running)}>
              <Send size={14} /> {running ? "Bẻ lái" : "Gửi"}
            </button>
          </div>
        </form>
      </div>
    </section>
  );
}