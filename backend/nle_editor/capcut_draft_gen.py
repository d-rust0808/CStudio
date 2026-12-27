from __future__ import annotations

import json
import time
import uuid
from pathlib import Path
from typing import Any

from backend.config import CONFIG
from backend.nle_editor.timeline_composer import TimelineClipDecision


class CapCutDraftGenerator:
    """
    Exports a valid CapCut PC Draft folder (`draft_content.json` + `draft_meta_info.json`)
    with microsecond-accurate video tracks, multi-layer audio tracks, and subtitle tracks
    so any autonomous CStudio episode can be opened directly in CapCut Desktop.
    """

    def export_capcut_draft(
        self,
        project_id: str,
        project_title: str,
        decisions: list[TimelineClipDecision],
        clip_durations_sec: list[float],
    ) -> Path:
        draft_dir = CONFIG.workspace_root / project_id / "capcut_draft"
        draft_dir.mkdir(parents=True, exist_ok=True)

        videos_materials: list[dict[str, Any]] = []
        audios_materials: list[dict[str, Any]] = []
        texts_materials: list[dict[str, Any]] = []

        video_segments: list[dict[str, Any]] = []
        audio_segments: list[dict[str, Any]] = []
        text_segments: list[dict[str, Any]] = []

        timeline_cursor_us = 0

        for dec, dur_sec in zip(decisions, clip_durations_sec):
            dur_us = int(round(dur_sec * 1_000_000))
            v_mat_id = str(uuid.uuid4()).upper()
            a_mat_id = str(uuid.uuid4()).upper()
            t_mat_id = str(uuid.uuid4()).upper()

            videos_materials.append(
                {
                    "id": v_mat_id,
                    "type": "video",
                    "path": str(Path(dec.video_path).resolve()),
                    "duration": dur_us,
                    "width": 1920,
                    "height": 1080,
                }
            )
            audios_materials.append(
                {
                    "id": a_mat_id,
                    "type": "extract_music",
                    "path": str(Path(dec.master_audio_path).resolve()),
                    "duration": dur_us,
                }
            )
            texts_materials.append(
                {
                    "id": t_mat_id,
                    "type": "text",
                    "content": dec.subtitle_line_en,
                    "font_size": 15.0,
                    "text_color": "#FFFFFF",
                }
            )

            video_segments.append(
                {
                    "id": str(uuid.uuid4()).upper(),
                    "material_id": v_mat_id,
                    "target_timerange": {"start": timeline_cursor_us, "duration": dur_us},
                    "source_timerange": {
                        "start": int(round(dec.trim_start_sec * 1_000_000)),
                        "duration": dur_us,
                    },
                }
            )
            audio_segments.append(
                {
                    "id": str(uuid.uuid4()).upper(),
                    "material_id": a_mat_id,
                    "target_timerange": {"start": timeline_cursor_us, "duration": dur_us},
                    "source_timerange": {"start": 0, "duration": dur_us},
                }
            )
            if dec.subtitle_line_en:
                text_segments.append(
                    {
                        "id": str(uuid.uuid4()).upper(),
                        "material_id": t_mat_id,
                        "target_timerange": {"start": timeline_cursor_us, "duration": dur_us},
                    }
                )

            timeline_cursor_us += dur_us

        draft_content = {
            "id": str(uuid.uuid4()).upper(),
            "name": project_title,
            "duration": timeline_cursor_us,
            "fps": 24.0,
            "canvas_config": {"width": 1920, "height": 1080, "ratio": "16:9"},
            "materials": {
                "videos": videos_materials,
                "audios": audios_materials,
                "texts": texts_materials,
            },
            "tracks": [
                {"id": str(uuid.uuid4()).upper(), "type": "video", "segments": video_segments},
                {"id": str(uuid.uuid4()).upper(), "type": "audio", "segments": audio_segments},
                {"id": str(uuid.uuid4()).upper(), "type": "text", "segments": text_segments},
            ],
        }

        now_us = int(time.time() * 1_000_000)
        draft_meta = {
            "draft_id": draft_content["id"],
            "draft_name": project_title,
            "draft_fold_path": str(draft_dir.resolve()),
            "tm_draft_create": now_us,
            "tm_draft_modified": now_us,
            "tm_duration": timeline_cursor_us,
        }

        (draft_dir / "draft_content.json").write_text(
            json.dumps(draft_content, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
        (draft_dir / "draft_meta_info.json").write_text(
            json.dumps(draft_meta, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
        return draft_dir
