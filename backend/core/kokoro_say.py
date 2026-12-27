"""Speak texts with Kokoro. Run by VoiceStudio's own Python, which has the voices; on the CPU, so it never waits for the graphics card.

Reads {"voice", "speed", "jobs": [{"text", "output"}]} from standard input and writes <output>.wav and its word times <output>.json.
"""

import json
import re
import sys

import numpy as np
import soundfile as sf
import torch
from kokoro import KPipeline

RATE, REST = 24000, 0.3


def delivery(sentence: str) -> tuple[float, float]:
    """How fast to say a sentence, and how long to rest after it: short sentences carry the weight, and a question hangs."""
    count = len(sentence.split())
    pace = 0.86 if count <= 2 else 0.9 if count <= 5 else 0.96 if count <= 9 else 1.04
    return pace, REST + (0.22 if sentence.endswith("?") else 0.1 if count <= 5 else 0.0)


if __name__ == "__main__":
    order = json.loads(sys.stdin.buffer.read())
    torch.set_num_threads(6)
    speaker = KPipeline(lang_code=order["voice"][0], repo_id="hexgrad/Kokoro-82M", device="cpu")
    for job in order["jobs"]:
        sound, words, at = [], [], 0.0
        # One sentence at a time gives the pauses of someone telling a story.
        for sentence in re.split(r"(?<=[.!?])\s+", job["text"].strip()):
            pace, rest = delivery(sentence)
            for part in speaker(sentence, voice=order["voice"], speed=order["speed"] * pace):
                spoken = part.audio.numpy()
                # The voice leaves about half a second of silence around every sentence; only REST remains.
                loud = np.flatnonzero(np.abs(spoken) > 0.01)
                if not len(loud):
                    continue
                first, last = max(0, loud[0] - RATE // 50), min(len(spoken), loud[-1] + RATE // 20)
                spoken = spoken[first:last]
                start, length = at - first / RATE, len(spoken) / RATE
                for token in part.tokens or []:
                    if token.start_ts is not None and token.end_ts is not None and any(c.isalnum() for c in token.text):
                        words.append((token.text, max(at, start + token.start_ts), min(at + length, start + token.end_ts)))
                sound += [spoken, np.zeros(int(RATE * rest), np.float32)]
                at += length + int(RATE * rest) / RATE
        sf.write(job["output"] + ".wav", np.concatenate(sound), RATE)
        with open(job["output"] + ".json", "w", encoding="utf-8") as times:
            json.dump(words, times)
        print(f"ready {job['output']}", flush=True)