"""Is the sound of a finished film really as long as its picture?"""

import json
import subprocess
from pathlib import Path

from backend.config import CONFIG


def lengths(film: Path) -> tuple[float, float]:
    """Seconds of picture and of sound really in the file; the length written in the header hides missing sound."""
    show = ["-show_entries", "stream=codec_type,duration,nb_frames,sample_rate,codec_name", "-of", "json", str(film)]
    found = subprocess.run([CONFIG.ffprobe_bin, "-v", "error", *show], check=True, capture_output=True, text=True).stdout
    streams = {s["codec_type"]: s for s in json.loads(found)["streams"]}
    sound = streams["audio"]
    seconds = int(sound["nb_frames"]) * 1024 / int(sound["sample_rate"]) if sound["codec_name"] == "aac" else float(sound["duration"])
    return float(streams["video"]["duration"]), seconds


def must_be_in_step(film: Path, expected: float) -> None:
    """Stop with an error rather than hand over a film whose voice and picture drift apart."""
    picture, sound = lengths(film)
    if abs(picture - sound) > 0.15 or abs(picture - expected) > 0.15:
        # Three finished films had the voice run up to 3 seconds ahead of the picture before anyone measured it.
        raise RuntimeError(f"tiếng và hình lệch nhau: hình {picture:.2f}s, tiếng {sound:.2f}s, đáng ra {expected:.2f}s")
