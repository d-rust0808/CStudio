export interface DirectorOperation {
  operation_id: string;
  directive: string;
  status: "running" | "done" | "failed" | "cancelled" | "interrupted";
  reply: string;
  error: string;
  log: { read: string[]; results: { shot_id: string; ok: boolean; error: string }[] }[];
  remake: { kind: "keyframe" | "shot"; shot_ids: string[]; reason: string }[];
}

export interface DirectorView {
  operations: DirectorOperation[];
  undo: { id: number; shot_id: string; author: string; created_at: string }[];
}

export interface LibraryAsset {
  id: number;
  kind: "character" | "style";
  name: string;
  version: number;
  source_project: string;
  data: Record<string, string>;
  images: string[];
}

export interface ReferenceSummary {
  id: string;
  name: string;
  status: "running" | "ready" | "failed";
  error: string;
  shots: number;
  suspects: number;
}

export interface ReferenceShot {
  number: number;
  seconds: number;
  size: string;
  angle: string;
  movement: string;
  people: number;
  beat: string;
  suspect: boolean;
  why: string;
  image_url: string;
}

export interface ReferenceDetail extends Omit<ReferenceSummary, "shots" | "suspects"> {
  shots: ReferenceShot[];
}

export interface AudioStorySummary {
  id: string;
  name: string;
  status: "preparing" | "ready" | "rendering" | "failed";
  error: string;
}

export interface AudioStory extends AudioStorySummary {
  audio_url: string;
  video_url: string | null;
  slots: { number: number; start: number; seconds: number; text: string; label: string; clip_url: string }[];
}

export interface ProviderStatus {
  providers: { name: string; has_key: boolean; key_name: string; active: boolean }[];
  order: string[];
  max_clips: number;
  calls: {
    id: number;
    created_at: string;
    project_id: string;
    provider: string;
    target: string;
    status: string;
    error: string | null;
  }[];
}