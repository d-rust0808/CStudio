"use client";

import React, { useCallback, useEffect, useState } from "react";
import {
  Check,
  Clapperboard,
  Copy,
  ExternalLink,
  Film,
  FolderOpen,
  Globe,
  Image as ImageIcon,
  Menu,
  MessageSquare,
  MonitorPlay,
  Package,
  Plus,
  ScanEye,
  Search,
  Smartphone,
  Sparkles,
  X,
} from "lucide-react";
import {
  type DirectorEvent,
  type MediaAuditResponse,
  type ProjectSummary,
  type StudioHealth,
  type StudioNavTab,
  type VietsubBilingualPack,
} from "@/types/studio";
import { StudioLogo } from "./StudioLogo";
import { LiveCinemaStage } from "./LiveCinemaStage";
import { ScriptInspector } from "./ScriptInspector";
import { ProductionWorkspace } from "./ProductionWorkspace";
import { ForensicsWorkspace } from "./ForensicsWorkspace";
import { DirectorConsole } from "./DirectorConsole";
import { ShotCard, StageBar } from "./StagePanel";
import { TipWorkspace } from "./TipWorkspace";
import { ToolsWorkspace } from "./ToolsWorkspace";
import { readError, useStages } from "./useStages";

interface StudioWorkbenchProps {
  apiBase: string;
  initialHealth: StudioHealth | null;
  initialProjects: ProjectSummary[];
}

function useDebouncedValue<T>(value: T, delayMs = 350): T {
  const [debounced, setDebounced] = useState<T>(value);
  useEffect(() => {
    const timer = setTimeout(() => setDebounced(value), Math.max(300, delayMs));
    return () => clearTimeout(timer);
  }, [value, delayMs]);
  return debounced;
}

const TAB_META: Record<StudioNavTab, { title: string; subtitle: string }> = {
  tips: {
    title: "Tập kênh",
    subtitle: "Mỗi tập một nước, một ý văn hóa · Xem video, từng cảnh và làm tập mới",
  },
  screening: {
    title: "Phòng chiếu & Dựng phim",
    subtitle: "Master Monitor 16:9 · Phụ đề Karaoke đồng bộ · Xuất bản YouTube & CapCut",
  },
  produce: {
    title: "Sản xuất phim tự trị",
    subtitle: "Khởi tạo dây chuyền 3-S Long-Form (180–220 shots) · Veo 3.1 + OmniVoice + NVENC",
  },
  audit: {
    title: "Kiểm định file trên đĩa",
    subtitle: "OpenCV · YuNet · SFace · Whisper · Kiểm tra trực tiếp file media đã kết xuất",
  },
  director: {
    title: "Đạo diễn AI",
    subtitle: "Ra lệnh bằng lời để sửa kịch bản, bẻ lái giữa chừng, hoàn tác được",
  },
  tools: {
    title: "Kho & công cụ",
    subtitle: "Truyện audio · Video mẫu · Nhân vật dùng chung · Đóng gói · Nguồn dự phòng",
  },
};

export default function StudioWorkbench({
  apiBase,
  initialHealth,
  initialProjects,
}: StudioWorkbenchProps) {
  const [activeTab, setActiveTab] = useState<StudioNavTab>("tips");
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [health] = useState<StudioHealth | null>(initialHealth);

  // Episode Vault & Selection
  const [projects, setProjects] = useState<ProjectSummary[]>(initialProjects);
  const [selectedProject, setSelectedProject] = useState<ProjectSummary | null>(
    initialProjects[0] || null
  );
  const [selectedDetail, setSelectedDetail] = useState<Record<string, unknown> | null>(null);
  const [bilingualPack, setBilingualPack] = useState<VietsubBilingualPack | null>(null);
  const [showScriptDrawer, setShowScriptDrawer] = useState(false);
  const [externalSeekRequest, setExternalSeekRequest] = useState<{
    shotIndex: number;
    nonce: number;
  } | null>(null);
  const [copiedCapcut, setCopiedCapcut] = useState(false);

  // Debounced Episode Search (>= 300ms)
  const [searchQuery, setSearchQuery] = useState("");
  const debouncedSearch = useDebouncedValue(searchQuery, 350);

  // Production Form State (starts completely blank — zero hardcoded old scripts)
  const [conceptPrompt, setConceptPrompt] = useState("");
  const [episodeTitle, setEpisodeTitle] = useState("");
  const [shotCount, setShotCount] = useState(120);
  const [isProducing, setIsProducing] = useState(false);
  const [statusBanner, setStatusBanner] = useState<string>("");
  const [liveEvents, setLiveEvents] = useState<DirectorEvent[]>([]);

  // Real Read-Only Disk Media Audit State
  const [mediaAudit, setMediaAudit] = useState<MediaAuditResponse | null>(null);
  const [selectedAuditProjectId, setSelectedAuditProjectId] = useState<string>("");
  const [isScanningAudit, setIsScanningAudit] = useState(false);

  // Approval stages. A new episode has no script yet, so it is not in the vault until one is written.
  const [staged, setStaged] = useState(true);
  const [groupShots, setGroupShots] = useState(true);
  const [libraryIds, setLibraryIds] = useState<number[]>([]);
  const [referenceId, setReferenceId] = useState("");
  const [newProjectId, setNewProjectId] = useState<string | null>(null);
  const [playingShotId, setPlayingShotId] = useState("");
  const refreshProjects = useCallback(async () => {
    try {
      const res = await fetch(`${apiBase}/api/v1/projects?limit=20&offset=0`, { cache: "no-store" });
      if (!res.ok) return;
      const list = ((await res.json()).data || []) as ProjectSummary[];
      setProjects(list);
      setSelectedProject((current) => {
        const wanted = newProjectId ?? current?.project_id;
        return list.find((p) => p.project_id === wanted) ?? current;
      });
    } catch {
      // The list is refreshed again when the next stage finishes.
    }
  }, [apiBase, newProjectId]);
  const stages = useStages(
    apiBase,
    newProjectId ?? selectedProject?.project_id ?? null,
    refreshProjects
  );
  const auditStages = useStages(
    apiBase,
    activeTab === "audit" ? selectedAuditProjectId || null : null,
    refreshProjects
  );
  const stageRunning = Boolean(stages.overview?.busy_with);
  const playingShot = stages.overview?.shots.find((s) => s.shot_id === playingShotId);

  const loadMediaAudit = useCallback(
    async (projectId?: string, refresh = false) => {
      setIsScanningAudit(true);
      try {
        const params = new URLSearchParams();
        if (projectId) params.set("project_id", projectId);
        if (refresh) params.set("refresh", "true");
        const qs = params.toString();
        const res = await fetch(`${apiBase}/api/v1/media-audit${qs ? `?${qs}` : ""}`, {
          cache: "no-store",
        });
        if (!res.ok) return;
        const data = (await res.json()) as MediaAuditResponse;
        setMediaAudit(data);
        if (data.audit?.active_project_id) {
          setSelectedAuditProjectId(data.audit.active_project_id);
        }
      } catch {
        // ignore transient network errors
      } finally {
        setIsScanningAudit(false);
      }
    },
    [apiBase]
  );

  // Load read-only media audit once on mount (uses cached disk results)
  useEffect(() => {
    loadMediaAudit(undefined, false);
  }, [loadMediaAudit]);

  // Poll live pipeline events only while actively running
  useEffect(() => {
    if (!isProducing && !stageRunning) return;
    let active = true;
    async function pollEvents() {
      try {
        const res = await fetch(`${apiBase}/api/v1/events?limit=12`);
        if (!res.ok || !active) return;
        const payload = await res.json();
        if (active && Array.isArray(payload.data)) {
          setLiveEvents(payload.data);
          const latest = payload.data[payload.data.length - 1];
          if (latest?.message && isProducing) {
            setStatusBanner(`[${latest.type}] ${latest.message}`);
          }
        }
      } catch {
        // ignore transient errors
      }
    }
    pollEvents();
    const timer = setInterval(pollEvents, 2500);
    return () => {
      active = false;
      clearInterval(timer);
    };
  }, [apiBase, isProducing, stageRunning]);

  // Fetch filtered episodes on debounced search
  useEffect(() => {
    let cancelled = false;
    async function loadFilteredProjects() {
      try {
        const q = encodeURIComponent(debouncedSearch.trim());
        const res = await fetch(
          `${apiBase}/api/v1/projects?search=${q}&limit=20&offset=0`
        );
        if (!res.ok || cancelled) return;
        const payload = await res.json();
        if (!cancelled && Array.isArray(payload.data)) {
          setProjects(payload.data);
          if (payload.data.length > 0 && !selectedProject) {
            setSelectedProject(payload.data[0]);
          }
        }
      } catch {
        // ignore
      }
    }
    loadFilteredProjects();
    return () => {
      cancelled = true;
    };
  }, [apiBase, debouncedSearch]);

  // Fetch active project detail + bilingual vietsub pack
  useEffect(() => {
    if (!selectedProject) return;
    let cancelled = false;
    async function loadDetail(pid: string) {
      try {
        const [res, vsRes] = await Promise.all([
          fetch(`${apiBase}/api/v1/projects/${pid}`, { cache: "no-store" }),
          fetch(`${apiBase}/media/${pid}/vietsub_bilingual.json?v=${Date.now()}`, {
            cache: "no-store",
          }),
        ]);
        if (res.ok && !cancelled) setSelectedDetail(await res.json());
        if (vsRes.ok && !cancelled) {
          setBilingualPack((await vsRes.json()) as VietsubBilingualPack);
        } else if (!cancelled) {
          setBilingualPack(null);
        }
      } catch {
        // ignore
      }
    }
    loadDetail(selectedProject.project_id);
    return () => {
      cancelled = true;
    };
  }, [apiBase, selectedProject]);

  async function handleAutonomousProduce(e: React.FormEvent) {
    e.preventDefault();
    if (!conceptPrompt.trim() || isProducing || stageRunning) return;
    if (staged) {
      setStatusBanner("");
      try {
        const res = await fetch(`${apiBase}/api/v1/staged`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            concept_prompt: conceptPrompt,
            episode_title: episodeTitle || undefined,
            shot_count: shotCount,
            group_shots: groupShots,
            library_ids: libraryIds,
            reference_id: referenceId || undefined,
          }),
        });
        if (res.ok) setNewProjectId((await res.json()).project_id);
        else setStatusBanner(await readError(res));
      } catch {
        setStatusBanner("Không kết nối được máy chủ CStudio");
      }
      return;
    }
    setIsProducing(true);
    setStatusBanner(
      "Đang chạy dây chuyền tự trị: Khóa Character/Environment Bible -> Render Veo 3.1 Continuity -> Tách Stem Demucs -> OmniVoice S2S -> Master NVENC MP4 & CapCut Draft..."
    );
    try {
      const res = await fetch(`${apiBase}/api/v1/autonomous/produce`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          concept_prompt: conceptPrompt,
          episode_title: episodeTitle || undefined,
          shot_count: shotCount,
          group_shots: groupShots,
          library_ids: libraryIds,
          reference_id: referenceId || undefined,
        }),
      });
      if (!res.ok) throw new Error(await readError(res));
      const created = await res.json();
      setStatusBanner(
        `Hoàn tất master tập '${created.title}' · Thời lượng ${created.render_telemetry?.total_duration_sec ?? "--"}s · Đã xuất CapCut Draft & Shorts.`
      );
      const listRes = await fetch(`${apiBase}/api/v1/projects?limit=20&offset=0`);
      if (listRes.ok) {
        const listData = await listRes.json();
        setProjects(listData.data || []);
        if (listData.data?.[0]) {
          setSelectedProject(listData.data[0]);
          setActiveTab("screening");
        }
      }
    } catch (err) {
      setStatusBanner(`Lỗi sản xuất: ${String(err)}`);
    } finally {
      setIsProducing(false);
    }
  }

  function handleCopyCapcutPath() {
    if (!selectedProject?.capcut_draft_dir) return;
    navigator.clipboard.writeText(selectedProject.capcut_draft_dir).catch(() => {});
    setCopiedCapcut(true);
    setTimeout(() => setCopiedCapcut(false), 1800);
  }

  const bible = (selectedDetail?.bible as Record<string, unknown>) || null;
  const shots = Array.isArray(bible?.shots)
    ? (bible.shots as Array<Record<string, unknown>>)
    : [];
  const qcContactSheets = Array.isArray(selectedDetail?.qc_contact_sheet_urls)
    ? (selectedDetail.qc_contact_sheet_urls as string[])
    : [];

  const totalDefects = mediaAudit?.audit?.total_defects_count ?? 0;

  const navItems: Array<{
    id: StudioNavTab;
    label: string;
    icon: React.ComponentType<{ size?: number; strokeWidth?: number; className?: string }>;
    badge?: string | number;
    badgeTone?: "alert" | "ok";
  }> = [
    {
      id: "tips",
      label: "Tập kênh",
      icon: Globe,
    },
    {
      id: "screening",
      label: "Phòng chiếu",
      icon: MonitorPlay,
      badge: projects.length,
    },
    {
      id: "produce",
      label: "Sản xuất phim",
      icon: Clapperboard,
      badge: isProducing || stageRunning ? "LIVE" : undefined,
      badgeTone: isProducing || stageRunning ? "ok" : undefined,
    },
    {
      id: "audit",
      label: "Kiểm định file",
      icon: ScanEye,
      badge: mediaAudit?.audit ? totalDefects : undefined,
      badgeTone: totalDefects > 0 ? "alert" : "ok",
    },
    {
      id: "director",
      label: "Đạo diễn AI",
      icon: Sparkles,
    },
    {
      id: "tools",
      label: "Kho & công cụ",
      icon: Package,
    },
  ];

  const selectTab = (tab: StudioNavTab) => {
    setActiveTab(tab);
    setMobileMenuOpen(false);
    window.scrollTo({ top: 0, behavior: "instant" as ScrollBehavior });
  };

  return (
    <div className="app-shell">
      {mobileMenuOpen && (
        <div
          className="sidebar-backdrop"
          onClick={() => setMobileMenuOpen(false)}
          aria-hidden="true"
        />
      )}

      {/* PHYSICALLY FIXED LEFT NAVIGATION RAIL */}
      <aside className={`sidebar-rail ${mobileMenuOpen ? "open" : ""}`}>
        <div className="brand-lockup">
          <StudioLogo size={30} />
          <div style={{ minWidth: 0 }}>
            <div className="brand-name">CStudio Suite</div>
            <div className="brand-sub">AI Film Studio</div>
          </div>
          <button
            type="button"
            className="btn btn-ghost btn-icon mobile-menu-btn"
            style={{ marginLeft: "auto" }}
            onClick={() => setMobileMenuOpen(false)}
            aria-label="Đóng thanh điều hướng"
          >
            <X size={16} strokeWidth={1.75} />
          </button>
        </div>

        <nav aria-label="Điều hướng Studio">
          <div className="nav-section-label">Không gian làm việc</div>
          <div className="nav-list">
            {navItems.map((item) => {
              const Icon = item.icon;
              const isActive = activeTab === item.id;
              return (
                <button
                  key={item.id}
                  type="button"
                  className={`nav-item ${isActive ? "active" : ""}`}
                  onClick={() => selectTab(item.id)}
                  aria-current={isActive ? "page" : undefined}
                >
                  <span className="nav-item-left">
                    <Icon size={16} strokeWidth={1.75} className="nav-icon" />
                    <span>{item.label}</span>
                  </span>
                  {item.badge !== undefined && (
                    <span className={`nav-count ${item.badgeTone || ""}`}>
                      {item.badge}
                    </span>
                  )}
                </button>
              );
            })}
          </div>
        </nav>

        <div className="sidebar-footer">
          <div className="hw-card">
            <div className="hw-row">
              <span style={{ display: "inline-flex", alignItems: "center", gap: "6px" }}>
                <span className={`status-dot ${health ? "ok" : "err"}`} />
                Backend API
              </span>
              <span className="hw-value">{health ? "ONLINE" : "OFFLINE"}</span>
            </div>
            <div className="hw-row">
              <span>Encoder</span>
              <span className="hw-value">
                {health?.hardware?.nvenc_active ? "NVENC H.264" : "x264 CPU"}
              </span>
            </div>
            <div className="hw-row">
              <span>Loudness</span>
              <span className="hw-value">-14.0 LUFS</span>
            </div>
          </div>
        </div>
      </aside>

      {/* PHYSICALLY FIXED TOP COMMAND BAR */}
      <header className="top-command-bar">
        <div className="topbar-left">
          <button
            type="button"
            className="btn btn-secondary btn-icon mobile-menu-btn"
            onClick={() => setMobileMenuOpen(true)}
            aria-label="Mở menu điều hướng"
          >
            <Menu size={16} strokeWidth={1.75} />
          </button>
          <h1 className="topbar-title">{TAB_META[activeTab].title}</h1>
          <span className="topbar-sep">/</span>
          <span className="topbar-sub">
            {activeTab === "screening" && selectedProject
              ? selectedProject.title
              : TAB_META[activeTab].subtitle}
          </span>
        </div>

        <div className="topbar-right">
          <span className="badge mono" title="Định dạng phát hành chuẩn">
            16:9 · 24fps
          </span>
          {activeTab !== "produce" && activeTab !== "tips" && (
            <button
              type="button"
              className="btn btn-accent btn-sm"
              onClick={() => selectTab("produce")}
            >
              <Plus size={14} strokeWidth={2} />
              <span>Sản xuất mới</span>
            </button>
          )}
        </div>
      </header>

      {/* SCROLLABLE WORKSPACE COLUMN */}
      <div className="workspace-column">
        <main className="workspace-body">
          {statusBanner && activeTab !== "produce" && (
            <div className="status-banner info">
              <span>{statusBanner}</span>
              <button
                type="button"
                className="btn btn-ghost btn-icon"
                style={{ width: "26px", height: "26px" }}
                onClick={() => setStatusBanner("")}
                aria-label="Đóng thông báo"
              >
                <X size={14} />
              </button>
            </div>
          )}

          {activeTab === "tips" && <TipWorkspace apiBase={apiBase} />}

          {/* VIEW 1: CINEMA-FIRST 2-COLUMN SCREENING ROOM */}
          {activeTab === "screening" && (
            <div style={{ display: "flex", flexDirection: "column", gap: "18px" }}>
              <div className="screening-layout">
                {/* PRIMARY HERO STAGE */}
                <section className="surface-panel">
                  <div className="panel-header">
                    <div className="panel-heading" style={{ flex: 1 }}>
                      <MonitorPlay size={16} strokeWidth={1.75} />
                      <span className="truncate">
                        {selectedProject
                          ? selectedProject.title
                          : "Chọn tập phim để phát kiểm duyệt"}
                      </span>
                    </div>
                    {selectedProject && (
                      <span className="badge mono" style={{ flexShrink: 0 }}>
                        {selectedProject.shot_count} shots
                      </span>
                    )}
                  </div>

                  <div className="panel-body">
                    {selectedProject && selectedProject.master_video_url ? (
                      <>
                        <LiveCinemaStage
                          videoUrl={`${apiBase}${selectedProject.proxy_video_url || selectedProject.master_video_url}`}
                          bilingualPack={bilingualPack}
                          fallbackShots={shots}
                          externalSeekRequest={externalSeekRequest}
                          onShotChange={setPlayingShotId}
                        />

                        <StageBar stages={stages} />
                        {playingShot && (
                          <div className="shot-focus">
                            <ShotCard
                              key={playingShot.shot_id}
                              apiBase={apiBase}
                              shot={playingShot}
                              stages={stages}
                            />
                          </div>
                        )}

                        {bilingualPack && (
                          <div
                            style={{
                              padding: "14px 16px",
                              borderRadius: "10px",
                              background: "var(--surface-2)",
                              border: "1px solid var(--border-subtle)",
                              display: "flex",
                              justifyContent: "space-between",
                              alignItems: "center",
                              gap: "16px",
                              flexWrap: "wrap",
                            }}
                          >
                            <div style={{ flex: 1, minWidth: "260px" }}>
                              <div
                                style={{
                                  display: "flex",
                                  alignItems: "center",
                                  gap: "8px",
                                  fontSize: "14px",
                                  fontWeight: 600,
                                  color: "#f3f5f8",
                                }}
                              >
                                <span className="lang-chip vi">VI</span>
                                <span>{bilingualPack.title_vi}</span>
                              </div>
                              <p
                                style={{
                                  fontSize: "13px",
                                  color: "#b6bfd2",
                                  marginTop: "6px",
                                  lineHeight: 1.6,
                                }}
                              >
                                {bilingualPack.logline_vi}
                              </p>
                            </div>
                            <button
                              type="button"
                              className={`btn btn-sm ${
                                showScriptDrawer ? "btn-primary" : "btn-secondary"
                              }`}
                              onClick={() => setShowScriptDrawer((v) => !v)}
                            >
                              <MessageSquare size={14} strokeWidth={1.75} />
                              <span>
                                {showScriptDrawer
                                  ? "Ẩn bảng thoại"
                                  : `Tra cứu ${bilingualPack.total_shots} cảnh thoại`}
                              </span>
                            </button>
                          </div>
                        )}
                      </>
                    ) : (
                      <div className="empty-state" style={{ padding: "64px 24px" }}>
                        <MonitorPlay size={30} strokeWidth={1.4} />
                        <div style={{ fontSize: "15px", fontWeight: 600, color: "#f3f5f8" }}>
                          Chưa có file video master cho tập này
                        </div>
                        <p style={{ fontSize: "13px", maxWidth: "380px" }}>
                          Chọn một tập đã kết xuất ở danh sách bên phải hoặc mở mục Sản xuất phim để tạo tập mới.
                        </p>
                        <button
                          type="button"
                          className="btn btn-accent btn-sm"
                          onClick={() => selectTab("produce")}
                        >
                          <Plus size={14} />
                          <span>Mở trình sản xuất phim</span>
                        </button>
                      </div>
                    )}
                  </div>
                </section>

                {/* RIGHT STUDIO RAIL: EPISODE VAULT + DELIVERABLES */}
                <div className="screening-right-rail">
                  <section className="surface-panel">
                    <div className="panel-header">
                      <div className="panel-heading">
                        <Film size={15} strokeWidth={1.75} />
                        <span>Kho tập phim ({projects.length})</span>
                      </div>
                    </div>
                    <div className="panel-body" style={{ padding: "12px", gap: "10px" }}>
                      <div className="input-with-icon">
                        <Search size={14} strokeWidth={1.75} />
                        <input
                          className="field-input"
                          placeholder="Tìm tập phim..."
                          value={searchQuery}
                          onChange={(e) => setSearchQuery(e.target.value)}
                          style={{ paddingTop: "7px", paddingBottom: "7px", fontSize: "13px" }}
                        />
                      </div>

                      <div className="vault-list">
                        {projects.map((p) => {
                          const active = selectedProject?.project_id === p.project_id;
                          return (
                            <button
                              key={p.project_id}
                              type="button"
                              className={`vault-row-card ${active ? "active" : ""}`}
                              onClick={() => {
                                setNewProjectId(null);
                                setSelectedProject(p);
                              }}
                              title={p.title}
                            >
                              <div className="vault-mini-thumb">
                                {p.thumbnail_url ? (
                                  <img
                                    src={`${apiBase}${p.thumbnail_url}`}
                                    alt={p.title}
                                    loading="lazy"
                                  />
                                ) : (
                                  <Film size={16} strokeWidth={1.5} color="#64748b" />
                                )}
                              </div>
                              <div className="vault-row-info">
                                <div className="vault-row-title">{p.title}</div>
                                <div className="vault-row-meta mono">
                                  <span className="truncate">{p.project_id}</span>
                                  <span style={{ flexShrink: 0 }}>{p.shot_count}s</span>
                                </div>
                              </div>
                            </button>
                          );
                        })}
                        {projects.length === 0 && (
                          <div className="empty-state" style={{ padding: "20px 12px" }}>
                            <Film size={18} strokeWidth={1.5} />
                            <span>Không có tập phim khớp từ khóa.</span>
                          </div>
                        )}
                      </div>
                    </div>
                  </section>

                  <section className="surface-panel">
                    <div className="panel-header">
                      <div className="panel-heading">
                        <FolderOpen size={15} strokeWidth={1.75} />
                        <span>Tài sản &amp; Xuất bản</span>
                      </div>
                    </div>
                    <div className="panel-body" style={{ padding: "14px", gap: "12px" }}>
                      {selectedProject ? (
                        <>
                          {selectedProject.thumbnail_url && (
                            <div style={{ display: "flex", flexDirection: "column", gap: "6px" }}>
                              <div className="field-label" style={{ fontSize: "12px" }}>
                                <span style={{ display: "inline-flex", alignItems: "center", gap: "5px" }}>
                                  <ImageIcon size={12} strokeWidth={1.75} />
                                  Thumbnail YouTube (16:9)
                                </span>
                              </div>
                              <div
                                style={{
                                  borderRadius: "8px",
                                  overflow: "hidden",
                                  border: "1px solid var(--border-default)",
                                  background: "#07090d",
                                }}
                              >
                                <img
                                  src={`${apiBase}${selectedProject.thumbnail_url}?v=${encodeURIComponent(
                                    bilingualPack?.title_vi?.slice(0, 12) || "v2"
                                  )}`}
                                  alt="Episode Thumbnail"
                                  style={{ width: "100%", display: "block" }}
                                />
                              </div>
                            </div>
                          )}

                          <div style={{ display: "flex", flexDirection: "column", gap: "8px" }}>
                            {selectedProject.youtube_upload_card_url && (
                              <a
                                href={`${apiBase}${selectedProject.youtube_upload_card_url}`}
                                target="_blank"
                                rel="noreferrer"
                                className="btn btn-primary"
                                style={{ width: "100%", justifyContent: "space-between" }}
                              >
                                <span>Mở thẻ Copy đăng YouTube</span>
                                <ExternalLink size={14} strokeWidth={1.75} />
                              </a>
                            )}

                            {selectedProject.shorts_url && (
                              <a
                                href={`${apiBase}${selectedProject.shorts_url}`}
                                target="_blank"
                                rel="noreferrer"
                                className="btn btn-secondary"
                                style={{ width: "100%", justifyContent: "space-between" }}
                              >
                                <span style={{ display: "inline-flex", alignItems: "center", gap: "6px" }}>
                                  <Smartphone size={14} strokeWidth={1.75} />
                                  Mở 9:16 Shorts Teaser
                                </span>
                                <ExternalLink size={14} strokeWidth={1.75} />
                              </a>
                            )}

                            {!showScriptDrawer && shots.length > 0 && (
                              <button
                                type="button"
                                className="btn btn-secondary"
                                style={{ width: "100%", justifyContent: "space-between" }}
                                onClick={() => setShowScriptDrawer(true)}
                              >
                                <span style={{ display: "inline-flex", alignItems: "center", gap: "6px" }}>
                                  <MessageSquare size={14} strokeWidth={1.75} />
                                  Mở bảng tra cứu thoại
                                </span>
                                <span className="mono" style={{ fontSize: "11.5px", color: "#b6bfd2" }}>
                                  {bilingualPack ? bilingualPack.total_shots : shots.length}
                                </span>
                              </button>
                            )}
                          </div>

                          <div
                            style={{
                              padding: "10px 12px",
                              borderRadius: "8px",
                              background: "var(--surface-2)",
                              border: "1px solid var(--border-subtle)",
                              display: "flex",
                              flexDirection: "column",
                              gap: "6px",
                            }}
                          >
                            <div
                              style={{
                                display: "flex",
                                alignItems: "center",
                                justifyContent: "space-between",
                                fontSize: "12px",
                                fontWeight: 600,
                                color: "#b6bfd2",
                              }}
                            >
                              <span>CapCut Desktop Draft</span>
                              <button
                                type="button"
                                className="btn btn-ghost btn-sm"
                                style={{ padding: "2px 7px", minHeight: "24px" }}
                                onClick={handleCopyCapcutPath}
                              >
                                {copiedCapcut ? (
                                  <Check size={12} color="#10b981" />
                                ) : (
                                  <Copy size={12} />
                                )}
                                <span>{copiedCapcut ? "Đã chép" : "Chép"}</span>
                              </button>
                            </div>
                            <div
                              className="mono truncate"
                              style={{ fontSize: "11.5px", color: "#d6dce8" }}
                              title={selectedProject.capcut_draft_dir}
                            >
                              {selectedProject.capcut_draft_dir}
                            </div>
                          </div>

                          <div
                            style={{
                              padding: "10px 12px",
                              borderRadius: "8px",
                              background: "var(--surface-2)",
                              border: "1px solid var(--border-subtle)",
                              display: "flex",
                              flexDirection: "column",
                              gap: "7px",
                            }}
                          >
                            <div className="hw-row">
                              <span>Mã dự án</span>
                              <span className="hw-value" title={selectedProject.project_id}>
                                {selectedProject.project_id}
                              </span>
                            </div>
                            <div className="hw-row">
                              <span>Continuity Shots</span>
                              <span className="hw-value">{selectedProject.shot_count}</span>
                            </div>
                            <div className="hw-row">
                              <span>QC Contact Sheets</span>
                              <span className="hw-value">{qcContactSheets.length}</span>
                            </div>
                          </div>
                        </>
                      ) : (
                        <div className="empty-state" style={{ padding: "20px 12px" }}>
                          <FolderOpen size={20} strokeWidth={1.5} />
                          <span>Chọn một tập phim để xem tài sản xuất bản.</span>
                        </div>
                      )}
                    </div>
                  </section>
                </div>
              </div>

              {/* COLLAPSIBLE BILINGUAL SCRIPT INSPECTOR */}
              {showScriptDrawer && selectedProject && (
                <ScriptInspector
                  bilingualPack={bilingualPack}
                  shots={shots}
                  onSeekShot={(idx) =>
                    setExternalSeekRequest({ shotIndex: idx, nonce: Date.now() })
                  }
                  onClose={() => setShowScriptDrawer(false)}
                />
              )}
            </div>
          )}

          {/* VIEW 2: AUTONOMOUS FILM PRODUCTION */}
          {activeTab === "produce" && (
            <ProductionWorkspace
              apiBase={apiBase}
              selectedProject={selectedProject}
              conceptPrompt={conceptPrompt}
              episodeTitle={episodeTitle}
              shotCount={shotCount}
              isProducing={isProducing || stageRunning}
              stages={stages}
              staged={staged}
              groupShots={groupShots}
              onChangeGroupShots={setGroupShots}
              libraryIds={libraryIds}
              onChangeLibraryIds={setLibraryIds}
              referenceId={referenceId}
              onChangeReferenceId={setReferenceId}
              onChangeStaged={setStaged}
              statusBanner={statusBanner}
              liveEvents={liveEvents}
              onChangeConcept={setConceptPrompt}
              onChangeTitle={setEpisodeTitle}
              onChangeShotCount={setShotCount}
              onSubmitProduce={handleAutonomousProduce}
            />
          )}

          {/* VIEW 3: REAL READ-ONLY DISK MEDIA AUDIT */}
          {activeTab === "audit" && (
            <ForensicsWorkspace
              apiBase={apiBase}
              mediaAudit={mediaAudit}
              selectedAuditProjectId={selectedAuditProjectId}
              qcContactSheets={qcContactSheets}
              isScanning={isScanningAudit}
              stages={auditStages}
              onSelectAuditProject={(pid) => {
                setSelectedAuditProjectId(pid);
                loadMediaAudit(pid, false);
              }}
              onTriggerScan={() =>
                loadMediaAudit(selectedAuditProjectId || undefined, true)
              }
            />
          )}

          {/* VIEW 4: EMBEDDED ANTIGRAVITY DIRECTOR CONSOLE */}
          {activeTab === "director" && (
            <DirectorConsole
              apiBase={apiBase}
              projectId={newProjectId ?? selectedProject?.project_id ?? null}
              stages={stages}
            />
          )}

          {/* VIEW 5: SHARED ASSETS AND EXTRA TOOLS */}
          {activeTab === "tools" && (
            <ToolsWorkspace apiBase={apiBase} project={selectedProject} onProjectsChanged={refreshProjects} />
          )}
        </main>
      </div>
    </div>
  );
}
