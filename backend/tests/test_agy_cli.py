"""The Antigravity CLI bridge and its two users: vision review and the AI screenwriter."""

from __future__ import annotations

import asyncio
import json
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pydantic
import pytest

from backend.core import agy_cli
from backend.core import dynamic_shortfilm_screenwriter as writer
from backend.tests.test_vision_content_review import VERDICT, director, inspect, video  # noqa: F401


class Answer(pydantic.BaseModel):
    word: str


def fake_cli(monkeypatch, *, result=None, returncode=0, stderr="", raises=None):
    calls = []

    def run(args, **kwargs):
        calls.append(SimpleNamespace(args=args, files=sorted(p.name for p in Path(kwargs["cwd"]).iterdir()), **kwargs))
        if raises:
            raise raises
        lines = [json.dumps({"event": "init"})]
        if result is not None:
            lines.append(json.dumps({"event": "result", "result": result}))
        return SimpleNamespace(returncode=returncode, stdout="\n".join(lines), stderr=stderr)

    monkeypatch.setattr(agy_cli, "find_agy", lambda: "agy.exe")
    monkeypatch.setattr(agy_cli.subprocess, "run", run)
    return calls


def ask(**kwargs):
    return asyncio.run(agy_cli.ask_agy("prompt \"quoted\" ế", Answer, **kwargs))


def test_returns_validated_answer_and_never_exposes_the_project(monkeypatch, tmp_path):
    source = tmp_path / "shot.mp4"
    source.write_bytes(b"x")
    calls = fake_cli(monkeypatch, result={"status": "SUCCESS", "structured_output": {"word": "hi"}})
    assert ask(files=[(source, "the shot")], model="m").word == "hi"
    call = calls[0]
    assert call.files == ["answer_schema.json", "media_1.mp4"]
    assert Path(call.cwd) != tmp_path and not Path(call.cwd).exists()
    assert call.args[call.args.index("--mode") + 1] == "plan"
    assert call.args[call.args.index("--model") + 1] == "m"
    assert "--dangerously-skip-permissions" not in call.args
    content = json.loads(call.input)["message"]["content"]
    assert content.startswith("prompt \"quoted\" ế") and "media_1.mp4: the shot" in content


@pytest.mark.parametrize(
    ("kwargs", "message"),
    [
        ({"result": {"status": "ERROR", "error": "quota exhausted"}, "returncode": 1}, "quota exhausted"),
        ({"returncode": 1, "stderr": "authentication required"}, "authentication required"),
        ({"result": {"status": "SUCCESS", "response": "chatty"}}, "schema"),
        ({"raises": subprocess.TimeoutExpired("agy", 1)}, "no answer within"),
    ],
)
def test_failures_raise_with_the_reason(monkeypatch, kwargs, message):
    fake_cli(monkeypatch, **kwargs)
    with pytest.raises(agy_cli.AgyCliError, match=message):
        ask()


def test_model_can_be_overridden_per_purpose(monkeypatch):
    for name in ("AGY_MODEL", "AGY_VISION_MODEL"):
        monkeypatch.delenv(name, raising=False)
    assert agy_cli.agy_model("vision") == agy_cli.DEFAULT_MODEL
    monkeypatch.setenv("AGY_MODEL", "all")
    monkeypatch.setenv("AGY_VISION_MODEL", "eyes")
    assert (agy_cli.agy_model("vision"), agy_cli.agy_model("writer")) == ("eyes", "all")


def test_vision_review_uses_cli_without_any_key(director, video, monkeypatch):  # noqa: F811
    monkeypatch.delenv("GEMINI_API_KEY")
    monkeypatch.setattr("backend.core.agy_director.find_agy", lambda: "agy.exe")
    calls = fake_cli(monkeypatch, result={"status": "SUCCESS", "structured_output": VERDICT})
    report = inspect(director, video)
    assert report.content_reviewed and report.qc_engine == "antigravity_cli"
    assert len(calls) == 1


def test_screenwriter_failure_is_announced(monkeypatch, tmp_path):
    fake_cli(monkeypatch, result={"status": "ERROR", "error": "quota exhausted"}, returncode=1)
    events = []

    async def notify(event_type, message):
        events.append((event_type, message))

    project = asyncio.run(
        writer.architect_dynamic_shortfilm_episode(
            project_id="t",
            concept_prompt="a baker inherits a lighthouse",
            episode_title=None,
            shot_count=12,
            project_dir=tmp_path,
            notify=notify,
        )
    )
    assert project.shots
    assert events[0][0] == "screenwriter_fallback_template" and "quota exhausted" in events[0][1]
