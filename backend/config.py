from __future__ import annotations

import os
from pathlib import Path
from dataclasses import dataclass
from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parent.parent
ENV_PATH = ROOT_DIR / ".env"
load_dotenv(dotenv_path=ENV_PATH, override=True)


@dataclass(frozen=True)
class StudioConfig:
    backend_host: str
    backend_port: int
    frontend_port: int
    gpmlogin_api_url: str
    gpm_max_concurrent_profiles: int
    gpm_action_timeout_sec: int
    gpm_flow_base_url: str
    gpm_flow_profiles: tuple[str, ...]
    gpm_whisk_base_url: str
    gpm_kling_omni_url: str
    ffmpeg_bin: str
    ffprobe_bin: str
    nvenc_encoder: str
    nvenc_preset: str
    nvenc_cq: int
    max_cpu_workers: int
    audio_target_lufs: float
    audio_true_peak: float
    continuity_sharpness_min: float
    continuity_color_match_strength: float
    omnivoice_sample_rate: int
    demucs_model: str
    full_vision_qc: bool
    workspace_root: Path
    dynamic_plugins_dir: Path
    capcut_drafts_dir: Path
    youtube_channels_root: Path

    @classmethod
    def from_env(cls) -> "StudioConfig":
        workspace_root = Path(os.getenv("WORKSPACE_ROOT", str(ROOT_DIR / "workspace_projects")))
        dynamic_plugins_dir = Path(os.getenv("DYNAMIC_PLUGINS_DIR", str(ROOT_DIR / "backend" / "dynamic_plugins")))
        capcut_drafts_dir = Path(os.getenv("CAPCUT_DRAFTS_DIR", str(dynamic_plugins_dir / "capcut_drafts")))
        youtube_channels_root = Path(os.getenv("YOUTUBE_CHANNELS_ROOT", str(ROOT_DIR)))

        for d in (workspace_root, dynamic_plugins_dir):
            d.mkdir(parents=True, exist_ok=True)

        raw_profiles = os.getenv(
            "GPM_FLOW_PROFILES",
            "87a96bca-c006-44f4-bff2-66623613b8aa,27c7bb99-294f-481a-8b9d-0ab091329c12,069973d2-6d01-4dc6-a821-8e5029b9921a",
        )
        flow_profiles = tuple(p.strip() for p in raw_profiles.split(",") if p.strip())

        return cls(
            backend_host=os.getenv("BACKEND_HOST", "127.0.0.1"),
            backend_port=int(os.getenv("BACKEND_PORT", "8899")),
            frontend_port=int(os.getenv("FRONTEND_PORT", "3099")),
            gpmlogin_api_url=os.getenv("GPMLOGIN_API_URL", "http://127.0.0.1:9495").rstrip("/"),
            gpm_max_concurrent_profiles=max(1, min(int(os.getenv("GPM_MAX_CONCURRENT_PROFILES", "3")), 16)),
            gpm_action_timeout_sec=int(os.getenv("GPM_ACTION_TIMEOUT_SEC", "360")),
            gpm_flow_base_url=os.getenv("GPM_FLOW_BASE_URL", "https://flow.google.com/?hl=en"),
            gpm_flow_profiles=flow_profiles,
            gpm_whisk_base_url=os.getenv("GPM_WHISK_BASE_URL", "https://labs.google/fx/tools/whisk"),
            gpm_kling_omni_url=os.getenv("GPM_KLING_OMNI_URL", "https://app.klingai.com/global/omni"),
            ffmpeg_bin=os.getenv("FFMPEG_BIN", "ffmpeg"),
            ffprobe_bin=os.getenv("FFPROBE_BIN", "ffprobe"),
            nvenc_encoder=os.getenv("NVENC_ENCODER", "h264_nvenc"),
            nvenc_preset=os.getenv("NVENC_PRESET", "p5"),
            nvenc_cq=int(os.getenv("NVENC_CQ", "19")),
            max_cpu_workers=max(1, min(int(os.getenv("MAX_CPU_WORKERS", "12")), 36)),
            audio_target_lufs=float(os.getenv("AUDIO_TARGET_LUFS", "-14.0")),
            audio_true_peak=float(os.getenv("AUDIO_TRUE_PEAK", "-1.5")),
            continuity_sharpness_min=float(os.getenv("CONTINUITY_SHARPNESS_MIN", "80.0")),
            continuity_color_match_strength=float(os.getenv("CONTINUITY_COLOR_MATCH_STRENGTH", "0.85")),
            omnivoice_sample_rate=int(os.getenv("OMNIVOICE_SAMPLE_RATE", "24000")),
            demucs_model=os.getenv("DEMUCS_MODEL", "htdemucs"),
            full_vision_qc=os.getenv("FULL_VISION_QC", "1").strip().lower() in ("1", "true", "yes", "on"),
            workspace_root=workspace_root,
            dynamic_plugins_dir=dynamic_plugins_dir,
            capcut_drafts_dir=capcut_drafts_dir,
            youtube_channels_root=youtube_channels_root,
        )


CONFIG = StudioConfig.from_env()
