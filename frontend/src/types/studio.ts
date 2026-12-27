export interface ProjectSummary {
  project_id: string;
  title: string;
  logline: string;
  shot_count: number;
  master_video_url: string | null;
  /** Smaller 720p copy for smooth playback; missing until it has been made. */
  proxy_video_url?: string | null;
  thumbnail_url: string | null;
  shorts_url: string | null;
  youtube_upload_card_url?: string | null;
  capcut_draft_dir: string;
}

export interface StudioHealth {
  status: string;
  engine: string;
  embedded_sdk?: {
    package: string;
    subagents: string[];
    hooks: string[];
    compiled_workflow: string;
    structured_schemas: string[];
  };
  hardware?: {
    cpu: string;
    ram_gb: number;
    gpu: string;
    nvenc_active: boolean;
  };
  gpm_cluster?: Record<string, unknown>;
}

export interface MediaAnchorDefect {
  file: string;
  character_id: string;
  defect_codes: string[];
  summary_vi: string;
}

export interface MediaShotDefect {
  shot_id: string;
  files: string[];
  defect_codes: string[];
  summary_vi: string;
}

export interface MediaSubtitleDefect {
  shot_id: string;
  defect_code: string;
  summary_vi: string;
}

export interface MediaAuditResult {
  active_project_id: string;
  audited_at_utc: string;
  anchors_audited: number;
  anchors_passed: number;
  anchor_defects: MediaAnchorDefect[];
  shots_audited: number;
  shots_passed: number;
  shot_defects: MediaShotDefect[];
  videos_audited: number;
  videos_passed: number;
  keyframes_audited: number;
  keyframes_passed: number;
  total_bible_shots: number;
  unrendered_shots_count: number;
  subtitles_audited: number;
  subtitle_defects_count: number;
  subtitle_defects: MediaSubtitleDefect[];
  subtitle_source: string;
  defect_breakdown_vi: Record<string, number>;
  total_visual_defects_count: number;
  total_defects_count: number;
}

export interface EpisodeDiskProgress {
  project_id: string;
  title: string;
  total_shots: number;
  rendered_videos: number;
  sealed_shots: number;
  master_exported: boolean;
  master_size_mb: number;
}

export interface MediaAuditResponse {
  audit: MediaAuditResult;
  episodes_on_disk: EpisodeDiskProgress[];
}

export interface SyncedWord {
  word: string;
  start: number;
  end: number;
}

export interface VietsubShot {
  shot_id: string;
  shot_number: number;
  scene_number: number;
  speaker_id: string;
  speaker_name: string;
  speaker_role_vi: string;
  is_dialogue: boolean;
  dialogue_en: string;
  dialogue_vi: string;
  action_en: string;
  action_vi: string;
  duration_sec: number;
  start_sec?: number;
  end_sec?: number;
  speech_start_sec?: number;
  speech_end_sec?: number;
  words_en?: SyncedWord[];
  words_vi?: SyncedWord[];
}

export interface VietsubBilingualPack {
  project_id: string;
  title_en: string;
  title_vi: string;
  logline_en: string;
  logline_vi: string;
  characters: Array<{ id: string; name: string; role_vi: string }>;
  total_shots: number;
  total_duration_sec?: number;
  shots: VietsubShot[];
}

export interface NormalizedSyncShot extends VietsubShot {
  start_sec: number;
  end_sec: number;
  words_en: SyncedWord[];
  words_vi: SyncedWord[];
}

export interface DirectorEvent {
  timestamp: string;
  type: string;
  message: string;
}

export type StudioNavTab = "tips" | "screening" | "produce" | "audit" | "director" | "tools";

const SPEAKER_PALETTE = [
  "#38bdf8",
  "#34d399",
  "#fbbf24",
  "#fb7185",
  "#c084fc",
  "#fb923c",
];

export function getSpeakerAccent(speakerId?: string, fallback = "#38bdf8"): string {
  const key = (speakerId || "").trim();
  if (!key) return fallback;
  let hash = 0;
  for (let i = 0; i < key.length; i += 1) {
    hash = (hash * 31 + key.charCodeAt(i)) >>> 0;
  }
  return SPEAKER_PALETTE[hash % SPEAKER_PALETTE.length];
}

export function stripEmoji(text: string): string {
  return (text || "")
    .replace(/[\u{1F300}-\u{1FAFF}\u{2600}-\u{27BF}\uFE0F]/gu, "")
    .replace(/\s{2,}/g, " ")
    .trim();
}

export function formatTimecode(sec: number): string {
  const safe = Math.max(0, Number.isFinite(sec) ? sec : 0);
  const mins = Math.floor(safe / 60);
  const secs = Math.floor(safe % 60);
  const tenths = Math.floor((safe - Math.floor(safe)) * 10);
  return `${String(mins).padStart(2, "0")}:${String(secs).padStart(2, "0")}.${tenths}`;
}

export function buildFallbackWords(text: string, dur: number): SyncedWord[] {
  const tokens = text.trim().split(/\s+/).filter(Boolean);
  if (!tokens.length) return [];
  const st = 0.2;
  const span = Math.max(0.5, dur - 0.5);
  const weights = tokens.map(
    (t) =>
      Math.max(1.2, t.replace(/\W+/g, "").length) + (/[,.:;?!—-]$/.test(t) ? 1.4 : 0)
  );
  const totalW = weights.reduce((a, b) => a + b, 0) || 1;
  let acc = st;
  return tokens.map((word, idx) => {
    const next =
      idx === tokens.length - 1 ? st + span : acc + span * (weights[idx] / totalW);
    const item = {
      word,
      start: Number(acc.toFixed(3)),
      end: Number(next.toFixed(3)),
    };
    acc = next;
    return item;
  });
}
