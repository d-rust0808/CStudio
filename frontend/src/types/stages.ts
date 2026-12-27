export type Stage = "script" | "assets" | "keyframes" | "videos" | "master";
export type StageStatus = "running" | "awaiting" | "failed" | "done";
export type RerenderKind = "script" | "character" | "location" | "keyframe" | "shot";

export interface ShotReview {
  score: number | null;
  notes: string;
}

export interface ScriptIssue {
  shot_id: string;
  severity: "error" | "warning";
  code: string;
  message: string;
}

/** What the AI saw and heard in the clip in use. */
export interface DeepCheck {
  watched_video: boolean;
  heard_audio: boolean;
  heard_words: string;
  last_word_cut_off: boolean;
  lips_match: boolean;
  motion_problem: string;
  camera_note: string;
  verdict: string;
  usable: boolean;
}

export interface StageTake {
  take_id: string;
  video_url: string | null;
  complete: boolean;
  content?: ShotReview | null;
}

export interface StageShot {
  shot_id: string;
  characters: string[];
  character_ids: string[];
  location_id: string;
  action: string;
  dialogue: string;
  dialogue_vi: string;
  issues: ScriptIssue[];
  deep_check: DeepCheck | null;
  during: string;
  end: string;
  change_by: string;
  duration_sec: number;
  keyframe_url: string | null;
  keyframe_checked: boolean;
  video_url: string | null;
  /** Shots that share one video with this one, already filmed or planned. */
  filmed_with: string[];
  review: ShotReview | null;
  flags: string[];
  takes: StageTake[];
}

export interface StageAsset {
  id: string;
  name: string;
  description: string;
  image_url: string | null;
  body_url?: string | null;
}

export interface StageOverview {
  project_id: string;
  title: string;
  logline: string;
  stages: Stage[];
  stage: Stage;
  status: StageStatus;
  error: string | null;
  busy_with: string | null;
  script_check: { checked: number; errors: number; warnings: number };
  characters: StageAsset[];
  locations: StageAsset[];
  shots: StageShot[];
}

export const STAGE_LABEL: Record<Stage, string> = {
  script: "Kịch bản",
  assets: "Nhân vật & bối cảnh",
  keyframes: "Khung hình",
  videos: "Video từng shot",
  master: "Phim hoàn chỉnh",
};

/** Button that accepts the finished stage and starts the next one. */
export const APPROVE_LABEL: Record<Stage, string> = {
  script: "Duyệt kịch bản, tạo nhân vật & bối cảnh",
  assets: "Duyệt, tạo khung hình",
  keyframes: "Duyệt, quay video",
  videos: "Duyệt, dựng phim",
  master: "",
};
