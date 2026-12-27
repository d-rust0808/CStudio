"use client";

import React, { useState } from "react";
import { Loader2, RefreshCw, Trash2, Upload } from "lucide-react";
import type { ProjectSummary } from "@/types/studio";
import type {
  AudioStory,
  AudioStorySummary,
  LibraryAsset,
  ProviderStatus,
  ReferenceDetail,
  ReferenceSummary,
} from "@/types/tools";
import { useResource, useSender } from "./useTools";

const MOVEMENTS: Record<string, string> = {
  static: "Đứng yên",
  push_in: "Đẩy vào",
  pull_out: "Kéo ra",
  pan: "Lia ngang",
  tilt: "Lia dọc",
  tracking: "Đi theo",
  handheld: "Cầm tay",
};

function Panel({ title, action, children }: { title: string; action?: React.ReactNode; children: React.ReactNode }) {
  return (
    <section className="surface-panel">
      <div className="panel-header">
        <div className="panel-heading">
          <span>{title}</span>
        </div>
        {action}
      </div>
      <div className="panel-body">{children}</div>
    </section>
  );
}

function UploadButton({
  label,
  accept,
  busy,
  onFile,
}: {
  label: string;
  accept: string;
  busy: boolean;
  onFile: (body: FormData) => void;
}) {
  return (
    <label className="btn btn-sm btn-primary" aria-disabled={busy}>
      {busy ? <Loader2 size={12} className="spin-icon" /> : <Upload size={12} />} {label}
      <input
        type="file"
        accept={accept}
        disabled={busy}
        style={{ position: "absolute", width: 1, height: 1, opacity: 0 }}
        onChange={(e) => {
          const file = e.target.files?.[0];
          e.target.value = "";
          if (!file) return;
          const body = new FormData();
          body.append("file", file);
          onFile(body);
        }}
      />
    </label>
  );
}

function AudioStories({ apiBase }: { apiBase: string }) {
  const [openId, setOpenId] = useState<string | null>(null);
  const { send, sending, error } = useSender(apiBase);
  const list = useResource<{ stories: AudioStorySummary[] }>(`${apiBase}/api/v1/audio-stories`);
  const working = (s: AudioStorySummary) => s.status === "preparing" || s.status === "rendering";
  const { data: story, reload } = useResource<AudioStory>(
    openId ? `${apiBase}/api/v1/audio-stories/${openId}` : null,
    working
  );
  return (
    <Panel
      title="Ghép truyện audio từ shot có sẵn"
      action={
        <UploadButton
          label="Nạp file đọc truyện"
          accept=".mp3,.wav,.m4a,.aac,.flac,.ogg"
          busy={sending}
          onFile={async (body) => {
            const created = await send<AudioStory>("/audio-stories", body);
            if (created) setOpenId(created.id);
            list.reload();
          }}
        />
      }
    >
      <p>Không tạo ảnh hay video mới. AI nghe lời đọc rồi chọn cảnh hợp nhất trong các shot đã quay xong.</p>
      {error && <p className="stage-error">{error}</p>}
      <div className="shot-card-actions">
        {list.data?.stories.map((s) => (
          <button
            key={s.id}
            type="button"
            className={`btn btn-sm ${s.id === openId ? "btn-primary" : "btn-secondary"}`}
            onClick={() => setOpenId(s.id)}
          >
            {s.name}
          </button>
        ))}
      </div>
      {story && (
        <>
          {story.error && <p className="stage-error">{story.error}</p>}
          {working(story) && (
            <p className="stage-running">
              <Loader2 size={14} className="spin-icon" />{" "}
              {story.status === "preparing" ? "Đang nghe lời đọc và chọn cảnh" : "Đang xuất phim"}
            </p>
          )}
          {story.video_url && <video key={story.video_url} src={`${apiBase}${story.video_url}`} controls preload="metadata" />}
          {story.slots.length > 0 && (
            <div className="shot-card-actions">
              <button
                type="button"
                className="btn btn-accent"
                disabled={sending || working(story)}
                onClick={async () => {
                  await send(`/audio-stories/${story.id}/render`);
                  reload();
                }}
              >
                {story.video_url ? "Xuất lại MP4" : "Xuất MP4"}
              </button>
            </div>
          )}
          <div className="shot-grid">
            {story.slots.map((slot) => (
              <article key={slot.number} className="shot-card">
                <video key={slot.clip_url} src={`${apiBase}${slot.clip_url}`} preload="none" controls muted />
                <div className="shot-card-body">
                  <div className="shot-card-head">
                    <strong className="mono">{slot.start.toFixed(1)}s</strong>
                    <span className="mono">{slot.seconds.toFixed(1)}s</span>
                    <span>{slot.label}</span>
                  </div>
                  <p>{slot.text}</p>
                  <div className="shot-card-actions">
                    <button
                      type="button"
                      className="btn btn-sm btn-secondary"
                      disabled={sending || working(story)}
                      onClick={async () => {
                        await send(`/audio-stories/${story.id}/slots/${slot.number}/swap`);
                        reload();
                      }}
                    >
                      <RefreshCw size={12} /> Đổi cảnh khác
                    </button>
                  </div>
                </div>
              </article>
            ))}
          </div>
        </>
      )}
    </Panel>
  );
}

function References({ apiBase }: { apiBase: string }) {
  const [openId, setOpenId] = useState<string | null>(null);
  const [onlySuspect, setOnlySuspect] = useState(true);
  const { send, sending, error } = useSender(apiBase);
  const list = useResource<{ references: ReferenceSummary[] }>(`${apiBase}/api/v1/references`, (d) =>
    d.references.some((r) => r.status === "running")
  );
  const { data: detail, reload } = useResource<ReferenceDetail>(
    openId ? `${apiBase}/api/v1/references/${openId}` : null,
    (d) => d.status === "running"
  );
  const suspects = detail?.shots.filter((s) => s.suspect).length ?? 0;
  const save = async (number: number, changes: Record<string, string>) => {
    await send(`/references/${openId}/shots/${number}`, changes, "PATCH");
    reload();
    list.reload();
  };
  return (
    <Panel
      title="Học nhịp từ video mẫu"
      action={
        <UploadButton
          label="Nạp video mẫu"
          accept=".mp4,.mov,.mkv,.webm"
          busy={sending}
          onFile={async (body) => {
            const created = await send<{ id: string }>("/references", body);
            if (created) setOpenId(created.id);
            list.reload();
          }}
        />
      }
    >
      <p>
        Bóc nhịp cắt, chuyển động máy và vai trò từng shot. Tập mới dùng lại nhịp đó với truyện và nhân vật của bạn. Chọn
        video mẫu ở tab Sản xuất phim.
      </p>
      {error && <p className="stage-error">{error}</p>}
      <div className="shot-card-actions">
        {list.data?.references.map((r) => (
          <button
            key={r.id}
            type="button"
            className={`btn btn-sm ${r.id === openId ? "btn-primary" : "btn-secondary"}`}
            onClick={() => setOpenId(r.id)}
          >
            {r.name} ({r.shots} shot{r.suspects ? `, ${r.suspects} cần xem` : ""})
          </button>
        ))}
      </div>
      {detail && (
        <>
          {detail.status === "running" && (
            <p className="stage-running">
              <Loader2 size={14} className="spin-icon" /> Đang phân tích
            </p>
          )}
          {detail.error && <p className="stage-error">{detail.error}</p>}
          {suspects > 0 && (
            <label className="stage-filter">
              <input type="checkbox" checked={onlySuspect} onChange={(e) => setOnlySuspect(e.target.checked)} />
              Chỉ xem {suspects} shot chưa chắc
            </label>
          )}
          <div className="shot-grid">
            {detail.shots
              .filter((s) => !onlySuspect || !suspects || s.suspect)
              .map((s) => (
                <article key={s.number} className="shot-card">
                  <img src={`${apiBase}${s.image_url}`} alt={`Shot mẫu ${s.number}`} loading="lazy" />
                  <div className="shot-card-body">
                    <div className="shot-card-head">
                      <strong className="mono">#{s.number}</strong>
                      <span className="mono">{s.seconds}s</span>
                      {s.suspect && <span className="badge badge-warn">{s.why}</span>}
                    </div>
                    <p>{s.beat}</p>
                    <div className="shot-card-actions">
                      <select
                        className="field-select"
                        aria-label={`Chuyển động máy shot ${s.number}`}
                        value={s.movement}
                        disabled={sending || detail.status !== "ready"}
                        onChange={(e) => save(s.number, { movement: e.target.value })}
                      >
                        {Object.entries(MOVEMENTS).map(([value, label]) => (
                          <option key={value} value={value}>
                            {label}
                          </option>
                        ))}
                      </select>
                      {s.suspect && (
                        <button
                          type="button"
                          className="btn btn-sm btn-secondary"
                          disabled={sending || detail.status !== "ready"}
                          onClick={() => save(s.number, { movement: s.movement })}
                        >
                          Đúng rồi
                        </button>
                      )}
                    </div>
                  </div>
                </article>
              ))}
          </div>
        </>
      )}
    </Panel>
  );
}

function Library({ apiBase, project }: { apiBase: string; project: ProjectSummary | null }) {
  const [styleName, setStyleName] = useState("");
  const { send, sending, error } = useSender(apiBase);
  const { data, reload } = useResource<{ assets: LibraryAsset[] }>(`${apiBase}/api/v1/library`);
  return (
    <Panel title="Kho nhân vật và phong cách dùng chung">
      <p>Lưu nhân vật bằng nút trên thẻ nhân vật ở tab Sản xuất phim. Tập mới chọn lại được khuôn mặt, trang phục, giọng.</p>
      {error && <p className="stage-error">{error}</p>}
      {project && (
        <form
          className="shot-card-actions"
          onSubmit={async (e) => {
            e.preventDefault();
            if (await send("/library", { project_id: project.project_id, kind: "style", name: styleName })) setStyleName("");
            reload();
          }}
        >
          <input
            className="field-input"
            aria-label="Tên phong cách"
            placeholder={`Đặt tên phong cách của ${project.title}`}
            maxLength={80}
            value={styleName}
            onChange={(e) => setStyleName(e.target.value)}
          />
          <button type="submit" className="btn btn-sm btn-secondary" disabled={sending || !styleName.trim()}>
            Lưu phong cách
          </button>
        </form>
      )}
      <div className="shot-grid">
        {data?.assets.map((asset) => (
          <article key={asset.id} className="shot-card">
            {asset.images.length > 0 && (
              <div className="asset-images">
                {asset.images.map((image) => (
                  <img key={image} src={`${apiBase}${image}`} alt={asset.name} loading="lazy" />
                ))}
              </div>
            )}
            <div className="shot-card-body">
              <div className="shot-card-head">
                <strong>{asset.name}</strong>
                <span className="badge">
                  {asset.kind === "character" ? "Nhân vật" : "Phong cách"} v{asset.version}
                </span>
              </div>
              <p>{asset.data.age_appearance || asset.data.text}</p>
              <div className="shot-card-actions">
                <button
                  type="button"
                  className="btn btn-sm btn-ghost"
                  disabled={sending}
                  onClick={async () => {
                    if (!window.confirm(`Bỏ ${asset.name} khỏi kho? Các tập đã làm không bị ảnh hưởng.`)) return;
                    await send(`/library/${asset.id}`, undefined, "DELETE");
                    reload();
                  }}
                >
                  <Trash2 size={12} /> Bỏ khỏi kho
                </button>
              </div>
            </div>
          </article>
        ))}
      </div>
    </Panel>
  );
}

function Packing({
  apiBase,
  project,
  onUnpacked,
}: {
  apiBase: string;
  project: ProjectSummary | null;
  onUnpacked: () => void;
}) {
  const [withTakes, setWithTakes] = useState(true);
  const [message, setMessage] = useState("");
  const { send, sending, error } = useSender(apiBase);
  return (
    <Panel
      title="Mang dự án sang máy khác"
      action={
        <UploadButton
          label="Mở gói .zip"
          accept=".zip"
          busy={sending}
          onFile={async (body) => {
            const opened = await send<{ project_id: string }>("/packs/unpack", body);
            if (!opened) return;
            setMessage(`Đã mở ${opened.project_id}`);
            onUnpacked();
          }}
        />
      }
    >
      {project ? (
        <>
          <label className="stage-filter">
            <input type="checkbox" checked={withTakes} onChange={(e) => setWithTakes(e.target.checked)} />
            Kèm cả các take cũ
          </label>
          <div className="shot-card-actions">
            <button
              type="button"
              className="btn btn-sm btn-secondary"
              disabled={sending}
              onClick={async () => {
                setMessage("");
                const made = await send<{ path: string; size_mb: number }>("/packs", {
                  project_id: project.project_id,
                  with_takes: withTakes,
                });
                if (made) setMessage(`Đã gói ${made.size_mb} MB tại ${made.path}`);
              }}
            >
              {sending && <Loader2 size={12} className="spin-icon" />} Đóng gói {project.title}
            </button>
          </div>
        </>
      ) : (
        <p>Chưa chọn tập phim nào để đóng gói.</p>
      )}
      {message && <p>{message}</p>}
      {error && <p className="stage-error">{error}</p>}
    </Panel>
  );
}

function Providers({ apiBase }: { apiBase: string }) {
  const { data } = useResource<ProviderStatus>(`${apiBase}/api/v1/providers`);
  if (!data) return null;
  return (
    <Panel title="Nguồn quay dự phòng">
      <p>
        {data.order.length
          ? `Khi Google Flow hết lượt sẽ gọi: ${data.order.join(", ")}. Nguồn trả phí tối đa ${data.max_clips} clip mỗi tập.`
          : "Đang tắt. Đăng nhập Telegram một lần là dùng được bot Easy Grok (easygrok), không cần khóa trả phí."}
      </p>
      <div className="shot-card-actions">
        {data.providers.map((p) => (
          <span key={p.name} className={`badge ${p.active ? "badge-ok" : ""}`}>
            {p.name}: {p.active ? "đang bật" : p.has_key ? "có khóa, chưa bật" : `thiếu ${p.key_name}`}
          </span>
        ))}
      </div>
      {data.calls.map((call) => (
        <div key={call.id} className="hw-row">
          <span>
            {call.created_at.slice(0, 16).replace("T", " ")} · {call.project_id} {call.target}
          </span>
          <span className="hw-value" title={call.error ?? undefined}>
            {call.provider} · {call.status}
          </span>
        </div>
      ))}
    </Panel>
  );
}

export function ToolsWorkspace({
  apiBase,
  project,
  onProjectsChanged,
}: {
  apiBase: string;
  project: ProjectSummary | null;
  onProjectsChanged: () => void;
}) {
  return (
    <div style={{ display: "flex", flexDirection: "column", gap: "16px" }}>
      <AudioStories apiBase={apiBase} />
      <References apiBase={apiBase} />
      <Library apiBase={apiBase} project={project} />
      <Packing apiBase={apiBase} project={project} onUnpacked={onProjectsChanged} />
      <Providers apiBase={apiBase} />
    </div>
  );
}