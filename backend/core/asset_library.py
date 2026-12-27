"""Characters and looks saved from one episode and used again in another."""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any

from backend.core.continuity_engine import EpisodeProject
from backend.db.store import Store

_SHARED_FIELDS = (
    "name", "age_appearance", "facial_structure", "locked_wardrobe", "signature_props",
    "voice_profile_id", "voice_timbre_prompt",
)  # fmt: skip


class LibraryError(RuntimeError):
    """Shown to the user."""


def _anchors(project_dir: Path, project: EpisodeProject, cid: str) -> tuple[Path, Path]:
    number = list(project.characters).index(cid) + 1
    folder = project_dir / "master_anchors"
    return folder / f"C{number:02d}_{cid}.png", folder / f"C{number:02d}_{cid}_body.png"


def save_character(store: Store, root: Path, project: EpisodeProject, cid: str) -> int:
    if cid not in project.characters:
        raise LibraryError("Không có nhân vật này")
    images = _anchors(root / project.project_id, project, cid)
    if not all(p.is_file() for p in images):
        raise LibraryError("Nhân vật chưa có đủ ảnh mặt và ảnh toàn thân")
    character = project.characters[cid].model_dump()
    folder = root / "_library"
    number = len(list(folder.glob("*"))) + 1 if folder.is_dir() else 1
    while (target := folder / f"{cid}_{number}").exists():
        number += 1
    target.mkdir(parents=True)
    copies = [shutil.copy2(p, target / name) for p, name in zip(images, ("face.png", "body.png"))]
    return store.add_asset(
        "character",
        character["name"],
        project.project_id,
        {k: character[k] for k in _SHARED_FIELDS},
        [Path(c).relative_to(root).as_posix() for c in copies],
    )


def save_style(store: Store, project: EpisodeProject, name: str) -> int:
    if not name.strip():
        raise LibraryError("Cần đặt tên cho phong cách")
    return store.add_asset(
        "style", name.strip(), project.project_id, {"text": project.visual_aesthetic_directive}, []
    )


def concept_with_cast(concept: str, items: list[dict[str, Any]]) -> str:
    """Tell the writer to use the chosen characters under their own names."""
    people = [i["data"] for i in items if i["kind"] == "character"]
    if not people:
        return concept
    lines = "\n".join(f"- {p['name']}: {p['age_appearance']}. {p['locked_wardrobe']}" for p in people)
    return f"{concept}\n\nThese returning characters MUST be in the main cast under exactly these names:\n{lines}"


def apply_library(project: EpisodeProject, project_dir: Path, root: Path, items: list[dict[str, Any]]) -> list[str]:
    """Give the written characters their saved face, clothes and voice. Returns names the script did not use."""
    unused = []
    dna_path = project_dir / "master_anchors" / "cast_dna_manifest.json"
    try:
        dna = json.loads(dna_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        dna = {}
    for item in items:
        data = item["data"]
        if item["kind"] == "style":
            project.visual_aesthetic_directive = data["text"]
            continue
        wanted = data["name"].lower()
        cid = next((c for c, entry in project.characters.items() if entry.name.lower() == wanted), None) or next(
            (c for c, entry in project.characters.items() if entry.name.lower().split()[:1] == wanted.split()[:1]), None
        )
        if cid is None:
            unused.append(data["name"])
            continue
        character = project.characters[cid]
        # The spelling in the script is kept: lines and actions already use it.
        for field in _SHARED_FIELDS[1:]:
            setattr(character, field, data[field])
        targets = _anchors(project_dir, project, cid)
        sources = [root / image for image in item["images"]]
        if len(sources) == 2 and all(s.is_file() for s in sources):
            targets[0].parent.mkdir(parents=True, exist_ok=True)
            for source, target in zip(sources, targets):
                shutil.copy2(source, target)
            # Same signature as the director writes; without it the images would be thrown away.
            dna[cid] = (
                f"v4_hair_gender_locked_e4e4e4::{character.name}::{character.age_appearance}::{character.locked_wardrobe}"
            )
    if dna:
        dna_path.parent.mkdir(parents=True, exist_ok=True)
        dna_path.write_text(json.dumps(dna, indent=2, ensure_ascii=False), encoding="utf-8")
    return unused