"use client";

import React, { useState } from "react";
import { BookmarkPlus, Check, Eye, Loader2, Pencil, RefreshCw, Square } from "lucide-react";
import {
  APPROVE_LABEL,
  STAGE_LABEL,
  type RerenderKind,
  type DeepCheck,
  type StageAsset,
  type StageOverview,
  type StageShot,
} from "@/types/stages";
import type { StageActions } from "./useStages";
import { BotFilmBar } from "./BotFilmBar";
import { useSender } from "./useTools";

/** Re-rendering spends Google Flow credits, so say what will be made again before doing it. */
export function confirmRerender(
  overview: StageOverview,
  kind: RerenderKind,
  ids: string[],
  label: string
): boolean {
  const uses = (shot: StageShot) =>
    kind === "script" ||
    (kind === "character" && shot.character_ids.some((id) => ids.includes(id))) ||
    (kind === "location" && ids.includes(shot.location_id)) ||
    (["keyframe", "shot"].includes(kind) && ids.includes(shot.shot_id));
  const affected = overview.shots.filter(uses);
  const videos = affected.filter((shot) => shot.video_url).length;
  const keyframes = kind === "shot" ? 0 : affected.filter((shot) => shot.keyframe_url).length;
  const lost = [keyframes && `${keyframes} khung hình`, videos && `${videos} video`].filter(Boolean);
  return window.confirm(
    `Làm lại ${label}?` +
      (lost.length ? `\nPhải làm lại theo: ${lost.join(", ")}.` : "") +
      "\nBản cũ được cất trong thư mục takes. Việc này tốn lượt tạo của Google Flow."
  );
}

/** Where the episode stands, and the one thing to do next. */
export function StageBar({ stages }: { stages: StageActions }) {
  const { overview, locked, error } = stages;
  if (!overview) return error ? <div className="status-banner">{error}</div> : null;
  const current = overview.stages.indexOf(overview.stage);
  const running = overview.status === "running";
  const busyElsewhere = !running && overview.busy_with;

  return (
    <div className="stage-bar">
      <ol className="stage-steps">
        {overview.stages.map((stage, index) => {
          const done = index < current || overview.status === "done";
          return (
            <li key={stage} className={done ? "done" : index === current ? "current" : ""}>
              {done ? <Check size={13} strokeWidth={2.5} /> : <span className="mono">{index + 1}</span>}
              {STAGE_LABEL[stage]}
            </li>
          );
        })}
      </ol>
      <div className="stage-next">
        {running && (
          <>
            <span className="stage-running">
              <Loader2 size={14} className="spin-icon" /> Đang làm: {STAGE_LABEL[overview.stage]}
            </span>
            <button type="button" className="btn btn-sm btn-secondary" onClick={stages.stop}>
              <Square size={12} /> Dừng
            </button>
          </>
        )}
        {overview.status === "awaiting" && (
          <button type="button" className="btn btn-accent" onClick={stages.approve} disabled={locked}>
            <Check size={14} strokeWidth={2.25} /> {APPROVE_LABEL[overview.stage]}
          </button>
        )}
        {overview.status === "failed" && (
          <button type="button" className="btn btn-accent" onClick={stages.resume} disabled={locked}>
            <RefreshCw size={14} /> Chạy tiếp
          </button>
        )}
        {busyElsewhere && <span>Đang chạy {overview.busy_with}, đợi xong mới thao tác được.</span>}
      </div>
      {(error || overview.error) && <p className="stage-error">{error || overview.error}</p>}
    </div>
  );
}

function DeepCheckResult({ check }: { check: DeepCheck }) {
  const problems = [
    check.motion_problem,
    check.last_word_cut_off && "Chữ cuối bị cắt mất",
    !check.lips_match && "Khẩu hình không khớp lời",
  ].filter(Boolean);
  return (
    <div>
      <p className={check.usable ? "" : "stage-error"}>AI xem kỹ: {check.verdict}</p>
      {problems.length > 0 && <p className="stage-error">{problems.join(". ")}</p>}
      {check.heard_words && <p>Nghe được: “{check.heard_words}”</p>}
      {(!check.watched_video || !check.heard_audio) && (
        <p>
          AI báo chưa {!check.watched_video && "xem được hình"}
          {!check.watched_video && !check.heard_audio && " và chưa "}
          {!check.heard_audio && "nghe được tiếng"}, phần đó bạn nên tự kiểm tra.
        </p>
      )}
    </div>
  );
}

const EDIT_FIELDS = [
  { name: "action", label: "Hành động" },
  { name: "dialogue", label: "Lời thoại (tiếng Anh)" },
  { name: "dialogue_vi", label: "Phụ đề tiếng Việt" },
  { name: "during", label: "Trong shot thay đổi thế nào" },
  { name: "end", label: "Kết thúc shot ra sao" },
] as const;

export function ShotCard({
  apiBase,
  shot,
  stages,
}: {
  apiBase: string;
  shot: StageShot;
  stages: StageActions;
}) {
  const { overview, locked } = stages;
  const [draft, setDraft] = useState<Record<string, string> | null>(null);
  const [checking, setChecking] = useState(false);
  // A built-in rule only fills in a generic phrase, which is not worth reading or editing.
  const written = shot.change_by !== "rule";
  const saved: Record<string, string> = {
    action: shot.action,
    dialogue: shot.dialogue,
    dialogue_vi: shot.dialogue_vi,
    during: written ? shot.during : "",
    end: written ? shot.end : "",
  };
  if (!overview) return null;
  const stageIndex = overview.stages.indexOf(overview.stage);
  const canRerender = (from: "keyframes" | "videos") => {
    const needed = overview.stages.indexOf(from);
    return stageIndex > needed || (stageIndex === needed && overview.status === "awaiting");
  };
  const again = (kind: "keyframe" | "shot", label: string) => {
    if (confirmRerender(overview, kind, [shot.shot_id], `${label} ${shot.shot_id}`)) {
      stages.rerender(kind, [shot.shot_id]);
    }
  };
  const save = async () => {
    if (!draft) return;
    const changed = Object.fromEntries(
      Object.entries(draft).filter(([name, text]) => text !== saved[name])
    );
    // The two change boxes describe one movement, so they are always sent together.
    if ("during" in changed || "end" in changed) {
      changed.during = draft.during;
      changed.end = draft.end;
    }
    if (!Object.keys(changed).length || (await stages.editShot(shot.shot_id, changed))) setDraft(null);
  };

  return (
    <article className="shot-card">
      {shot.video_url ? (
        <video
          key={shot.video_url}
          src={`${apiBase}${shot.video_url}`}
          poster={shot.keyframe_url ? `${apiBase}${shot.keyframe_url}` : undefined}
          preload={shot.keyframe_url ? "none" : "metadata"}
          controls
        />
      ) : shot.keyframe_url ? (
        <img src={`${apiBase}${shot.keyframe_url}`} alt={`Khung hình ${shot.shot_id}`} loading="lazy" />
      ) : null}
      <div className="shot-card-body">
        <div className="shot-card-head">
          <strong className="mono">{shot.shot_id}</strong>
          <span>{shot.characters.join(", ") || "Không có người"}</span>
          <span className="mono">{shot.duration_sec}s</span>
          {shot.filmed_with.length > 0 && (
            <span className="badge">Quay chung với {shot.filmed_with.join(", ")}</span>
          )}
          {typeof shot.review?.score === "number" && (
            <span className="badge" title={shot.review.notes}>AI chấm {shot.review.score}</span>
          )}
          {shot.keyframe_url && !shot.keyframe_checked && (
            <span className="badge badge-warn">Chưa qua kiểm tra</span>
          )}
        </div>
        {shot.flags.map((flag) => (
          <p key={flag} className="stage-error">{flag}</p>
        ))}
        {shot.issues.map((issue) => (
          <p key={issue.code + issue.message} className={issue.severity === "error" ? "stage-error" : ""}>
            {issue.message}
          </p>
        ))}
        {shot.deep_check && <DeepCheckResult check={shot.deep_check} />}
        {draft ? (
          <>
            {EDIT_FIELDS.map(({ name, label }) => (
              <label key={name} className="field-group">
                <span className="field-label">{label}</span>
                <textarea
                  className="field-textarea"
                  rows={2}
                  value={draft[name]}
                  onChange={(e) => setDraft({ ...draft, [name]: e.target.value })}
                />
              </label>
            ))}
            {shot.keyframe_url && <p>Sửa xong cần làm lại khung hình hoặc video thì mới thấy thay đổi.</p>}
            <div className="shot-card-actions">
              <button type="button" className="btn btn-sm btn-primary" onClick={save} disabled={locked}>
                Lưu
              </button>
              <button type="button" className="btn btn-sm btn-ghost" onClick={() => setDraft(null)}>
                Hủy
              </button>
            </div>
          </>
        ) : (
          <>
            {shot.dialogue && <p className="shot-line">“{shot.dialogue}”</p>}
            {shot.dialogue_vi && <p>{shot.dialogue_vi}</p>}
            <p>{shot.action}</p>
            {saved.during && (
              <p>
                {saved.during} → {saved.end}
              </p>
            )}
            <div className="shot-card-actions">
              <button
                type="button"
                className="btn btn-sm btn-secondary"
                disabled={locked}
                onClick={() => setDraft(saved)}
              >
                <Pencil size={12} /> Sửa
              </button>
              {canRerender("keyframes") && (
                <button
                  type="button"
                  className="btn btn-sm btn-secondary"
                  disabled={locked}
                  onClick={() => again("keyframe", "khung hình")}
                >
                  <RefreshCw size={12} /> Làm lại khung hình
                </button>
              )}
              {canRerender("videos") && (
                <button
                  type="button"
                  className="btn btn-sm btn-secondary"
                  disabled={locked}
                  onClick={() => again("shot", "video")}
                >
                  <RefreshCw size={12} /> Làm lại video
                </button>
              )}
              {canRerender("videos") && (
                <button
                  type="button"
                  className="btn btn-sm btn-secondary"
                  disabled={locked}
                  title="Cắt muộn hơn nửa giây từ video đã có, không tốn lượt tạo"
                  onClick={() => stages.extendTail(shot.shot_id)}
                >
                  Nới đuôi 0,5s
                </button>
              )}
              {shot.video_url && (
                <button
                  type="button"
                  className="btn btn-sm btn-secondary"
                  disabled={checking}
                  onClick={async () => {
                    setChecking(true);
                    await stages.deepCheck(shot.shot_id);
                    setChecking(false);
                  }}
                >
                  {checking ? <Loader2 size={12} className="spin-icon" /> : <Eye size={12} />} AI xem kỹ
                </button>
              )}
            </div>
          </>
        )}
        {shot.takes.length > 0 && (
          <details className="take-list">
            <summary>{shot.takes.length} take khác</summary>
            {shot.takes.map((take) => (
              <div key={take.take_id} className="take-row">
                {take.video_url && (
                  <video src={`${apiBase}${take.video_url}`} preload="metadata" controls />
                )}
                <div>
                  <span className="mono">{take.take_id.replace("_", " ")}</span>
                  {typeof take.content?.score === "number" && <span> · AI chấm {take.content.score}</span>}
                  {stageIndex >= overview.stages.indexOf("videos") && (
                    <button
                      type="button"
                      className="btn btn-sm btn-primary"
                      disabled={locked}
                      onClick={() => stages.selectTake(shot.shot_id, take.take_id)}
                    >
                      Dùng take này
                    </button>
                  )}
                </div>
              </div>
            ))}
          </details>
        )}
      </div>
    </article>
  );
}

function AssetCard({
  apiBase,
  asset,
  kind,
  stages,
}: {
  apiBase: string;
  asset: StageAsset;
  kind: "character" | "location";
  stages: StageActions;
}) {
  const overview = stages.overview;
  const { send, sending, error } = useSender(apiBase);
  const [saved, setSaved] = useState(false);
  if (!overview) return null;
  const image = asset.image_url;
  return (
    <article className="shot-card">
      {image && (
        <div className="asset-images">
          <img src={`${apiBase}${image}`} alt={asset.name} loading="lazy" />
          {asset.body_url && <img src={`${apiBase}${asset.body_url}`} alt={`${asset.name} toàn thân`} loading="lazy" />}
        </div>
      )}
      <div className="shot-card-body">
        <strong>{asset.name}</strong>
        <p>{asset.description}</p>
        {image && (
          <div className="shot-card-actions">
            <button
              type="button"
              className="btn btn-sm btn-secondary"
              disabled={stages.locked || (overview.stage === "assets" && overview.status !== "awaiting")}
              onClick={() => {
                if (confirmRerender(overview, kind, [asset.id], asset.name)) stages.rerender(kind, [asset.id]);
              }}
            >
              <RefreshCw size={12} /> Làm lại ảnh
            </button>
            {kind === "character" && asset.body_url && (
              <button
                type="button"
                className="btn btn-sm btn-secondary"
                disabled={sending || saved || stages.locked}
                onClick={async () => {
                  const body = { project_id: overview.project_id, kind: "character", character_id: asset.id };
                  if (await send("/library", body)) setSaved(true);
                }}
              >
                <BookmarkPlus size={12} /> {saved ? "Đã lưu vào kho" : "Lưu vào kho"}
              </button>
            )}
          </div>
        )}
        {error && <p className="stage-error">{error}</p>}
      </div>
    </article>
  );
}

/** Everything the current stage asks a person to look at. */
export function StagePanel({ apiBase, stages }: { apiBase: string; stages: StageActions }) {
  const { overview, locked } = stages;
  const [onlyFlagged, setOnlyFlagged] = useState(false);
  if (!overview) return null;
  const flagged = overview.shots.filter(
    (shot) =>
      shot.flags.length > 0 ||
      shot.issues.length > 0 ||
      shot.deep_check?.usable === false || (shot.keyframe_url && !shot.keyframe_checked)
  );
  const shots = onlyFlagged && flagged.length ? flagged : overview.shots;

  return (
    <section className="surface-panel">
      <div className="panel-header">
        <div className="panel-heading">
          <span>{overview.title}</span>
        </div>
        {overview.stage === "script" && overview.status === "awaiting" && (
          <button
            type="button"
            className="btn btn-sm btn-secondary"
            disabled={locked}
            onClick={() => {
              if (window.confirm("Viết lại toàn bộ kịch bản? Bản hiện tại được cất trong thư mục takes.")) {
                stages.rerender("script", []);
              }
            }}
          >
            <RefreshCw size={12} /> Viết lại kịch bản
          </button>
        )}
      </div>
      <div className="panel-body">
        <StageBar stages={stages} />
        {overview.shots.length > 0 && (
          <BotFilmBar apiBase={apiBase} projectId={overview.project_id} locked={locked} />
        )}
        {overview.logline && <p>{overview.logline}</p>}
        {overview.script_check.errors + overview.script_check.warnings > 0 && (
          <p className={overview.script_check.errors ? "stage-error" : ""}>
            Soát kịch bản: {overview.script_check.errors} lỗi, {overview.script_check.warnings} chỗ nên xem lại trên{" "}
            {overview.script_check.checked} shot.
          </p>
        )}
        {overview.characters.length > 0 && (
          <details open={overview.stage === "script" || overview.stage === "assets"}>
            <summary className="stage-section">
              Nhân vật ({overview.characters.length}) và bối cảnh ({overview.locations.length})
            </summary>
            <div className="shot-grid">
              {overview.characters.map((c) => (
                <AssetCard key={c.id} apiBase={apiBase} asset={c} kind="character" stages={stages} />
              ))}
              {overview.locations.map((l) => (
                <AssetCard key={l.id} apiBase={apiBase} asset={l} kind="location" stages={stages} />
              ))}
            </div>
          </details>
        )}
        {overview.shots.length > 0 && (
          <details open={overview.stage !== "assets"}>
            <summary className="stage-section">Shot ({overview.shots.length})</summary>
            {flagged.length > 0 && (
              <label className="stage-filter">
                <input
                  type="checkbox"
                  checked={onlyFlagged}
                  onChange={(e) => setOnlyFlagged(e.target.checked)}
                />
                Chỉ xem {flagged.length} shot cần chú ý
              </label>
            )}
            <div className="shot-grid">
              {shots.map((shot) => (
                <ShotCard key={shot.shot_id} apiBase={apiBase} shot={shot} stages={stages} />
              ))}
            </div>
          </details>
        )}
      </div>
    </section>
  );
}
