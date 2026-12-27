"""Speak texts with Chatterbox, the most human voice of VoiceStudio. Run by VoiceStudio's own Python, on the graphics card.

Reads {"voice", "emotion", "follow", "jobs": [{"text", "output"}]} from standard input and writes <output>.wav and its word times
<output>.json. "voice" is a recording to sound like, or "" for the model's own voice; its pace is copied too.
"follow" is how closely the text is followed (cfg_weight): lower is calmer and slower.
Chatterbox sometimes drops or invents words, so every passage is listened to and recorded again until it says what is written.
"""

import difflib
import json
import re
import sys
from collections.abc import Callable
from pathlib import Path

import numpy as np
import soundfile as sf

REST, TAKES = 0.34, 5


def passages(text: str, size: int = 26) -> list[str]:
    """Sentences spoken in one breath of thought: the voice needs a few together to rise and fall like a storyteller."""
    out: list[str] = []
    for sentence in re.split(r"(?<=[.!?])\s+", text.strip()):
        if out and len(out[-1].split()) + len(sentence.split()) <= size:
            out[-1] += " " + sentence
        else:
            out.append(sentence)
    return out


def plain(text: str) -> list[str]:
    return re.sub(r"[^a-z0-9' ]", " ", text.lower()).split()


def speller(voice_studio: Path) -> Callable[[str], str]:
    """VoiceStudio's own writing-out of English numbers and symbols, so that a year or a range is not left to guesswork."""
    sys.path.append(str(voice_studio))  # appended: nothing there may hide an installed library
    try:
        from ctts.text.frontend import normalize_text_for_speech
    except ImportError:
        return lambda text: text  # an older VoiceStudio: speak the text as it is written
    return lambda text: normalize_text_for_speech(text, "en")


def after_the_end(wanted: list[str], heard: list[str]) -> int:
    """How many words the voice made up after the last word it should say."""
    blocks = [b for b in difflib.SequenceMatcher(None, wanted, heard, autojunk=False).get_matching_blocks() if b.size]
    if not blocks or blocks[-1].a + blocks[-1].size != len(wanted):
        return 0
    return len(heard) - blocks[-1].b - blocks[-1].size


def end_of_speech(loud: list[bool], last_word: int, quiet: int) -> int:
    """Where the sound may be cut: the first pause after the last word. The voice sometimes adds a breath or a murmur after it."""
    for i in range(last_word, len(loud) - quiet):
        if not any(loud[i : i + quiet]):
            return i + quiet // 2
    return len(loud)


def pauses(loud: list[bool], start: int, quiet: int = 14) -> list[int]:
    """Every place after `start` where speech stops, in steps of the loudness list."""
    found, i = [], max(1, start)
    while i < len(loud):
        if loud[i - 1] and not any(loud[i : i + quiet]):
            found.append(i)
            i += quiet
        i += 1
    return found


def chopped(peaks: list[float]) -> bool:
    """Speech fades out by itself. Still loud at the very end means a word was cut in half."""
    return bool(peaks) and max(peaks[-3:]) > 0.2


if __name__ == "__main__":
    import torch
    import torchaudio
    from chatterbox.mtl_tts import ChatterboxMultilingualTTS
    from faster_whisper import WhisperModel

    order = json.loads(sys.stdin.buffer.read())
    speaker = ChatterboxMultilingualTTS.from_pretrained(device="cuda" if torch.cuda.is_available() else "cpu")
    ears = WhisperModel("base.en", device="cpu", compute_type="int8", cpu_threads=4)
    emotion = float(order["emotion"])
    follow = float(order.get("follow") or (0.5 if emotion <= 0.5 else 0.3))
    if order["voice"]:
        speaker.prepare_conditionals(order["voice"], exaggeration=emotion)
    spell = speller(Path(sys.executable).parents[2])

    def said_as(text: str) -> list[str]:
        # the ear writes "1904" where the voice was given "nineteen oh four": compare both written out
        return plain(spell(text))

    for job in order["jobs"]:
        sound, words, at = [], [], 0.0
        for passage in passages(spell(job["text"])):
            best = None
            for seed in range(TAKES):
                torch.manual_seed(7 + seed)
                wave = speaker.generate(
                    passage, language_id="en", exaggeration=emotion, cfg_weight=follow, temperature=0.7
                ).cpu()  # fmt: skip
                spoken = wave.squeeze(0).numpy()
                loud = np.flatnonzero(np.abs(spoken) > 0.01)
                if not len(loud):
                    continue
                first, last = max(0, loud[0] - speaker.sr // 50), min(len(spoken), loud[-1] + speaker.sr // 15)
                spoken = spoken[first:last]
                small = torchaudio.functional.resample(torch.from_numpy(spoken.copy()), speaker.sr, 16000).numpy()
                heard = [w for part in ears.transcribe(small, language="en", word_timestamps=True)[0] for w in part.words or []]
                step = speaker.sr // 100
                if len(heard) > 1:
                    # The voice may say its last word twice ("Sony. So-"). Stop at the first pause where all is said.
                    loud = [bool(np.abs(spoken[i : i + step]).max() > 0.012) for i in range(0, len(spoken), step)]
                    for stop in pauses(loud, int(heard[-2].start * 100))[:-1]:
                        part = small[: stop * 160 + 800]
                        said = [w for s in ears.transcribe(part, language="en", word_timestamps=True)[0] for w in s.words or []]
                        if said_as(" ".join(w.word for w in said))[-2:] == plain(passage)[-2:]:
                            spoken, heard = spoken[: (stop + 5) * step], said
                            break
                extra = after_the_end(plain(passage), [" ".join(said_as(w.word)) for w in heard])
                if extra:  # words run on without a pause: cut where the made-up word begins
                    spoken = spoken[: int(max(heard[-extra - 1].end + 0.06, heard[-extra].start) * speaker.sr)]
                    heard = heard[:-extra]
                right = difflib.SequenceMatcher(None, plain(passage), said_as(" ".join(w.word for w in heard)), autojunk=False).ratio()
                if heard:
                    loud = [bool(np.abs(spoken[i : i + step]).max() > 0.012) for i in range(0, len(spoken), step)]
                    spoken = spoken[: end_of_speech(loud, max(0, int(heard[-1].end * 100) - 5), 14) * step]
                    # The last word carries the point of the passage: swallowed or missing, the take is no good.
                    if said_as(heard[-1].word)[-1:] != plain(passage)[-1:] or heard[-1].end - heard[-1].start < 0.16:
                        right -= 0.15
                    if chopped([float(np.abs(spoken[i : i + step]).max()) for i in range(0, len(spoken), step)][-6:]):
                        right -= 0.2
                if best is None or right > best[0]:
                    best = (right, spoken, heard)
                if right > 0.97:
                    break
            if best is None:
                sys.exit(f"no sound for: {passage}")
            print(f"{best[0]:.2f} {passage}", flush=True)
            words += [(w.word, at + w.start, at + w.end) for w in best[2]]
            sound += [best[1], np.zeros(int(speaker.sr * REST), np.float32)]
            at += (len(best[1]) + int(speaker.sr * REST)) / speaker.sr
        sf.write(job["output"] + ".wav", np.concatenate(sound), speaker.sr)
        with open(job["output"] + ".json", "w", encoding="utf-8") as times:
            json.dump(words, times)
        print(f"ready {job['output']}", flush=True)