"""
Structured one-shot calls to the official Antigravity CLI (`agy`) in headless mode.

The CLI signs in with the user's own Antigravity account, so no API key is needed. The Python
SDK cannot do that: it requires GEMINI_API_KEY. Google's terms permit headless CLI use but
forbid taking the CLI's credentials out of it, so this module only ever launches the program.
"""

from __future__ import annotations

import asyncio
import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import TypeVar

import pydantic

DEFAULT_MODEL = "gemini-4-neon-high"

T = TypeVar("T", bound=pydantic.BaseModel)


class AgyCliError(RuntimeError):
    """The CLI could not produce a valid answer."""


def find_agy() -> str | None:
    """Path of the CLI: AGY_CLI_PATH, then PATH, then the default Windows install folder."""
    configured = (os.getenv("AGY_CLI_PATH") or "").strip()
    if configured:
        return configured if Path(configured).is_file() else None
    found = shutil.which("agy")
    if found:
        return found
    default = Path(os.getenv("LOCALAPPDATA") or "") / "agy" / "bin" / "agy.exe"
    return str(default) if default.is_file() else None


def agy_model(purpose: str) -> str:
    """Model for a purpose: AGY_<PURPOSE>_MODEL, then AGY_MODEL, then the default."""
    return (os.getenv(f"AGY_{purpose.upper()}_MODEL") or os.getenv("AGY_MODEL") or DEFAULT_MODEL).strip()


def _parse_result(stdout: str) -> dict:
    for line in reversed(stdout.splitlines()):
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(event, dict) and event.get("event") == "result":
            return event.get("result") or {}
    return {}


def _run(prompt: str, schema: type[T], files: list[tuple[Path, str]], model: str, timeout_sec: float) -> T:
    exe = find_agy()
    if exe is None:
        raise AgyCliError("agy CLI not found")

    # An empty throwaway folder in plan mode: the agent sees copies, never the real project.
    with tempfile.TemporaryDirectory(prefix="cstudio_agy_", ignore_cleanup_errors=True) as tmp:
        workdir = Path(tmp)
        schema_path = workdir / "answer_schema.json"
        schema_path.write_text(json.dumps(schema.model_json_schema()), encoding="utf-8")

        if files:
            listing = []
            for number, (source, description) in enumerate(files, 1):
                name = f"media_{number}{source.suffix.lower()}"
                shutil.copyfile(source, workdir / name)
                listing.append(f"- {workdir / name}: {description}")
            prompt += (
                "\n\nOpen every file below with your file viewing tool before answering. "
                "Do not run shell commands.\n" + "\n".join(listing)
            )

        # Plan mode otherwise writes a plan document before every answer, which is slow and can replace the answer.
        prompt += "\n\nThis is a question, not a coding task: write no plan, document or artifact. Give only the final structured answer."

        # stdin avoids the Windows command-line length limit and quoting problems.
        message = json.dumps({"event": "user", "message": {"content": prompt}}) + "\n"
        try:
            proc = subprocess.run(
                [
                    exe,
                    "--input-format", "stream-json",
                    "--output-format", "stream-json",
                    "--json-schema", str(schema_path),
                    "--model", model,
                    "--mode", "plan",
                    "--print-timeout", f"{int(timeout_sec)}s",
                ],
                input=message,
                capture_output=True,
                encoding="utf-8",
                errors="replace",
                cwd=workdir,
                timeout=timeout_sec + 15,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        except subprocess.TimeoutExpired as exc:
            raise AgyCliError(f"no answer within {int(timeout_sec)}s") from exc

    result = _parse_result(proc.stdout)
    if proc.returncode != 0 or result.get("status") != "SUCCESS":
        detail = result.get("error") or proc.stderr.strip()[-300:] or f"status={result.get('status')}"
        raise AgyCliError(f"exit {proc.returncode}: {detail}")
    answer = result.get("structured_output")
    if answer is None:
        raise AgyCliError("answer did not follow the schema")
    return schema.model_validate(answer)


async def ask_agy(
    prompt: str,
    schema: type[T],
    *,
    files: list[tuple[Path, str]] | None = None,
    model: str | None = None,
    timeout_sec: float = 240.0,
) -> T:
    """
    Ask the CLI once and return the validated answer; raises on any failure.

    Runs in a thread because asyncio subprocesses are unavailable on some Windows event loops.
    """
    return await asyncio.to_thread(_run, prompt, schema, files or [], model or DEFAULT_MODEL, timeout_sec)
