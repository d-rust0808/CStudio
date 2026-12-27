"use client";

import React, { useState } from "react";
import {
  AlertTriangle,
  CheckCircle2,
  Film,
  Grid,
  HardDrive,
  RefreshCw,
  ScanEye,
  ShieldAlert,
  ShieldCheck,
  Subtitles,
  UserCheck,
} from "lucide-react";
import { stripEmoji, type MediaAuditResponse } from "@/types/studio";
import { confirmRerender, ShotCard, StageBar } from "./StagePanel";
import type { StageActions } from "./useStages";

interface ForensicsWorkspaceProps {
  apiBase: string;
  mediaAudit: MediaAuditResponse | null;
  selectedAuditProjectId: string;
  qcContactSheets: string[];
  isScanning: boolean;
  /** Stages of the audited episode, which can differ from the one in the screening room. */
  stages: StageActions;
  onSelectAuditProject: (projectId: string) => void;
  onTriggerScan: () => void;
}

export function ForensicsWorkspace({
  apiBase,
  mediaAudit,
  selectedAuditProjectId,
  qcContactSheets,
  isScanning,
  stages,
  onSelectAuditProject,
  onTriggerScan,
}: ForensicsWorkspaceProps) {
  const [openShotId, setOpenShotId] = useState<string | null>(null);
  const overview = stages.overview;
  const audit = mediaAudit?.audit;
  const episodes = mediaAudit?.episodes_on_disk || [];
  const anchorDefects = audit?.anchor_defects || [];
  const shotDefects = audit?.shot_defects || [];
  const subtitleDefects = audit?.subtitle_defects || [];
  const subDefectsCount = audit?.subtitle_defects_count ?? 0;
  const totalDefectsCaught =
    audit?.total_defects_count ??
    anchorDefects.length + shotDefects.length + subDefectsCount;
  const hasRealMedia =
    (audit?.anchors_audited ?? 0) + (audit?.shots_audited ?? 0) > 0;
  const isVerifiedZeroDefect = Boolean(
    audit && hasRealMedia && totalDefectsCaught === 0
  );
  const breakdownEntries = Object.entries(audit?.defect_breakdown_vi || {}).filter(
    ([, v]) => v > 0
  );

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: "18px" }}>
      {/* Clean Single-Row Action & Episode Selector Bar */}
      <div
        className="surface-panel"
        style={{
          padding: "14px 18px",
          flexDirection: "row",
          alignItems: "center",
          justifyContent: "space-between",
          flexWrap: "wrap",
          gap: "12px",
        }}
      >
        <div
          style={{
            display: "flex",
            alignItems: "center",
            gap: "10px",
            minWidth: 0,
            flexWrap: "wrap",
          }}
        >
          <div className="panel-heading" style={{ fontSize: "14px" }}>
            <ScanEye size={16} strokeWidth={1.75} />
            <span className="truncate">Kiểm định file trực tiếp trên ổ đĩa</span>
          </div>

          {!audit ? (
            <span className="badge badge-warn">
              <span className="status-dot warn" />
              {isScanning ? "Đang quét file trên ổ đĩa..." : "Chưa tải dữ liệu kiểm định"}
            </span>
          ) : totalDefectsCaught > 0 ? (
            <span className="badge badge-err">
              <ShieldAlert size={13} strokeWidth={1.75} />
              Phát hiện {totalDefectsCaught} lỗi trên file
            </span>
          ) : isVerifiedZeroDefect ? (
            <span className="badge badge-ok">
              <ShieldCheck size={13} strokeWidth={1.75} />
              0 lỗi trên toàn bộ file đã kiểm
            </span>
          ) : (
            <span className="badge badge-warn">
              <span className="status-dot warn" />
              Chưa có file media kết xuất cho tập này
            </span>
          )}
        </div>

        <div style={{ display: "flex", alignItems: "center", gap: "10px", flexWrap: "wrap" }}>
          {episodes.length > 0 && (
            <select
              aria-label="Chọn tập phim cần kiểm định"
              className="field-select"
              style={{ width: "auto", minWidth: "240px", padding: "6px 10px", fontSize: "12.5px" }}
              value={selectedAuditProjectId || audit?.active_project_id || ""}
              onChange={(e) => onSelectAuditProject(e.target.value)}
              disabled={isScanning}
            >
              {episodes.map((ep) => (
                <option key={ep.project_id} value={ep.project_id}>
                  {ep.project_id} ({ep.rendered_videos}/{ep.total_shots} video)
                </option>
              ))}
            </select>
          )}

          <button
            type="button"
            className="btn btn-primary btn-sm"
            onClick={onTriggerScan}
            disabled={isScanning}
          >
            <RefreshCw size={14} strokeWidth={1.75} className={isScanning ? "spin-icon" : ""} />
            <span>{isScanning ? "Đang quét ổ đĩa..." : "Quét lại ổ đĩa"}</span>
          </button>
        </div>
      </div>

      {overview && <StageBar stages={stages} />}

      {/* 4 Honest Real-Fact Disk KPI Cards (Zero fake scores / Zero fake R&D counts) */}
      <div className="kpi-grid-4">
        <div className={`kpi-card ${anchorDefects.length > 0 ? "err" : "ok"}`}>
          <div className="kpi-top">
            <span>Anchor nhân vật</span>
            <UserCheck size={15} strokeWidth={1.75} />
          </div>
          <div
            className="kpi-value"
            style={{ color: anchorDefects.length > 0 ? "#f87171" : "#10b981" }}
          >
            {audit ? `${audit.anchors_passed} / ${audit.anchors_audited}` : "--"}
          </div>
          <div className="kpi-sub">
            {audit
              ? anchorDefects.length > 0
                ? `${anchorDefects.length} file lỗi dáng, mặt hoặc trang phục`
                : "File ảnh nhân vật sạch trên đĩa"
              : "Chờ đọc thư mục master_anchors"}
          </div>
        </div>

        <div className={`kpi-card ${shotDefects.length > 0 ? "warn" : ""}`}>
          <div className="kpi-top">
            <span>Cảnh quay sạch</span>
            <ScanEye size={15} strokeWidth={1.75} />
          </div>
          <div
            className="kpi-value"
            style={{ color: shotDefects.length > 0 ? "#fbbf24" : "#38bdf8" }}
          >
            {audit ? `${audit.shots_passed} / ${audit.shots_audited}` : "--"}
          </div>
          <div className="kpi-sub">
            {audit
              ? `${audit.videos_audited} video · ${audit.keyframes_audited} keyframe đã kiểm`
              : "Kiểm tra thực tế bằng OpenCV/YuNet/SFace"}
          </div>
        </div>

        <div className={`kpi-card ${totalDefectsCaught > 0 ? "err" : "ok"}`}>
          <div className="kpi-top">
            <span>Lỗi phát hiện</span>
            <ShieldAlert size={15} strokeWidth={1.75} />
          </div>
          <div
            className="kpi-value"
            style={{ color: totalDefectsCaught > 0 ? "#ef4444" : "#10b981" }}
          >
            {audit ? totalDefectsCaught : "--"}
          </div>
          <div className="kpi-sub">
            {breakdownEntries.length > 0
              ? breakdownEntries
                  .slice(0, 2)
                  .map(([k, v]) => `${stripEmoji(k)}: ${v}`)
                  .join(" · ")
              : "Không phát hiện lệch mặt hoặc khung đen"}
          </div>
        </div>

        <div className={`kpi-card ${subDefectsCount > 0 ? "err" : ""}`}>
          <div className="kpi-top">
            <span>Phụ đề VN/EN</span>
            <Subtitles size={15} strokeWidth={1.75} />
          </div>
          <div
            className="kpi-value"
            style={{
              color:
                subDefectsCount > 0
                  ? "#ef4444"
                  : (audit?.subtitles_audited ?? 0) > 0
                    ? "#10b981"
                    : "#b6bfd2",
            }}
          >
            {audit
              ? subDefectsCount > 0
                ? `${subDefectsCount} lỗi`
                : `${audit.subtitles_audited} câu`
              : "--"}
          </div>
          <div className="kpi-sub">
            {audit
              ? audit.subtitles_audited > 0
                ? subDefectsCount === 0
                  ? `0 lỗi rò tiếng Anh (${audit.subtitle_source})`
                  : `${subDefectsCount} dòng cần rà lại (${audit.subtitle_source})`
                : "Tập chưa xuất file phụ đề song ngữ"
              : "Kiểm tra vietsub_bilingual.json / .srt"}
          </div>
        </div>
      </div>

      {/* Real Defect List on Disk OR Clean Banner */}
      {audit &&
        (totalDefectsCaught > 0 ? (
          <section
            className="surface-panel"
            style={{ borderColor: "var(--status-err-border)" }}
          >
            <div
              className="panel-header"
              style={{ background: "rgba(239, 68, 68, 0.08)" }}
            >
              <div className="panel-heading" style={{ color: "#fca5a5" }}>
                <AlertTriangle size={16} strokeWidth={1.75} />
                <span>
                  Danh sách lỗi phát hiện trên đĩa ({audit.active_project_id}) —{" "}
                  {totalDefectsCaught} mục
                </span>
              </div>
              <span className="mono" style={{ fontSize: "12px", color: "#fcd34d" }}>
                Video: {audit.videos_audited}/{audit.total_bible_shots} · Keyframe:{" "}
                {audit.keyframes_audited}
              </span>
            </div>
            <div className="panel-body">
              {breakdownEntries.length > 0 && (
                <div style={{ display: "flex", flexWrap: "wrap", gap: "8px" }}>
                  {breakdownEntries.map(([labelVi, cnt]) => (
                    <span key={labelVi} className="badge badge-err">
                      {stripEmoji(labelVi)}: {cnt}
                    </span>
                  ))}
                </div>
              )}
              <div
                style={{
                  display: "flex",
                  flexDirection: "column",
                  gap: "7px",
                  maxHeight: openShotId ? "80vh" : "300px",
                  overflowY: "auto",
                  paddingRight: "4px",
                }}
              >
                {anchorDefects.map((ad) => (
                  <div
                    key={ad.file}
                    style={{
                      padding: "9px 13px",
                      borderRadius: "7px",
                      background: "var(--surface-2)",
                      borderLeft: "3px solid #ef4444",
                      fontSize: "13px",
                      lineHeight: 1.5,
                    }}
                  >
                    <strong className="mono" style={{ color: "#fca5a5" }}>
                      [ANCHOR] {ad.file}
                    </strong>{" "}
                    — {stripEmoji(ad.summary_vi)}
                    {overview?.characters.some((c) => c.id === ad.character_id) && (
                      <button
                        type="button"
                        className="btn btn-sm btn-secondary defect-action"
                        disabled={stages.locked}
                        onClick={() => {
                          if (confirmRerender(overview, "character", [ad.character_id], ad.character_id)) {
                            stages.rerender("character", [ad.character_id]);
                          }
                        }}
                      >
                        Làm lại ảnh
                      </button>
                    )}
                  </div>
                ))}
                {shotDefects.map((sd) => {
                  const shot = overview?.shots.find((s) => s.shot_id === sd.shot_id);
                  const open = openShotId === sd.shot_id;
                  return (
                  <div
                    key={sd.shot_id}
                    style={{
                      padding: "9px 13px",
                      borderRadius: "7px",
                      background: "var(--surface-2)",
                      borderLeft: "3px solid #f59e0b",
                      fontSize: "13px",
                      lineHeight: 1.5,
                    }}
                  >
                    <strong className="mono" style={{ color: "#fcd34d" }}>
                      [SHOT {sd.shot_id}]
                    </strong>{" "}
                    {stripEmoji(sd.summary_vi)}
                    {shot && (
                      <button
                        type="button"
                        className="btn btn-sm btn-secondary defect-action"
                        aria-expanded={open}
                        onClick={() => setOpenShotId(open ? null : sd.shot_id)}
                      >
                        {open ? "Đóng" : "Xem, render lại, đổi take"}
                      </button>
                    )}
                    {shot && open && (
                      <div className="shot-focus">
                        <ShotCard apiBase={apiBase} shot={shot} stages={stages} />
                      </div>
                    )}
                  </div>
                  );
                })}
                {subtitleDefects.map((subd, idx) => (
                  <div
                    key={`${subd.shot_id}-${idx}`}
                    style={{
                      padding: "9px 13px",
                      borderRadius: "7px",
                      background: "var(--surface-2)",
                      borderLeft: "3px solid #38bdf8",
                      fontSize: "13px",
                      lineHeight: 1.5,
                    }}
                  >
                    <strong className="mono" style={{ color: "#7dd3fc" }}>
                      [SUBTITLE {subd.shot_id}]
                    </strong>{" "}
                    {stripEmoji(subd.summary_vi)}
                  </div>
                ))}
              </div>
            </div>
          </section>
        ) : isVerifiedZeroDefect ? (
          <div
            className="status-banner"
            style={{
              background: "var(--status-ok-bg)",
              borderColor: "var(--status-ok-border)",
              color: "#d1fae5",
            }}
          >
            <div style={{ display: "flex", alignItems: "center", gap: "10px" }}>
              <CheckCircle2 size={17} strokeWidth={1.75} color="#10b981" />
              <span>
                <strong>0 lỗi phát hiện ({audit.active_project_id}):</strong> Đã kiểm
                trực tiếp {audit.anchors_audited} file anchor, {audit.shots_audited} cảnh
                quay và {audit.subtitles_audited} câu phụ đề trên đĩa.
              </span>
            </div>
          </div>
        ) : null)}

      {/* Real Episode Disk File Inventory Table */}
      <section className="surface-panel">
        <div className="panel-header">
          <div className="panel-heading">
            <HardDrive size={15} strokeWidth={1.75} />
            <span>Tình trạng file kết xuất trên ổ đĩa ({episodes.length} tập)</span>
          </div>
        </div>
        {episodes.length > 0 ? (
          <div style={{ overflowX: "auto" }}>
            <table className="data-table">
              <thead>
                <tr>
                  <th style={{ width: "36%" }}>Mã dự án</th>
                  <th style={{ width: "22%" }}>Video đã render</th>
                  <th style={{ width: "18%" }}>Shot đã đóng Seal</th>
                  <th style={{ width: "24%" }}>File Master MP4</th>
                </tr>
              </thead>
              <tbody>
                {episodes.map((ep) => {
                  const pct = ep.master_exported
                    ? 100
                    : ep.total_shots > 0
                      ? Math.min(100, Math.round((ep.rendered_videos / ep.total_shots) * 100))
                      : 0;
                  const isActive = ep.project_id === audit?.active_project_id;
                  return (
                    <tr
                      key={ep.project_id}
                      style={{
                        cursor: "pointer",
                        background: isActive ? "rgba(56, 189, 248, 0.06)" : undefined,
                      }}
                      onClick={() => onSelectAuditProject(ep.project_id)}
                    >
                      <td>
                        <div style={{ display: "flex", flexDirection: "column", gap: "3px" }}>
                          <span
                            className="mono"
                            style={{ color: "#f3f5f8", fontWeight: 600, fontSize: "12.5px" }}
                          >
                            {ep.project_id}
                          </span>
                          <span style={{ fontSize: "12px", color: "#8c97ae" }}>
                            {ep.title}
                          </span>
                        </div>
                      </td>
                      <td>
                        <div style={{ display: "flex", flexDirection: "column", gap: "6px" }}>
                          <span className="mono" style={{ color: "#f3f5f8", fontSize: "12.5px" }}>
                            {ep.master_exported && ep.rendered_videos === 0
                              ? `${ep.total_shots} / ${ep.total_shots} (đã gộp Master)`
                              : `${ep.rendered_videos} / ${ep.total_shots} shot`}
                          </span>
                          <div className="progress-track">
                            <div
                              className={`progress-fill ${ep.master_exported ? "done" : ""}`}
                              style={{ width: `${pct}%` }}
                            />
                          </div>
                        </div>
                      </td>
                      <td className="mono" style={{ color: "#d6dce8" }}>
                        {ep.master_exported && ep.sealed_shots === 0
                          ? "Đã đóng gói"
                          : `${ep.sealed_shots} / ${ep.total_shots}`}
                      </td>
                      <td>
                        {ep.master_exported ? (
                          <span className="badge badge-ok mono">
                            <Film size={12} strokeWidth={1.75} />
                            Đã xuất · {ep.master_size_mb} MB
                          </span>
                        ) : (
                          <span className="badge badge-warn">Chưa xuất Master</span>
                        )}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        ) : (
          <div className="empty-state" style={{ padding: "36px 24px" }}>
            <HardDrive size={24} strokeWidth={1.5} />
            <div style={{ fontSize: "14px", fontWeight: 600, color: "#f3f5f8" }}>
              Thư mục dự án đang trống sạch
            </div>
            <span style={{ fontSize: "13px" }}>
              Chưa có tập phim nào trong workspace_projects. Hãy sang mục Sản xuất phim để khởi tạo tập đầu tiên.
            </span>
          </div>
        )}
      </section>

      {/* QC Contact Sheets Gallery */}
      {qcContactSheets.length > 0 && (
        <section className="surface-panel">
          <div className="panel-header">
            <div className="panel-heading">
              <Grid size={15} strokeWidth={1.75} />
              <span>Bảng ảnh kiểm định khung hình (QC Contact Sheets · {qcContactSheets.length})</span>
            </div>
          </div>
          <div className="panel-body">
            <div
              style={{
                display: "grid",
                gridTemplateColumns: "repeat(auto-fill, minmax(260px, 1fr))",
                gap: "12px",
              }}
            >
              {qcContactSheets.map((url) => (
                <a
                  key={url}
                  href={`${apiBase}${url}`}
                  target="_blank"
                  rel="noreferrer"
                  style={{
                    display: "block",
                    borderRadius: "8px",
                    overflow: "hidden",
                    border: "1px solid var(--border-subtle)",
                    background: "#07090d",
                  }}
                >
                  <img
                    src={`${apiBase}${url}`}
                    alt="QC Contact Sheet"
                    style={{ width: "100%", display: "block" }}
                  />
                </a>
              ))}
            </div>
          </div>
        </section>
      )}
    </div>
  );
}
