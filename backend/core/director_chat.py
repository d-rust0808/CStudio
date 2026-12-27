"""
The AI director: a person gives an instruction, the AI reads the shots it needs and edits the script.

Every step is saved in cstudio.db under the operation's id. Sending the same id twice does nothing twice,
and an operation cut off by a restart continues after the edits it had already made. Shots read in earlier
steps are reduced to one line in the prompt. Text edits are applied at once and can be undone; anything
that spends credits is only suggested, and a person presses the button.
"""

from __future__ import annotations

import asyncio
import re
import uuid
from typing import Any, Literal

from pydantic import BaseModel, Field

from backend.core.agy_cli import agy_model, ask_agy
from backend.core.continuity_engine import EpisodeProject, ShotSpec
from backend.core.production_stages import StageError, StageRunner
from backend.core.script_check import check_script, spoken_text
from backend.db.store import Store

MAX_STEPS = 6
MAX_READ = 24


class ShotEdit(BaseModel):
    shot_id: str
    action: str = Field(default="", description="New visible action in English; empty to keep")
    dialogue: str = Field(default="", description="New spoken line in English; empty to keep")
    during: str = Field(default="", description="What visibly changes while speaking; needs `end` too; empty to keep")
    end: str = Field(default="", description="How the shot ends; needs `during` too; empty to keep")


class Suggestion(BaseModel):
    kind: Literal["keyframe", "shot"] = Field(description="keyframe: new still and video. shot: new video only")
    shot_ids: list[str]
    reason: str = Field(description="In Vietnamese, one sentence")


class DirectorStep(BaseModel):
    read_shots: list[str] = Field(description="Shot ids whose full details you need before deciding; empty if none")
    edits: list[ShotEdit] = Field(description="Edits to apply now; empty if none")
    remake: list[Suggestion] = Field(description="Shots worth generating again; only suggested to the user")
    finished: bool = Field(description="True when the instruction is fully handled")
    reply: str = Field(description="Plain Vietnamese for the user: what you found and changed")


def _overview_line(shot: ShotSpec) -> str:
    who = ",".join(shot.world_state_start.character_positions) or "-"
    line = spoken_text(shot)
    return f"{shot.shot_id} | {who} | {shot.primary_single_action[:70]}" + (f' | "{line[:60]}"' if line else "")


def _full(shot: ShotSpec) -> str:
    return (
        f"{shot.shot_id}: location={shot.world_state_start.active_location_id}; "
        f"in frame={', '.join(shot.world_state_start.character_positions) or 'nobody'}; "
        f"speaker={shot.speaking_character_id or 'none'}; {shot.duration_target_sec:.0f}s; "
        f"framing={shot.camera_framing_and_lens}; camera={shot.camera_movement}\n"
        f"  action: {shot.primary_single_action}\n  line: {spoken_text(shot) or '(silent)'}\n"
        f"  during: {shot.progression_during}\n  end: {shot.progression_end}"
    )


def _history(log: list[dict[str, Any]], project: EpisodeProject) -> str:
    """Only the newest reading in full; older ones as one line."""
    shots = {s.shot_id: s for s in project.shots}
    newest = max((i for i, step in enumerate(log) if step["read"]), default=-1)
    parts = []
    for i, step in enumerate(log):
        if step["read"] and i == newest:
            parts.append("You read:\n" + "\n".join(_full(shots[sid]) for sid in step["read"] if sid in shots))
        elif step["read"]:
            parts.append(f"You read {len(step['read'])} shots earlier: {', '.join(step['read'])}")
        for result in step["results"]:
            parts.append(f"Edit {result['shot_id']}: {'applied' if result['ok'] else 'refused: ' + result['error']}")
    return "\n".join(parts)


class DirectorChat:
    def __init__(self, runner: StageRunner, store: Store) -> None:
        self._runner, self._store = runner, store
        self._tasks: dict[str, asyncio.Task[None]] = {}
        store.interrupt_running_operations()

    def operations(self, project_id: str) -> dict[str, Any]:
        self._runner.load(project_id)
        return {
            "operations": self._store.operations(project_id),
            "undo": [
                {"id": r["id"], "shot_id": r["shot_id"], "author": r["author"], "created_at": r["created_at"]}
                for r in self._store.revisions(project_id)
            ],
        }

    def send(self, project_id: str, directive: str, operation_id: str | None = None) -> dict[str, Any]:
        self._runner.load(project_id)
        operation_id = operation_id or uuid.uuid4().hex
        if not re.fullmatch(r"[\w\-]{1,64}", operation_id):
            raise StageError("Mã lệnh không hợp lệ")
        if self._active(project_id) and not self._store.operations(operation_id=operation_id):
            raise StageError("Đạo diễn đang làm lệnh trước, hãy dùng bẻ lái hoặc đợi xong")
        if self._store.create_operation(operation_id, project_id, directive, self._empty()):
            self._launch(operation_id)
        return self._get(operation_id)

    def steer(self, project_id: str, directive: str, operation_id: str | None = None) -> dict[str, Any]:
        """Drop what is running and continue with a changed instruction. Edits already made stay."""
        running = self._active(project_id)
        if running is None:
            return self.send(project_id, directive, operation_id)
        self._cancel(running["operation_id"])
        combined = f"{running['directive']}\n\nĐổi ý, ưu tiên điều này: {directive}"
        return self.send(project_id, combined, operation_id)

    def cancel(self, project_id: str) -> None:
        running = self._active(project_id)
        if running is None:
            raise StageError("Không có lệnh nào đang chạy")
        self._cancel(running["operation_id"])

    def resume(self, project_id: str, operation_id: str) -> dict[str, Any]:
        operation = self._get(operation_id)
        if operation["project_id"] != project_id or operation["status"] not in ("interrupted", "failed"):
            raise StageError("Lệnh này không ở trạng thái làm tiếp được")
        if self._active(project_id):
            raise StageError("Đạo diễn đang làm lệnh khác")
        self._store.save_operation(operation_id, "running", {**self._data(operation), "error": ""})
        self._launch(operation_id)
        return self._get(operation_id)

    # ---- inside -----------------------------------------------------------------------------

    @staticmethod
    def _empty() -> dict[str, Any]:
        return {"log": [], "reply": "", "remake": [], "error": ""}

    def _data(self, operation: dict[str, Any]) -> dict[str, Any]:
        return {key: operation[key] for key in self._empty()}

    def _get(self, operation_id: str) -> dict[str, Any]:
        found = self._store.operations(operation_id=operation_id)
        if not found:
            raise StageError("Không có lệnh này")
        return found[0]

    def _active(self, project_id: str) -> dict[str, Any] | None:
        return next((o for o in self._store.operations(project_id) if o["status"] == "running"), None)

    def _cancel(self, operation_id: str) -> None:
        # Stored first: the task checks it before every edit, even if it is stopped a moment later.
        self._store.save_operation(operation_id, "cancelled", self._data(self._get(operation_id)))
        if task := self._tasks.pop(operation_id, None):
            task.cancel()

    def _launch(self, operation_id: str) -> None:
        task = asyncio.create_task(self._run(operation_id))
        self._tasks[operation_id] = task
        task.add_done_callback(lambda _t: self._tasks.pop(operation_id, None))

    async def _run(self, operation_id: str) -> None:
        operation = self._get(operation_id)
        data = self._data(operation)
        try:
            for _ in range(MAX_STEPS):
                step = await ask_agy(
                    self._prompt(operation, data), DirectorStep, model=agy_model("director"), timeout_sec=300.0
                )
                if self._get(operation_id)["status"] != "running":
                    return
                project = self._runner.load(operation["project_id"])
                known = {s.shot_id for s in project.shots}
                results = [self._apply(operation["project_id"], edit) for edit in step.edits]
                data["log"].append(
                    {"read": [s for s in step.read_shots if s in known][:MAX_READ], "results": results}
                )
                data["reply"] = step.reply.strip()
                data["remake"] = [
                    {**s.model_dump(), "shot_ids": ids}
                    for s in step.remake
                    if (ids := [sid for sid in s.shot_ids if sid in known])
                ]
                refused = any(not r["ok"] for r in results)
                done = (step.finished and not refused) or not (step.read_shots or step.edits)
                self._store.save_operation(operation_id, "done" if done else "running", data)
                if done:
                    return
            data["reply"] += "\n(Đã hết số bước cho phép, lệnh có thể chưa xong hẳn.)"
            self._store.save_operation(operation_id, "done", data)
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            data["error"] = f"{type(exc).__name__}: {str(exc)[:300]}"
            self._store.save_operation(operation_id, "failed", data)

    def _apply(self, project_id: str, edit: ShotEdit) -> dict[str, Any]:
        changes = {name: text for name, text in edit.model_dump(exclude={"shot_id"}).items() if text.strip()}
        try:
            self._runner.edit_shot(project_id, edit.shot_id, changes, author="ai")
        except StageError as exc:
            return {"shot_id": edit.shot_id, "ok": False, "error": str(exc)}
        return {"shot_id": edit.shot_id, "ok": True, "error": "", "changed": sorted(changes)}

    def _prompt(self, operation: dict[str, Any], data: dict[str, Any]) -> str:
        project = self._runner.load(operation["project_id"])
        report = check_script(project)
        earlier = [
            f"User: {o['directive'][:300]}\nYou: {o['reply'][:300]}"
            for o in self._store.operations(operation["project_id"])
            if o["operation_id"] != operation["operation_id"] and o["reply"]
        ][-5:]
        issues = "\n".join(f"{i['shot_id']}: {i['message']}" for i in report["issues"][:40])
        return (
            "You are the director of this film, working on its script with the user. Read shots before you rewrite "
            "them. Change only what the instruction needs and keep the story consistent across cuts. Actions and "
            "lines are in English, describe only what a camera can see, and stay safe for an AI video generator. "
            "A line must be sayable within 15 seconds. You cannot generate images or video yourself; suggest it in "
            "`remake` only when an edited shot already had one or the user asks. Put real content into every field "
            "you use; this is not a planning task.\n\n"
            f"Film: {project.title}. {project.logline}\n"
            "Characters: " + "; ".join(f"{cid} = {c.name}" for cid, c in project.characters.items()) + "\n\n"
            "Shots (id | in frame | action | line), shortened:\n"
            + "\n".join(_overview_line(s) for s in project.shots)
            + (f"\n\nAutomatic script check:\n{issues}" if issues else "")
            + ("\n\nEarlier conversation:\n" + "\n".join(earlier) if earlier else "")
            + f"\n\nInstruction now:\n{operation['directive']}"
            + (f"\n\nDone so far for this instruction:\n{_history(data['log'], project)}" if data["log"] else "")
        )