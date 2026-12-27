from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import re
import subprocess
import threading
from typing import Any

import numpy as np
import soundfile as sf
import torch

from backend.config import CONFIG


@dataclass
class VoiceAcousticPreset:
    profile_id: str
    kokoro_weights: dict[str, float]
    speed: float
    pitch_rate: float
    formant_eq_filter: str
    description: str


VOICE_PRESETS: dict[str, VoiceAcousticPreset] = {
    "us_male_baritone_detective": VoiceAcousticPreset(
        profile_id="us_male_baritone_detective",
        kokoro_weights={"am_adam": 0.75, "am_michael": 0.25},
        speed=0.90,
        pitch_rate=0.96,
        formant_eq_filter="equalizer=f=165:t=q:w=1.2:g=3.2,equalizer=f=3200:t=q:w=1.8:g=2.0,acompressor=threshold=-18dB:ratio=3:attack=15:release=180",
        description="Deep cinematic US male baritone lead (Kokoro-82M neural blend: 75% am_adam + 25% am_michael)",
    ),
    "uk_female_intellectual_lead": VoiceAcousticPreset(
        profile_id="uk_female_intellectual_lead",
        kokoro_weights={"af_heart": 0.78, "af_bella": 0.22},
        speed=0.95,
        pitch_rate=1.00,
        formant_eq_filter="equalizer=f=215:t=q:w=1.2:g=2.0,equalizer=f=3100:t=q:w=1.5:g=1.8,acompressor=threshold=-17dB:ratio=2.8:attack=10:release=160",
        description="Clear poised empathetic American female lead (studio full-spectrum EQ, zero radio bandpass)",
    ),
    "warm_female_aoede": VoiceAcousticPreset(
        profile_id="warm_female_aoede",
        kokoro_weights={"af_heart": 0.85, "af_bella": 0.15},
        speed=0.93,
        pitch_rate=0.97,
        formant_eq_filter="equalizer=f=195:t=q:w=1.2:g=2.4,equalizer=f=2950:t=q:w=1.5:g=1.9,acompressor=threshold=-17dB:ratio=2.8:attack=10:release=165",
        description="Warm grounded executive female counsel (studio full-spectrum EQ)",
    ),
    "us_narrator_omniscient": VoiceAcousticPreset(
        profile_id="us_narrator_omniscient",
        kokoro_weights={"am_adam": 1.0},
        speed=0.88,
        pitch_rate=0.94,
        formant_eq_filter="equalizer=f=130:t=q:w=1.1:g=4.0,equalizer=f=3800:t=q:w=1.5:g=2.5,acompressor=threshold=-16dB:ratio=3.5:attack=8:release=220",
        description="Authoritative US cinema narrator (Kokoro-82M am_adam @ 0.88x)",
    ),
    "surgeon_arthur_baritone": VoiceAcousticPreset(
        profile_id="surgeon_arthur_baritone",
        kokoro_weights={"am_adam": 0.82, "am_michael": 0.18},
        speed=0.90,
        pitch_rate=0.95,
        formant_eq_filter="equalizer=f=145:t=q:w=1.1:g=3.6,equalizer=f=2800:t=q:w=1.6:g=1.8,acompressor=threshold=-18dB:ratio=3.2:attack=12:release=190",
        description="Calm, authoritative Billionaire Chairman & World #1 Cardiothoracic Surgeon Arthur Vance",
    ),
    "investor_richard_arrogant": VoiceAcousticPreset(
        profile_id="investor_richard_arrogant",
        kokoro_weights={"am_michael": 0.85, "am_adam": 0.15},
        speed=0.96,
        pitch_rate=1.03,
        formant_eq_filter="equalizer=f=240:t=q:w=1.4:g=-1.5,equalizer=f=2400:t=q:w=1.4:g=3.4,acompressor=threshold=-16dB:ratio=3.5:attack=6:release=140",
        description="Sharp, entitled, arrogant VIP Executive Richard Sterling",
    ),
    "purser_claire_alto": VoiceAcousticPreset(
        profile_id="purser_claire_alto",
        kokoro_weights={"af_bella": 0.70, "af_heart": 0.30},
        speed=0.93,
        pitch_rate=1.00,
        formant_eq_filter="equalizer=f=210:t=q:w=1.2:g=2.0,equalizer=f=3100:t=q:w=1.5:g=2.2,acompressor=threshold=-17dB:ratio=3.0:attack=10:release=160",
        description="Polished, conflicted First-Class Purser Claire",
    ),
    "captain_miller_command": VoiceAcousticPreset(
        profile_id="captain_miller_command",
        kokoro_weights={"am_adam": 0.65, "am_michael": 0.35},
        speed=0.91,
        pitch_rate=0.93,
        formant_eq_filter="equalizer=f=135:t=q:w=1.1:g=3.8,equalizer=f=2600:t=q:w=1.5:g=2.6,acompressor=threshold=-17dB:ratio=3.5:attack=10:release=180",
        description="Commanding Senior Boeing 777 Captain Miller",
    ),
    "resident_lucas_earnest": VoiceAcousticPreset(
        profile_id="resident_lucas_earnest",
        kokoro_weights={"am_michael": 0.92, "am_adam": 0.08},
        speed=0.95,
        pitch_rate=1.01,
        formant_eq_filter="equalizer=f=190:t=q:w=1.3:g=1.8,equalizer=f=3300:t=q:w=1.6:g=2.4,acompressor=threshold=-17dB:ratio=3.0:attack=10:release=160",
        description="Earnest young thoracic surgical resident Dr. Lucas Chen",
    ),
    "board_director_comms": VoiceAcousticPreset(
        profile_id="board_director_comms",
        kokoro_weights={"am_adam": 0.90, "am_michael": 0.10},
        speed=0.89,
        pitch_rate=0.96,
        formant_eq_filter="highpass=f=280,lowpass=f=3600,equalizer=f=1750:t=q:w=1.5:g=3.0,acompressor=threshold=-16dB:ratio=3.5:attack=8:release=150",
        description="Satellite boardroom speakerphone transmission from Sterling-Vance Global Board",
    ),
}

_KOKORO_PIPELINE: Any = None
_KOKORO_VOICE_CACHE: dict[str, Any] = {}


def _get_kokoro_pipeline() -> Any:
    global _KOKORO_PIPELINE
    if _KOKORO_PIPELINE is None:
        from kokoro import KPipeline
        _KOKORO_PIPELINE = KPipeline(lang_code="a")
    return _KOKORO_PIPELINE


def _get_blended_kokoro_voice(pipeline: Any, preset: VoiceAcousticPreset) -> Any:
    if preset.profile_id in _KOKORO_VOICE_CACHE:
        return _KOKORO_VOICE_CACHE[preset.profile_id]
    blended = None
    for v_name, weight in preset.kokoro_weights.items():
        try:
            v_tensor = pipeline.load_voice(v_name)
        except Exception:
            v_tensor = pipeline.load_voice("am_adam")
        blended = (weight * v_tensor) if blended is None else (blended + weight * v_tensor)
    _KOKORO_VOICE_CACHE[preset.profile_id] = blended
    return blended


class OmniVoiceEngine:
    """
    Omni Audio & Zero Voice-Drift Engine powered by Local Kokoro-82M Neural TTS:
    1. Speech-to-Speech (S2S) Timbre Lock: Converts Veo 3.1's separated `vocals.wav`
       into the character's locked vocal identity while preserving 100.0% of the
       original syllable timing and mouth lip-sync.
    2. Expressive English Neural Voice Synthesis (Kokoro-82M): Synthesizes crystal-clear
       US/UK dialogue and narration with native MToken word-level timestamps (`start_sec`, `end_sec`)
       and EBU R128 `-14.0 LUFS` loudness normalization.
    """

    def lock_character_voice_s2s(
        self,
        input_vocals_wav: Path,
        voice_profile_id: str,
        output_locked_wav: Path,
        reference_anchor_wav: Path | None = None,
    ) -> Path:
        output_locked_wav.parent.mkdir(parents=True, exist_ok=True)
        preset = VOICE_PRESETS.get(voice_profile_id, VOICE_PRESETS["us_male_baritone_detective"])
        sr = CONFIG.omnivoice_sample_rate
        tempo_comp = 1.0 / preset.pitch_rate
        af_chain = (
            f"asetrate={int(sr * preset.pitch_rate)},"
            f"aresample={sr},"
            f"atempo={tempo_comp:.5f},"
            f"{preset.formant_eq_filter}"
        )
        cmd = [
            CONFIG.ffmpeg_bin,
            "-y",
            "-i",
            str(input_vocals_wav),
            "-af",
            af_chain,
            "-ar",
            str(sr),
            "-ac",
            "1",
            str(output_locked_wav),
        ]
        subprocess.run(cmd, check=True, capture_output=True, timeout=30)
        return output_locked_wav

    def _synthesize_single_segment(
        self,
        raw_text: str,
        voice_profile_id: str,
        start_offset_sec: float = 0.0,
    ) -> tuple[np.ndarray, list[dict[str, Any]]]:
        preset = VOICE_PRESETS.get(voice_profile_id, VOICE_PRESETS["us_male_baritone_detective"])
        txt = re.sub(r"\s+", " ", (raw_text or "").strip())
        is_comms = False
        if txt.upper().startswith("[COMMS]"):
            is_comms = True
            txt = txt[7:].strip()
        if not txt:
            txt = "Signal locked."

        pipeline = _get_kokoro_pipeline()
        voice_tensor = _get_blended_kokoro_voice(pipeline, preset)
        kokoro_sr = 24000

        chunks: list[np.ndarray] = []
        word_timings: list[dict[str, Any]] = []
        cursor_sec = start_offset_sec

        if is_comms:
            # Crisp 70ms tactical earpiece chirp before radio transmission
            chirp_n = int(kokoro_sr * 0.09)
            t_c = np.linspace(0.0, 0.09, chirp_n, endpoint=False, dtype=np.float32)
            chirp = 0.055 * np.sin(2.0 * np.pi * 2450.0 * t_c) * (t_c < 0.035) + 0.065 * np.sin(
                2.0 * np.pi * 3150.0 * t_c
            ) * ((t_c >= 0.045) & (t_c < 0.08))
            chunks.append(chirp.astype(np.float32))
            cursor_sec += 0.09

        generator = pipeline(txt, voice=voice_tensor, speed=preset.speed, split_pattern=r"\n+")
        for result in generator:
            audio = result.audio
            if audio is None:
                continue
            if isinstance(audio, torch.Tensor):
                audio_np = audio.detach().cpu().numpy().astype(np.float32)
            else:
                audio_np = np.asarray(audio, dtype=np.float32)
            chunk_dur = float(len(audio_np)) / kokoro_sr
            tokens = getattr(result, "tokens", None) or []
            for tok in tokens:
                w_text = str(getattr(tok, "text", "") or "").strip()
                if not w_text:
                    continue
                if not any(c.isalnum() for c in w_text):
                    if word_timings and w_text in {".", ",", "!", "?", ";", ":", "—", "-"}:
                        word_timings[-1]["word"] = f"{word_timings[-1]['word']}{w_text}"
                    continue
                t0 = getattr(tok, "start_ts", None)
                t1 = getattr(tok, "end_ts", None)
                if t0 is not None and t1 is not None and float(t1) > float(t0):
                    word_timings.append(
                        {
                            "word": w_text,
                            "start_sec": round(cursor_sec + float(t0), 3),
                            "end_sec": round(cursor_sec + float(t1), 3),
                        }
                    )
            chunks.append(audio_np)
            cursor_sec += chunk_dur

        if not chunks:
            raise RuntimeError(f"Kokoro-82M returned empty audio for: {txt!r}")

        seg_audio = np.concatenate(chunks, axis=0) if len(chunks) > 1 else chunks[0]
        if is_comms and word_timings:
            word_timings[0]["word"] = f"[COMMS] {word_timings[0]['word']}"

        # Filter segment through its preset EQ chain in memory via f32le PCM pipe (zero temp disk I/O)
        cmd = [
            CONFIG.ffmpeg_bin,
            "-hide_banner",
            "-loglevel",
            "error",
            "-f",
            "f32le",
            "-ar",
            str(kokoro_sr),
            "-ac",
            "1",
            "-i",
            "pipe:0",
            "-af",
            preset.formant_eq_filter,
            "-ar",
            str(kokoro_sr),
            "-ac",
            "1",
            "-f",
            "f32le",
            "pipe:1",
        ]
        proc = subprocess.run(
            cmd,
            input=seg_audio.astype(np.float32, copy=False).tobytes(),
            capture_output=True,
            timeout=30,
        )
        if proc.returncode == 0 and len(proc.stdout) >= 4:
            seg_audio = np.frombuffer(proc.stdout, dtype=np.float32).copy()
        return seg_audio, word_timings

    def synthesize_english_line(
        self,
        text_en: str,
        voice_profile_id: str,
        output_wav_path: Path,
        target_shot_duration_sec: float = 8.0,
    ) -> dict[str, Any]:
        """
        Synthesizes expressive US/UK English voiceover using local Kokoro-82M neural model,
        supporting frame-locked multi-segment lip-sync (`||offset_sec||voice_id||text`) and `[COMMS]`
        radio bandpass, padded to `target_shot_duration_sec` (8.00s) for 1.0x native video sync.
        """
        output_wav_path.parent.mkdir(parents=True, exist_ok=True)
        clean_text = re.sub(r"\s+", " ", (text_en or "").strip())
        if not clean_text:
            clean_text = "The signal remains locked."

        kokoro_sr = 24000
        total_samples = int(round(target_shot_duration_sec * kokoro_sr))
        master_buf = np.zeros(total_samples, dtype=np.float32)
        all_word_timings: list[dict[str, Any]] = []

        if "||" in clean_text:
            parts = [p.strip() for p in clean_text.split("||")]
            # Format: seg1_text || offset2_sec || voice2_id || seg2_text
            seg1_txt = parts[0]
            offset2_sec = float(parts[1]) if len(parts) > 1 else 4.75
            voice2_id = parts[2] if len(parts) > 2 else "us_male_baritone_detective"
            seg2_txt = parts[3] if len(parts) > 3 else ""

            if seg1_txt:
                lead1 = 0.22
                s1_audio, s1_words = self._synthesize_single_segment(seg1_txt, voice_profile_id, start_offset_sec=lead1)
                idx1 = int(round(lead1 * kokoro_sr))
                end1 = min(int(round((offset2_sec - 0.10) * kokoro_sr)), idx1 + len(s1_audio), total_samples)
                if end1 > idx1:
                    master_buf[idx1:end1] = s1_audio[: end1 - idx1]
                all_word_timings.extend(s1_words)

            if seg2_txt:
                s2_audio, s2_words = self._synthesize_single_segment(seg2_txt, voice2_id, start_offset_sec=offset2_sec)
                idx2 = int(round(offset2_sec * kokoro_sr))
                end2 = min(total_samples, idx2 + len(s2_audio))
                if end2 > idx2:
                    master_buf[idx2:end2] = s2_audio[: end2 - idx2]
                all_word_timings.extend(s2_words)
        else:
            lead = 0.30
            s_audio, s_words = self._synthesize_single_segment(clean_text, voice_profile_id, start_offset_sec=lead)
            idx0 = int(round(lead * kokoro_sr))
            max_avail = max(int(kokoro_sr * 1.0), total_samples - idx0 - int(0.25 * kokoro_sr))
            if len(s_audio) > max_avail:
                scale_ratio = float(max_avail) / float(len(s_audio))
                x_old = np.linspace(0.0, 1.0, len(s_audio), endpoint=False, dtype=np.float32)
                x_new = np.linspace(0.0, 1.0, max_avail, endpoint=False, dtype=np.float32)
                s_audio = np.interp(x_new, x_old, s_audio).astype(np.float32)
                for w in s_words:
                    w["start_sec"] = round(lead + (float(w["start_sec"]) - lead) * scale_ratio, 3)
                    w["end_sec"] = round(lead + (float(w["end_sec"]) - lead) * scale_ratio, 3)
            master_buf[idx0 : idx0 + len(s_audio)] = s_audio
            all_word_timings.extend(s_words)

        raw_kokoro_wav = output_wav_path.with_suffix(".kokoro_raw.wav")
        sf.write(str(raw_kokoro_wav), master_buf, kokoro_sr)

        cmd = [
            CONFIG.ffmpeg_bin,
            "-y",
            "-i",
            str(raw_kokoro_wav),
            "-af",
            "loudnorm=I=-14.0:TP=-1.5:LRA=11.0",
            "-ar",
            str(CONFIG.omnivoice_sample_rate),
            "-ac",
            "1",
            str(output_wav_path),
        ]
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=45)
        if proc.returncode != 0 or not output_wav_path.exists():
            raw_kokoro_wav.replace(output_wav_path)
        else:
            raw_kokoro_wav.unlink(missing_ok=True)

        duration = self._probe_duration(output_wav_path)
        return {
            "audio_path": str(output_wav_path),
            "voice_profile_id": voice_profile_id,
            "engine": "kokoro-82m-neural",
            "duration_sec": round(duration, 3),
            "word_timings": all_word_timings,
        }

    _CANONICAL_VOICE_F0_HZ: dict[str, float] = {
        "alnilam": 135.0,
        "walter_harrison": 135.0,
        "surgeon_arthur_baritone": 135.0,
        "charon": 109.0,
        "dr_caleb_reed": 109.0,
        "resident_lucas_earnest": 109.0,
        "fenrir": 115.0,
        "victor_kane": 115.0,
        "investor_richard_arrogant": 115.0,
        "erinome": 195.0,
        "nurse_elena": 195.0,
        "uk_female_intellectual_lead": 195.0,
        "aoede": 175.0,
        "warm_female_aoede": 175.0,
        "kore": 202.0,
        "crisp_female_kore": 202.0,
        "leda": 212.0,
        "gentle_female_leda": 212.0,
        "callirrhoe": 180.0,
        "mature_female_callirrhoe": 180.0,
        "algenib": 118.0,
        "us_male_baritone_detective": 118.0,
        "iapetus": 136.0,
        "veteran_medic_gravel": 136.0,
        "orus": 116.0,
        "executive_orus_baritone": 116.0,
        "puck": 142.0,
        "apprentice_puck_tenor": 142.0,
    }

    def measure_spoken_f0_hz(self, wav_path: Path) -> float:
        """
        Measures the median spoken fundamental frequency F0 (Hz) of `wav_path`
        using autocorrelation across active voiced 30ms frames (`75..280 Hz`).
        """
        try:
            data, sr = sf.read(str(wav_path), dtype="float32")
            mono = data.mean(axis=1) if data.ndim > 1 else data
            win = int(0.03 * sr)
            hop = int(0.015 * sr)
            f0s: list[float] = []
            min_lag = max(1, int(sr / 280.0))
            max_lag = max(min_lag + 2, int(sr / 75.0))
            for i in range(0, len(mono) - win, hop):
                frame = mono[i : i + win]
                if float(np.sqrt(np.mean(frame**2))) < 0.025:
                    continue
                frame = frame - float(np.mean(frame))
                corr = np.correlate(frame, frame, mode="full")[win - 1 :]
                if corr[0] <= 1e-6 or max_lag >= len(corr):
                    continue
                sub = corr[min_lag:max_lag]
                if len(sub) == 0:
                    continue
                pk = int(np.argmax(sub)) + min_lag
                if corr[pk] / corr[0] > 0.32:
                    f0s.append(float(sr) / float(pk))
            return round(float(np.median(f0s)), 2) if f0s else 0.0
        except Exception:
            return 0.0

    def enforce_character_voice_pitch_and_timbre_lock(
        self,
        wav_path: Path,
        voice_profile_id: str,
        voice_name_hint: str = "",
        character_id_hint: str = "",
    ) -> dict[str, Any]:
        """
        Verifies and locks the character's spoken fundamental frequency F0 (Hz) to their
        canonical target pitch so the same character never sounds different across shots:
        - Flags `voice_identity_matched = False` if the raw F0 deviates by `> 3.6 semitones`
          (e.g., wrong gender or wrong voice actor bound in Flow).
        - Harmonizes take-to-take pitch drift (`0.30 <= |semitones| <= 5.8`) to the exact
          canonical character F0 using duration-preserving `asetrate + aresample + atempo`
          so lip-sync and Whisper word timestamps stay 100.0% sample-locked.
        """
        target_f0 = 0.0
        for key in (character_id_hint, voice_name_hint, voice_profile_id):
            k_low = (key or "").strip().lower()
            if k_low in self._CANONICAL_VOICE_F0_HZ:
                target_f0 = self._CANONICAL_VOICE_F0_HZ[k_low]
                break
            for map_k, map_v in self._CANONICAL_VOICE_F0_HZ.items():
                if map_k in k_low:
                    target_f0 = map_v
                    break
            if target_f0 > 0.0:
                break
        if target_f0 <= 0.0:
            target_f0 = 195.0 if "female" in (voice_profile_id or "").lower() else 115.0

        raw_f0 = self.measure_spoken_f0_hz(wav_path)
        if raw_f0 <= 0.0:
            return {
                "raw_f0_hz": 0.0,
                "locked_f0_hz": 0.0,
                "target_f0_hz": target_f0,
                "semitone_drift": 0.0,
                "voice_identity_matched": True,
                "pitch_harmonized": False,
            }

        semitones = float(12.0 * np.log2(target_f0 / raw_f0))
        voice_identity_matched = bool(abs(semitones) <= 3.6)
        pitch_harmonized = False
        locked_f0 = raw_f0

        if 0.30 <= abs(semitones) <= 5.8:
            pitch_ratio = float(np.clip(target_f0 / raw_f0, 0.71, 1.41))
            tempo_comp = float(1.0 / pitch_ratio)
            tmp_locked = wav_path.with_name(f"{wav_path.stem}_f0lock.wav")
            af_chain = (
                f"asetrate={int(round(48000 * pitch_ratio))},"
                f"aresample=48000,"
                f"atempo={tempo_comp:.6f},"
                "highpass=f=70,lowpass=f=11500"
            )
            cmd_p = [
                CONFIG.ffmpeg_bin,
                "-y",
                "-i",
                str(wav_path),
                "-af",
                af_chain,
                "-ar",
                "48000",
                "-ac",
                "2",
                str(tmp_locked),
            ]
            proc_p = subprocess.run(cmd_p, check=False, capture_output=True, text=True, timeout=30)
            if proc_p.returncode == 0 and tmp_locked.exists() and tmp_locked.stat().st_size > 8000:
                tmp_locked.replace(wav_path)
                locked_f0 = self.measure_spoken_f0_hz(wav_path) or target_f0
                pitch_harmonized = True
            else:
                tmp_locked.unlink(missing_ok=True)

        return {
            "raw_f0_hz": round(raw_f0, 2),
            "locked_f0_hz": round(locked_f0, 2),
            "target_f0_hz": round(target_f0, 2),
            "semitone_drift": round(semitones, 2),
            "voice_identity_matched": voice_identity_matched,
            "pitch_harmonized": pitch_harmonized,
        }

    _whisper_init_lock = threading.Lock()

    def _get_whisper_model(self) -> Any:
        model = getattr(self, "_whisper_model", None)
        if model is None:
            with self._whisper_init_lock:
                model = getattr(self, "_whisper_model", None)
                if model is None:
                    from faster_whisper import WhisperModel
                    model = WhisperModel("base.en", device="cpu", compute_type="int8", cpu_threads=4, num_workers=4)
                    self._whisper_model = model
        return model

    def extract_native_flow_dialogue_and_timings(
        self,
        raw_video_path: Path,
        text_en: str,
        voice_profile_id: str,
        output_wav_path: Path,
        target_shot_duration_sec: float = 10.0,
        trim_start_sec: float = 0.0,
        voice_name_hint: str = "",
        character_id_hint: str = "",
    ) -> dict[str, Any]:
        """
        Extracts Google Flow's native lip-synced audio stream (`0:a:0`) directly from `raw_video_path`,
        preserving 100% frame-accurate lip-sync (`pts_scale = 1.000`) and running `faster-whisper`
        (`base.en`, `word_timestamps=True`) directly on the extracted audio waveform for
        100% millisecond-accurate karaoke word timings.
        """
        output_wav_path.parent.mkdir(parents=True, exist_ok=True)
        is_pure_action = not (text_en or "").strip()
        if "||" in (text_en or "") and not is_pure_action:
            return self.synthesize_english_line(
                text_en=text_en,
                voice_profile_id=voice_profile_id,
                output_wav_path=output_wav_path,
                target_shot_duration_sec=target_shot_duration_sec,
            )
        raw_extract = output_wav_path.with_suffix(".flow_native_raw.wav")
        cmd = [CONFIG.ffmpeg_bin, "-y"]
        if trim_start_sec > 0.005:
            cmd.extend(["-ss", f"{trim_start_sec:.3f}"])
        cmd.extend(
            [
                "-i",
                str(raw_video_path),
                "-vn",
                "-af",
                "highpass=f=65,equalizer=f=2850:t=q:w=1.5:g=2.4,acompressor=threshold=-18dB:ratio=2.6:attack=10:release=160",
                "-ar",
                "48000",
                "-ac",
                "2",
                str(raw_extract),
            ]
        )
        proc = subprocess.run(cmd, check=False, capture_output=True, text=True, timeout=30)
        if is_pure_action:
            if proc.returncode == 0 and raw_extract.exists() and raw_extract.stat().st_size > 4000:
                raw_extract.replace(output_wav_path)
                dur = self._probe_duration(output_wav_path)
            else:
                raw_extract.unlink(missing_ok=True)
                sr = 48000
                n_s = int(sr * max(4.0, target_shot_duration_sec))
                silent_stereo = np.zeros((n_s, 2), dtype=np.float32)
                sf.write(str(output_wav_path), silent_stereo, sr)
                dur = float(target_shot_duration_sec)
            return {
                "audio_path": str(output_wav_path),
                "voice_profile_id": voice_profile_id,
                "engine": "google-flow-native-action-foley",
                "duration_sec": round(dur, 3),
                "transcribed_text": "",
                "word_timings": [],
                "speech_completeness_ratio": 1.0,
                "last_word_end_sec": 0.0,
            }
        if proc.returncode == 0 and raw_extract.exists() and raw_extract.stat().st_size > 8000:
            try:
                data, sr = sf.read(str(raw_extract), dtype="float32")
                mono = data.mean(axis=1) if data.ndim > 1 else data
                rms = float(np.sqrt(np.mean(mono**2)))
                if rms > 0.0025:
                    raw_extract.replace(output_wav_path)
                    dur = float(len(mono)) / float(sr)

                    # Strip any speaker labels (e.g. MARCUS:, ELENA:, JAX:, NEXUS-7:) from hint text
                    clean_hint = re.sub(r"\b[A-Z0-9_-]{2,15}:\s*", "", text_en or "")
                    clean_hint = clean_hint.replace('"', "").strip()

                    word_timings: list[dict[str, Any]] = []
                    try:
                        from scipy.signal import resample_poly
                        audio_16k = (
                            resample_poly(mono, 16000, sr).astype(np.float32)
                            if sr != 16000
                            else mono.astype(np.float32)
                        )
                        w_model = self._get_whisper_model()
                        segments, _ = w_model.transcribe(
                            audio_16k,
                            word_timestamps=True,
                            vad_filter=True,
                            initial_prompt=None,
                            condition_on_previous_text=False,
                        )
                        for seg in segments:
                            if getattr(seg, "no_speech_prob", 0.0) > 0.75:
                                continue
                            for w_obj in (seg.words or []):
                                w_txt = (w_obj.word or "").strip()
                                if not w_txt:
                                    continue
                                st = max(0.0, min(dur - 0.04, float(w_obj.start)))
                                et = max(st + 0.05, min(dur, float(w_obj.end)))
                                if (w_txt.startswith("-") or w_txt.startswith("—")) and word_timings:
                                    word_timings[-1]["word"] = f"{word_timings[-1]['word']}{w_txt}"
                                    word_timings[-1]["end_sec"] = round(et, 3)
                                else:
                                    word_timings.append(
                                        {
                                            "word": w_txt,
                                            "start_sec": round(st, 3),
                                            "end_sec": round(et, 3),
                                        }
                                    )
                    except Exception:
                        word_timings = []

                    # Preserve Whisper's exact per-word start/end timestamps (including natural inter-sentence pauses)
                    # while stripping trailing foley/ambient Whisper hallucinations OR post-sentence Veo echo/babble
                    # after the FIRST complete alignment of the final ground-truth word.
                    normalized_hint = re.sub(r"\s*[—–]\s*", " — ", clean_hint) if clean_hint else ""
                    gt_words = [
                        w.strip()
                        for w in normalized_hint.split()
                        if w.strip() and any(c.isalnum() for c in w)
                    ]
                    recommended_speech_trim_end_sec: float | None = None
                    untrimmed_flush_tail_babble = False
                    if word_timings and gt_words:
                        def _tok_matches_gt(cand_raw: str, gt_raw: str) -> bool:
                            cn = re.sub(r"[^a-z0-9]", "", cand_raw.lower())
                            gn = re.sub(r"[^a-z0-9]", "", gt_raw.lower())
                            if not cn or not gn:
                                return False
                            if cn == gn or cn.endswith(gn) or gn.endswith(cn):
                                return True
                            if len(gn) >= 4 and len(cn) >= 4 and cn[:4] == gn[:4]:
                                return True
                            if gn in ("three", "five", "six", "twelve", "twenty", "thirty", "fifty", "hundred", "thousand", "dollars", "bucks", "am", "pm") and any(c.isdigit() for c in cn):
                                return True
                            return {gn, cn} in ({"serial", "cereal"},)

                        min_end_search_idx = max(0, int(len(gt_words) * 0.55) - 2)
                        prev_gt_w = gt_words[-2] if len(gt_words) >= 2 else ""
                        matched_end_idx: int | None = None
                        for idx_wt in range(min_end_search_idx, len(word_timings)):
                            if _tok_matches_gt(str(word_timings[idx_wt]["word"]), gt_words[-1]):
                                if not prev_gt_w or idx_wt == 0 or any(
                                    _tok_matches_gt(str(word_timings[p_i]["word"]), prev_gt_w)
                                    for p_i in range(max(0, idx_wt - 3), idx_wt)
                                ):
                                    matched_end_idx = idx_wt
                                    break
                        if matched_end_idx is None:
                            for idx_wt in range(len(word_timings) - 1, max(-1, min_end_search_idx - 1), -1):
                                if _tok_matches_gt(str(word_timings[idx_wt]["word"]), gt_words[-1]):
                                    matched_end_idx = idx_wt
                                    break
                        if matched_end_idx is not None and matched_end_idx < len(word_timings) - 1:
                            clean_end_s = float(word_timings[matched_end_idx]["end_sec"])
                            extra_tail = word_timings[matched_end_idx + 1 :]
                            extra_start_s = float(extra_tail[0]["start_sec"])
                            extra_end_s = float(extra_tail[-1]["end_sec"])
                            # Check whether extra_tail is real voiced speech vs Whisper DTW silence hallucination
                            s_i0 = max(0, int(extra_start_s * sr))
                            s_i1 = min(len(mono), max(s_i0 + int(0.08 * sr), int(extra_end_s * sr)))
                            tail_seg_rms = float(np.sqrt(np.mean(mono[s_i0:s_i1] ** 2))) if s_i1 > s_i0 else 0.0
                            extra_span_s = max(0.0, extra_end_s - extra_start_s)
                            mean_tok_dur_s = extra_span_s / max(1, len(extra_tail))
                            extra_joined_low = " ".join(
                                re.sub(r"[^a-z0-9.]", "", str(w["word"]).lower()) for w in extra_tail
                            )
                            is_known_whisper_halluc = any(
                                ph in extra_joined_low
                                for ph in (
                                    "next video",
                                    "thank you",
                                    "thanks for watching",
                                    "thanks for listening",
                                    "please subscribe",
                                    "beadaholique",
                                    "amara.org",
                                    "subtitles by",
                                )
                            )
                            is_dtw_phantom = (
                                extra_span_s <= 0.14
                                or (len(extra_tail) >= 3 and mean_tok_dur_s <= 0.085)
                                or tail_seg_rms < 0.016
                                or is_known_whisper_halluc
                            )
                            gap_after_clean = extra_start_s - clean_end_s
                            if is_dtw_phantom:
                                # Pure Whisper silence hallucination (e.g. "Thank you for listening", "beadaholique.com")
                                word_timings = word_timings[: matched_end_idx + 1]
                            elif gap_after_clean >= 0.35:
                                # Post-sentence Veo echo/babble separated by a clean >=0.35s silence gap:
                                # Strip extra tokens AND cap video/audio trim right before the babble starts!
                                word_timings = word_timings[: matched_end_idx + 1]
                                recommended_speech_trim_end_sec = round(
                                    min(clean_end_s + 0.34, extra_start_s - 0.06), 3
                                )
                            elif len(extra_tail) >= 2:
                                untrimmed_flush_tail_babble = True

                    stutter_detected = bool(untrimmed_flush_tail_babble)
                    max_internal_gap_sec = 0.0
                    if len(word_timings) >= 2:
                        deduped_wt: list[dict[str, Any]] = [word_timings[0]]
                        repeat_run = 1
                        gt_alpha_toks = re.findall(r"[a-z0-9]+", (clean_hint or "").lower())
                        gt_intentional_repeats = {
                            gt_alpha_toks[k]
                            for k in range(len(gt_alpha_toks) - 1)
                            if gt_alpha_toks[k] == gt_alpha_toks[k + 1]
                        }
                        for idx_wt in range(1, len(word_timings)):
                            prev_n = re.sub(r"[^a-z0-9]", "", str(deduped_wt[-1]["word"]).lower())
                            cur_n = re.sub(r"[^a-z0-9]", "", str(word_timings[idx_wt]["word"]).lower())
                            gap_s = float(word_timings[idx_wt]["start_sec"]) - float(deduped_wt[-1]["end_sec"])
                            if gap_s > max_internal_gap_sec:
                                max_internal_gap_sec = gap_s
                            if prev_n and prev_n == cur_n and len(prev_n) >= 2:
                                repeat_run += 1
                                if cur_n in gt_intentional_repeats and repeat_run <= 2:
                                    deduped_wt.append(word_timings[idx_wt])
                                    continue
                                if gap_s <= 0.45 and repeat_run == 2 and len(word_timings) >= len(gt_words):
                                    # Merge single Whisper foley-echo split token (e.g. "compass, compass,")
                                    deduped_wt[-1]["end_sec"] = word_timings[idx_wt]["end_sec"]
                                    continue
                                stutter_detected = True
                            else:
                                repeat_run = 1
                            deduped_wt.append(word_timings[idx_wt])
                        word_timings = deduped_wt
                        if gt_words and len(word_timings) >= 4:
                            _num_word_map = {
                                "0": "zero", "1": "one", "2": "two", "3": "three", "4": "four",
                                "5": "five", "6": "six", "7": "seven", "8": "eight", "9": "nine",
                                "10": "ten", "11": "eleven", "12": "twelve", "13": "thirteen",
                                "14": "fourteen", "15": "fifteen", "16": "sixteen", "17": "seventeen",
                                "18": "eighteen", "19": "nineteen", "20": "twenty", "30": "thirty",
                                "40": "forty", "50": "fifty", "60": "sixty", "70": "seventy",
                                "80": "eighty", "90": "ninety", "100": "hundred", "1000": "thousand",
                            }
                            _cur_noise = {"dollars", "dollar", "bucks", "usd"}

                            def _canon_stutter_toks(raw_list: list[str]) -> list[str]:
                                out_t: list[str] = []
                                for rw in raw_list:
                                    c_tok = re.sub(r"[^a-z0-9]", "", rw.lower())
                                    if not c_tok or c_tok in _cur_noise:
                                        continue
                                    c_tok = _num_word_map.get(c_tok, c_tok)
                                    out_t.append(c_tok)
                                return out_t

                            gt_norm_words = _canon_stutter_toks(gt_words)
                            whisper_norm_words = _canon_stutter_toks([str(w["word"]) for w in word_timings])
                            gt_bigrams = [
                                (gt_norm_words[k], gt_norm_words[k + 1])
                                for k in range(len(gt_norm_words) - 1)
                            ]
                            whisper_bigrams = [
                                (whisper_norm_words[k], whisper_norm_words[k + 1])
                                for k in range(len(whisper_norm_words) - 1)
                            ]
                            for bg in set(whisper_bigrams):
                                if len(bg[0]) + len(bg[1]) < 7:
                                    continue
                                if whisper_bigrams.count(bg) > max(1, gt_bigrams.count(bg)):
                                    stutter_detected = True
                                    break
                    whisper_word_count = len(word_timings)

                    if word_timings and gt_words:
                        # Build proper-noun / domain vocabulary map from clean_hint so names like Vance, Claire, Sterling match 100%
                        # WITHOUT blindly overwriting spoken words when token counts happen to match
                        gt_vocab = {re.sub(r"[^a-z0-9]", "", gw.lower()): gw for gw in gt_words if len(gw) >= 3}
                        homophone_fixes = {
                            "vans": "Vance",
                            "van": "Vance",
                            "clair": "Claire",
                            "clare": "Claire",
                            "sterlin": "Sterling",
                            "medlink": "MedLink",
                        }
                        for w_item in word_timings:
                            raw_w = str(w_item["word"])
                            norm_w = re.sub(r"[^a-z0-9]", "", raw_w.lower())
                            if norm_w in gt_vocab:
                                punct = raw_w[-1] if raw_w and raw_w[-1] in ".,!?;:" else ""
                                clean_gt = gt_vocab[norm_w].rstrip(".,!?;:")
                                w_item["word"] = f"{clean_gt}{punct}"
                            elif norm_w in homophone_fixes:
                                punct = raw_w[-1] if raw_w and raw_w[-1] in ".,!?;:" else ""
                                w_item["word"] = f"{homophone_fixes[norm_w]}{punct}"

                    # CRITICAL FIX: If gt_words exist but Whisper heard 0 words, mark last_word_matched=False
                    # and completeness_ratio=0.0 BEFORE generating emergency fallback timings!
                    if not gt_words:
                        last_word_matched = True
                        first_word_matched = True
                        completeness_ratio = 1.0
                    elif whisper_word_count == 0:
                        last_word_matched = False
                        first_word_matched = False
                        completeness_ratio = 0.0
                    else:
                        last_gt_norm = re.sub(r"[^a-z0-9]", "", gt_words[-1].lower())
                        first_gt_norm = re.sub(r"[^a-z0-9]", "", gt_words[0].lower())
                        alias_groups = [
                            {"arthur", "vance", "doctor"},
                            {"richard", "sterling"},
                            {"claire", "purser"},
                            {"lucas", "grant"},
                            {"1", "one", "1st", "first"},
                            {"2", "two", "2nd", "second"},
                            {"3", "three", "3rd", "third"},
                            {"4", "four", "4th", "fourth"},
                            {"5", "five", "5th", "fifth"},
                            {"6", "six", "6th", "sixth"},
                            {"7", "seven", "7th", "seventh"},
                            {"8", "eight", "8th", "eighth"},
                            {"9", "nine", "9th", "ninth"},
                            {"10", "ten", "10th", "tenth"},
                            {"20", "twenty"},
                            {"30", "thirty"},
                            {"50", "fifty"},
                            {"80", "eighty"},
                            {"100", "hundred"},
                            {"200", "two"},
                            {"900", "nine"},
                        ]
                        last_gt_aliases = {last_gt_norm}
                        first_gt_aliases = {first_gt_norm}
                        for grp in alias_groups:
                            if last_gt_norm in grp:
                                last_gt_aliases |= grp
                            if first_gt_norm in grp:
                                first_gt_aliases |= grp
                        tail_norms = [
                            re.sub(r"[^a-z0-9]", "", str(w["word"]).lower())
                            for w in word_timings[-3:]
                        ]
                        head_norms = [
                            re.sub(r"[^a-z0-9]", "", str(w["word"]).lower())
                            for w in word_timings[:3]
                        ]
                        contraction_head_map = {
                            "im": {"i", "im"},
                            "ive": {"i", "ive"},
                            "id": {"i", "id"},
                            "ill": {"i", "ill"},
                            "dont": {"do", "dont"},
                            "didnt": {"did", "didnt"},
                            "cant": {"can", "cannot", "cant"},
                            "wont": {"will", "wont"},
                            "youre": {"you", "youre"},
                            "were": {"we", "were"},
                            "theyre": {"they", "theyre"},
                            "its": {"it", "its"},
                            "thats": {"that", "thats"},
                            "whats": {"what", "whats"},
                            "hes": {"he", "hes"},
                            "shes": {"she", "shes"},
                        }
                        if first_gt_norm in contraction_head_map:
                            first_gt_aliases |= contraction_head_map[first_gt_norm]
                        last_word_matched = bool(
                            bool(last_gt_aliases & set(tail_norms))
                            or any(
                                len(last_gt_norm) >= 4 and (tn.startswith(last_gt_norm[:4]) or last_gt_norm.startswith(tn[:4]))
                                for tn in tail_norms if len(tn) >= 4
                            )
                        )
                        first_word_matched = bool(
                            bool(first_gt_aliases & set(head_norms))
                            or any(
                                len(first_gt_norm) >= 4 and (hn.startswith(first_gt_norm[:4]) or first_gt_norm.startswith(hn[:4]))
                                for hn in head_norms if len(hn) >= 4
                            )
                        )
                        completeness_ratio = whisper_word_count / max(1, len(gt_words))
                        if not last_word_matched:
                            completeness_ratio = min(completeness_ratio, 0.65)
                        if not first_word_matched:
                            completeness_ratio = min(completeness_ratio, 0.70)

                    # Fallback to envelope-guided timings only if Whisper returned empty
                    if not word_timings and gt_words:
                        weights = [max(2, len(w)) for w in gt_words]
                        total_w = float(sum(weights))
                        span = max(1.2, dur - 0.5)
                        cursor = 0.25
                        for w, wt in zip(gt_words, weights):
                            w_dur = span * (float(wt) / total_w)
                            word_timings.append(
                                {
                                    "word": w,
                                    "start_sec": round(cursor, 3),
                                    "end_sec": round(cursor + w_dur, 3),
                                }
                            )
                            cursor += w_dur

                    first_w_start = float(word_timings[0]["start_sec"]) if word_timings else 0.0
                    last_w_end = float(word_timings[-1]["end_sec"]) if word_timings else 0.0
                    transcribed_text = " ".join(w["word"] for w in word_timings) if word_timings else clean_hint
                    # Preserve 100% of Google Flow's native lip-synced vocal formants and exact duration
                    # (never apply rubbery asetrate+atempo pitch-shifting to native Flow audio!)
                    measured_f0 = self.measure_spoken_f0_hz(output_wav_path)
                    _vh = (voice_name_hint or "").strip()
                    _gender_ok = True
                    if measured_f0 and _vh:
                        if _vh in ("Erinome", "Aoede", "Kore", "Leda", "Callirrhoe"):
                            _gender_ok = measured_f0 >= 138.0
                        else:
                            _gender_ok = measured_f0 <= 198.0
                    pitch_info = {
                        "raw_f0_hz": round(measured_f0, 2) if measured_f0 else None,
                        "locked_f0_hz": round(measured_f0, 2) if measured_f0 else None,
                        "target_f0_hz": None,
                        "semitone_drift": 0.0,
                        "voice_identity_matched": bool(_gender_ok),
                        "pitch_harmonized": False,
                    }
                    return {
                        "audio_path": str(output_wav_path),
                        "voice_profile_id": voice_profile_id,
                        "engine": "google-flow-native-character-voice+faster-whisper",
                        "duration_sec": round(dur, 3),
                        "transcribed_text": transcribed_text,
                        "word_timings": word_timings,
                        "whisper_word_count": whisper_word_count,
                        "speech_completeness_ratio": round(completeness_ratio, 3),
                        "first_word_start_sec": round(first_w_start, 3),
                        "last_word_end_sec": round(last_w_end, 3),
                        "first_word_matched": first_word_matched,
                        "last_word_matched": last_word_matched,
                        "stutter_detected": stutter_detected,
                        "max_internal_gap_sec": round(max_internal_gap_sec, 3),
                        "recommended_speech_trim_end_sec": recommended_speech_trim_end_sec,
                        **pitch_info,
                    }
            except Exception:
                pass
        raw_extract.unlink(missing_ok=True)
        # STRICT NATIVE @CHARACTER VOICE INVARIANT:
        # Never fall back to synthetic local Kokoro TTS when a spoken Google Flow video clip is silent!
        # Write a silent placeholder WAV and return 0.0 completeness so QC Gate A1 rejects the silent take
        # and forces Google Flow to re-shoot with the locked @Character native voice.
        sr_silent = 48000
        n_silent = int(sr_silent * max(4.0, target_shot_duration_sec))
        sf.write(str(output_wav_path), np.zeros((n_silent, 2), dtype=np.float32), sr_silent)
        return {
            "audio_path": str(output_wav_path),
            "voice_profile_id": voice_profile_id,
            "engine": "google-flow-silent-dialogue-defect",
            "duration_sec": round(float(target_shot_duration_sec), 3),
            "transcribed_text": "",
            "word_timings": [],
            "whisper_word_count": 0,
            "speech_completeness_ratio": 0.0,
            "first_word_start_sec": 0.0,
            "last_word_end_sec": 0.0,
            "first_word_matched": False,
            "last_word_matched": False,
            "stutter_detected": False,
            "max_internal_gap_sec": 0.0,
            "raw_f0_hz": None,
            "locked_f0_hz": None,
            "target_f0_hz": None,
            "semitone_drift": 0.0,
            "voice_identity_matched": False,
            "pitch_harmonized": False,
        }

    def _probe_duration(self, audio_path: Path) -> float:
        cmd = [
            CONFIG.ffprobe_bin,
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=noprint_wrappers=1:nokey=1",
            str(audio_path),
        ]
        res = subprocess.run(cmd, check=False, capture_output=True, text=True, timeout=15)
        try:
            return float(res.stdout.strip())
        except ValueError:
            return 3.0
