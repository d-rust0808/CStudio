"use client";

import React, { useState } from "react";
import {
  Activity,
  Check,
  Copy,
  FileText,
  Film,
  Loader2,
  Play,
  Sliders,
  Terminal,
} from "lucide-react";
import type { DirectorEvent, ProjectSummary } from "@/types/studio";
import { StagePanel } from "./StagePanel";
import type { StageActions } from "./useStages";
import type { LibraryAsset, ReferenceSummary } from "@/types/tools";
import { useResource } from "./useTools";

interface ProductionWorkspaceProps {
  apiBase: string;
  selectedProject: ProjectSummary | null;
  conceptPrompt: string;
  episodeTitle: string;
  shotCount: number;
  isProducing: boolean;
  statusBanner: string;
  liveEvents: DirectorEvent[];
  stages: StageActions;
  staged: boolean;
  onChangeStaged: (v: boolean) => void;
  groupShots: boolean;
  onChangeGroupShots: (v: boolean) => void;
  libraryIds: number[];
  onChangeLibraryIds: (v: number[]) => void;
  referenceId: string;
  onChangeReferenceId: (v: string) => void;
  onChangeConcept: (v: string) => void;
  onChangeTitle: (v: string) => void;
  onChangeShotCount: (v: number) => void;
  onSubmitProduce: (e: React.FormEvent) => void;
}

export function ProductionWorkspace({
  apiBase,
  selectedProject,
  conceptPrompt,
  episodeTitle,
  shotCount,
  isProducing,
  statusBanner,
  liveEvents,
  stages,
  staged,
  onChangeStaged,
  groupShots,
  onChangeGroupShots,
  libraryIds,
  onChangeLibraryIds,
  referenceId,
  onChangeReferenceId,
  onChangeConcept,
  onChangeTitle,
  onChangeShotCount,
  onSubmitProduce,
}: ProductionWorkspaceProps) {
  const [fountainText, setFountainText] = useState<string>("");
  const [loadingFountain, setLoadingFountain] = useState(false);
  const [copiedFountain, setCopiedFountain] = useState(false);

  const library = useResource<{ assets: LibraryAsset[] }>(`${apiBase}/api/v1/library`).data?.assets ?? [];
  const references = (
    useResource<{ references: ReferenceSummary[] }>(`${apiBase}/api/v1/references`).data?.references ?? []
  ).filter((r) => r.status === "ready");
  const styleIds = library.filter((a) => a.kind === "style").map((a) => a.id);
  const styleId = libraryIds.find((id) => styleIds.includes(id)) ?? "";

  const estimatedMinutes = Math.max(1, Math.round((shotCount * 7.8) / 60));

  async function handleExportFountain() {
    if (!selectedProject || loadingFountain) return;
    setLoadingFountain(true);
    try {
      const res = await fetch(
        `${apiBase}/api/v1/projects/${selectedProject.project_id}/fountain`,
        { cache: "no-store" }
      );
      if (res.ok) {
        const data = await res.json();
        setFountainText(String(data.fountain_screenplay || ""));
      }
    } finally {
      setLoadingFountain(false);
    }
  }

  function handleCopyFountain() {
    if (!fountainText) return;
    navigator.clipboard.writeText(fountainText).catch(() => {});
    setCopiedFountain(true);
    setTimeout(() => setCopiedFountain(false), 1800);
  }

  return (
    <>
    <StagePanel apiBase={apiBase} stages={stages} />
    <div className="two-col-grid">
      {/* Director Brief Form */}
      <section className="surface-panel">
        <div className="panel-header">
          <div className="panel-heading">
            <Film size={15} strokeWidth={1.75} />
            <span>Khởi tạo dự án phim mới</span>
          </div>
          <span className="badge badge-info mono">
            ~{estimatedMinutes} phút · 16:9 · -14 LUFS
          </span>
        </div>
        <div className="panel-body">
          <form
            onSubmit={onSubmitProduce}
            style={{ display: "flex", flexDirection: "column", gap: "14px" }}
          >
            <div className="field-group">
              <label className="field-label" htmlFor="episode-title-input">
                <span>Tiêu đề tập phim</span>
              </label>
              <input
                id="episode-title-input"
                className="field-input"
                value={episodeTitle}
                onChange={(e) => onChangeTitle(e.target.value)}
                placeholder="Nhập tiêu đề phim mới..."
              />
            </div>

            <div className="field-group">
              <label className="field-label" htmlFor="concept-prompt-input">
                <span>Ý tưởng kịch bản &amp; Cú mở màn (Story Concept)</span>
              </label>
              <textarea
                id="concept-prompt-input"
                className="field-textarea"
                rows={8}
                value={conceptPrompt}
                onChange={(e) => onChangeConcept(e.target.value)}
                placeholder="Mô tả bối cảnh mở màn, nhân vật chính, xung đột cốt lõi và cao trào kết phim..."
              />
            </div>

            <div className="segmented-control" role="group" aria-label="Cách chạy">
              <button
                type="button"
                className={`seg-btn ${staged ? "active" : ""}`}
                aria-pressed={staged}
                onClick={() => onChangeStaged(true)}
              >
                Duyệt từng chặng
              </button>
              <button
                type="button"
                className={`seg-btn ${staged ? "" : "active"}`}
                aria-pressed={!staged}
                onClick={() => onChangeStaged(false)}
              >
                Chạy một mạch
              </button>
            </div>

            <label className="stage-filter">
              <input
                type="checkbox"
                checked={groupShots}
                onChange={(e) => onChangeGroupShots(e.target.checked)}
              />
              Quay chung 2–3 shot liền nhau trong một video (diễn liền mạch, ít lượt tạo hơn)
            </label>

            {library.some((a) => a.kind === "character") && (
              <fieldset className="field-group" style={{ border: 0, padding: 0, margin: 0 }}>
                <legend className="field-label">Nhân vật dùng lại từ kho</legend>
                {library
                  .filter((a) => a.kind === "character")
                  .map((a) => (
                    <label key={a.id} className="stage-filter">
                      <input
                        type="checkbox"
                        checked={libraryIds.includes(a.id)}
                        onChange={(e) =>
                          onChangeLibraryIds(
                            e.target.checked ? [...libraryIds, a.id] : libraryIds.filter((id) => id !== a.id)
                          )
                        }
                      />
                      {a.name}
                    </label>
                  ))}
              </fieldset>
            )}
            {styleIds.length > 0 && (
              <label className="field-group">
                <span className="field-label">Phong cách hình ảnh</span>
                <select
                  className="field-select"
                  value={styleId}
                  onChange={(e) =>
                    onChangeLibraryIds([
                      ...libraryIds.filter((id) => !styleIds.includes(id)),
                      ...(e.target.value ? [Number(e.target.value)] : []),
                    ])
                  }
                >
                  <option value="">Để AI tự chọn</option>
                  {library
                    .filter((a) => a.kind === "style")
                    .map((a) => (
                      <option key={a.id} value={a.id}>
                        {a.name}
                      </option>
                    ))}
                </select>
              </label>
            )}
            {references.length > 0 && (
              <label className="field-group">
                <span className="field-label">Theo nhịp của video mẫu</span>
                <select
                  className="field-select"
                  value={referenceId}
                  onChange={(e) => {
                    onChangeReferenceId(e.target.value);
                    const chosen = references.find((r) => r.id === e.target.value);
                    if (chosen) onChangeShotCount(chosen.shots);
                  }}
                >
                  <option value="">Không dùng</option>
                  {references.map((r) => (
                    <option key={r.id} value={r.id}>
                      {r.name} ({r.shots} shot)
                    </option>
                  ))}
                </select>
              </label>
            )}

            <div
              style={{
                display: "grid",
                gridTemplateColumns: "1fr auto",
                gap: "12px",
                alignItems: "end",
              }}
            >
              <div className="field-group">
                <label className="field-label" htmlFor="shot-count-input">
                  <span style={{ display: "inline-flex", alignItems: "center", gap: "6px" }}>
                    <Sliders size={12} strokeWidth={1.75} />
                    Số Continuity Shots
                  </span>
                  <span className="mono" style={{ color: "#fafafa" }}>
                    {shotCount} shots
                  </span>
                </label>
                <input
                  id="shot-count-input"
                  type="number"
                  min={1}
                  max={320}
                  className="field-input mono"
                  value={shotCount}
                  onChange={(e) => onChangeShotCount(Number(e.target.value))}
                />
              </div>

              <button
                type="submit"
                className="btn btn-accent"
                disabled={isProducing || !conceptPrompt.trim()}
                style={{ height: "38px", padding: "0 18px" }}
              >
                {isProducing ? (
                  <Loader2 size={14} className="spin-icon" strokeWidth={2} />
                ) : (
                  <Play size={14} fill="currentColor" strokeWidth={1.75} />
                )}
                <span>
                  {isProducing ? "Đang sản xuất phim..." : staged ? "Viết kịch bản" : "Chạy sản xuất toàn tập"}
                </span>
              </button>
            </div>
          </form>

          {statusBanner && (
            <div className="status-banner info">
              <div style={{ display: "flex", alignItems: "flex-start", gap: "8px" }}>
                <Activity size={15} strokeWidth={1.75} style={{ marginTop: "2px", flexShrink: 0 }} />
                <span>{statusBanner}</span>
              </div>
            </div>
          )}
        </div>
      </section>

      {/* Right Column: Live Event Stream + Fountain Screenplay Exporter */}
      <div style={{ display: "flex", flexDirection: "column", gap: "16px" }}>
        <section className="surface-panel">
          <div className="panel-header">
            <div className="panel-heading">
              <Terminal size={15} strokeWidth={1.75} />
              <span>Nhật ký dây chuyền thời gian thực</span>
            </div>
            <span className={`badge ${isProducing ? "badge-ok" : ""}`}>
              <span className={`status-dot ${isProducing ? "ok" : "warn"}`} />
              {isProducing ? "Đang phát sự kiện" : "Chế độ chờ"}
            </span>
          </div>
          <div className="panel-body">
            {liveEvents.length > 0 ? (
              <div className="code-terminal" style={{ maxHeight: "220px" }}>
                {liveEvents.map((ev, idx) => (
                  <div key={`${ev.timestamp}-${idx}`} style={{ marginBottom: "6px" }}>
                    <span style={{ color: "#71717a" }}>[{ev.timestamp?.slice(11, 19) || "--:--:--"}] </span>
                    <span style={{ color: "#f59e0b", fontWeight: 600 }}>{ev.type}</span>
                    <span style={{ color: "#e4e4e7" }}> — {ev.message}</span>
                  </div>
                ))}
              </div>
            ) : (
              <div className="empty-state" style={{ padding: "24px 16px" }}>
                <Terminal size={20} strokeWidth={1.5} />
                <span>
                  Chưa có phiên render nào đang chạy. Nhập ý tưởng kịch bản ở khung bên trái để bắt đầu.
                </span>
              </div>
            )}
          </div>
        </section>

        <section className="surface-panel">
          <div className="panel-header">
            <div className="panel-heading">
              <FileText size={15} strokeWidth={1.75} />
              <span>Xuất kịch bản chuẩn Fountain (.fountain)</span>
            </div>
            <div style={{ display: "flex", gap: "6px" }}>
              <button
                type="button"
                className="btn btn-sm btn-secondary"
                onClick={handleExportFountain}
                disabled={!selectedProject || loadingFountain}
              >
                <FileText size={13} strokeWidth={1.75} />
                <span>
                  {loadingFountain
                    ? "Đang trích xuất..."
                    : selectedProject
                      ? `Tải Fountain (${selectedProject.project_id})`
                      : "Chưa có tập phim"}
                </span>
              </button>
              {fountainText && (
                <button
                  type="button"
                  className="btn btn-sm btn-primary"
                  onClick={handleCopyFountain}
                >
                  {copiedFountain ? <Check size={13} /> : <Copy size={13} />}
                  <span>{copiedFountain ? "Đã chép" : "Chép"}</span>
                </button>
              )}
            </div>
          </div>
          {fountainText && (
            <div className="panel-body">
              <pre className="code-terminal" style={{ maxHeight: "240px" }}>
                {fountainText}
              </pre>
            </div>
          )}
        </section>
      </div>
    </div>
    </>
  );
}
