"use client";

import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  Captions,
  CaptionsOff,
  Clapperboard,
  Film,
  Layers,
  Maximize2,
  Mic,
  PanelBottom,
  SkipBack,
  SkipForward,
} from "lucide-react";
import {
  buildFallbackWords,
  formatTimecode,
  getSpeakerAccent,
  type NormalizedSyncShot,
  type VietsubBilingualPack,
  type VietsubShot,
} from "@/types/studio";

interface LiveCinemaStageProps {
  videoUrl: string;
  bilingualPack: VietsubBilingualPack | null;
  fallbackShots: Array<Record<string, unknown>>;
  externalSeekRequest: { shotIndex: number; nonce: number } | null;
  onShotChange?: (shotId: string) => void;
}

export const LiveCinemaStage = React.memo(function LiveCinemaStage({
  videoUrl,
  bilingualPack,
  fallbackShots,
  externalSeekRequest,
  onShotChange,
}: LiveCinemaStageProps) {
  const stageRef = useRef<HTMLDivElement | null>(null);
  const videoRef = useRef<HTMLVideoElement | null>(null);
  const rafRef = useRef<number | null>(null);

  const [subMode, setSubMode] = useState<"dual" | "vi" | "en" | "off">("dual");
  const [overlayMode, setOverlayMode] = useState<boolean>(false);
  const [videoDuration, setVideoDuration] = useState<number>(
    bilingualPack?.total_duration_sec || 0
  );
  const [playbackSnap, setPlaybackSnap] = useState<{
    shotIdx: number;
    enActiveIdx: number;
    enSpokenIdx: number;
    viActiveIdx: number;
    viSpokenIdx: number;
    displayTime: number;
  }>({
    shotIdx: 0,
    enActiveIdx: -1,
    enSpokenIdx: -1,
    viActiveIdx: -1,
    viSpokenIdx: -1,
    displayTime: 0,
  });

  const timelineShots: NormalizedSyncShot[] = useMemo(() => {
    const rawList: VietsubShot[] = bilingualPack?.shots?.length
      ? bilingualPack.shots
      : fallbackShots.map((s, idx) => ({
          shot_id: String(s.shot_id || `shot_${String(idx + 1).padStart(3, "0")}`),
          shot_number: idx + 1,
          scene_number: Math.floor(idx / 4) + 1,
          speaker_id: String(s.speaking_character_id || ""),
          speaker_name: String(s.speaking_character_id || "Diễn biến cảnh"),
          speaker_role_vi: "",
          is_dialogue: Boolean(s.spoken_dialogue_en),
          dialogue_en: String(s.spoken_dialogue_en || ""),
          dialogue_vi: "",
          action_en: String(s.primary_single_action || ""),
          action_vi: "",
          duration_sec: Number(s.duration_target_sec || 8),
        }));

    let cursor = 0;
    return rawList.map((item) => {
      const dur = Math.max(0.5, Number(item.duration_sec || 8));
      const start = typeof item.start_sec === "number" ? item.start_sec : cursor;
      const end = typeof item.end_sec === "number" ? item.end_sec : start + dur;
      cursor = end;
      const wordsEn =
        item.words_en && item.words_en.length > 0
          ? item.words_en
          : item.is_dialogue && item.dialogue_en
            ? buildFallbackWords(item.dialogue_en, end - start)
            : [];
      const wordsVi =
        item.words_vi && item.words_vi.length > 0
          ? item.words_vi
          : item.is_dialogue && item.dialogue_vi
            ? buildFallbackWords(item.dialogue_vi, end - start)
            : [];
      return {
        ...item,
        start_sec: start,
        end_sec: end,
        words_en: wordsEn,
        words_vi: wordsVi,
      };
    });
  }, [bilingualPack, fallbackShots]);

  const computeSnapshotAtTime = useCallback(
    (t: number) => {
      if (!timelineShots.length) {
        return {
          shotIdx: 0,
          enActiveIdx: -1,
          enSpokenIdx: -1,
          viActiveIdx: -1,
          viSpokenIdx: -1,
          displayTime: Math.floor(t * 10) / 10,
        };
      }
      let lo = 0;
      let hi = timelineShots.length - 1;
      let found = 0;
      while (lo <= hi) {
        const mid = (lo + hi) >> 1;
        const s = timelineShots[mid];
        if (t < s.start_sec) {
          hi = mid - 1;
        } else if (t >= s.end_sec && mid < timelineShots.length - 1) {
          lo = mid + 1;
        } else {
          found = mid;
          break;
        }
      }
      const shot = timelineShots[found];
      const elapsed = Math.max(0, t - shot.start_sec);

      let enActiveIdx = -1;
      let enSpokenIdx = -1;
      for (let i = 0; i < shot.words_en.length; i++) {
        const w = shot.words_en[i];
        if (elapsed >= w.start && elapsed <= w.end + 0.03) {
          enActiveIdx = i;
          break;
        }
        if (elapsed > w.end) {
          enSpokenIdx = i;
        }
      }

      let viActiveIdx = -1;
      let viSpokenIdx = -1;
      for (let i = 0; i < shot.words_vi.length; i++) {
        const w = shot.words_vi[i];
        if (elapsed >= w.start && elapsed <= w.end + 0.03) {
          viActiveIdx = i;
          break;
        }
        if (elapsed > w.end) {
          viSpokenIdx = i;
        }
      }

      return {
        shotIdx: found,
        enActiveIdx,
        enSpokenIdx,
        viActiveIdx,
        viSpokenIdx,
        displayTime: Math.floor(t * 10) / 10,
      };
    },
    [timelineShots]
  );

  const syncFromVideoClock = useCallback(() => {
    const vid = videoRef.current;
    if (!vid) return;
    const next = computeSnapshotAtTime(vid.currentTime || 0);
    setPlaybackSnap((prev) => {
      if (
        prev.shotIdx === next.shotIdx &&
        prev.enActiveIdx === next.enActiveIdx &&
        prev.enSpokenIdx === next.enSpokenIdx &&
        prev.viActiveIdx === next.viActiveIdx &&
        prev.viSpokenIdx === next.viSpokenIdx &&
        prev.displayTime === next.displayTime
      ) {
        return prev;
      }
      return next;
    });
  }, [computeSnapshotAtTime]);

  const stopRafLoop = useCallback(() => {
    if (rafRef.current !== null) {
      cancelAnimationFrame(rafRef.current);
      rafRef.current = null;
    }
  }, []);

  const startRafLoop = useCallback(() => {
    stopRafLoop();
    const tick = () => {
      const vid = videoRef.current;
      if (!vid || vid.paused || vid.ended) {
        rafRef.current = null;
        return;
      }
      syncFromVideoClock();
      rafRef.current = requestAnimationFrame(tick);
    };
    rafRef.current = requestAnimationFrame(tick);
  }, [stopRafLoop, syncFromVideoClock]);

  useEffect(() => {
    syncFromVideoClock();
    return () => stopRafLoop();
  }, [syncFromVideoClock, stopRafLoop, videoUrl]);

  const seekToShot = useCallback(
    (targetIdx: number, autoPlay = true) => {
      if (!timelineShots.length || !videoRef.current) return;
      const clamped = Math.max(0, Math.min(timelineShots.length - 1, targetIdx));
      const targetTime = timelineShots[clamped].start_sec + 0.01;
      videoRef.current.currentTime = targetTime;
      syncFromVideoClock();
      if (autoPlay) {
        videoRef.current.play().catch(() => {});
      }
    },
    [timelineShots, syncFromVideoClock]
  );

  useEffect(() => {
    if (externalSeekRequest) {
      seekToShot(externalSeekRequest.shotIndex, true);
    }
  }, [externalSeekRequest, seekToShot]);

  const handleToggleFullscreen = () => {
    const el = stageRef.current;
    if (!el) return;
    if (document.fullscreenElement) {
      document.exitFullscreen().catch(() => {});
    } else {
      el.requestFullscreen().catch(() => {});
    }
  };

  const activeShot = timelineShots[playbackSnap.shotIdx] || null;
  const activeShotId = activeShot?.shot_id;
  useEffect(() => {
    if (activeShotId) onShotChange?.(activeShotId);
  }, [activeShotId, onShotChange]);
  const speakerAccent = activeShot
    ? getSpeakerAccent(activeShot.speaker_id, "#38bdf8")
    : "#38bdf8";
  const totalDur =
    videoDuration ||
    bilingualPack?.total_duration_sec ||
    timelineShots[timelineShots.length - 1]?.end_sec ||
    0;

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: "12px" }}>
      {/* Clean Single-Row Monitor Toolbar */}
      <div className="monitor-toolbar">
        <div className="segmented-control" role="group" aria-label="Chế độ phụ đề">
          <button
            type="button"
            className={`seg-btn ${subMode === "dual" ? "active" : ""}`}
            onClick={() => setSubMode("dual")}
          >
            <Captions size={14} strokeWidth={1.75} />
            <span>Song ngữ VI + EN</span>
          </button>
          <button
            type="button"
            className={`seg-btn ${subMode === "vi" ? "active" : ""}`}
            onClick={() => setSubMode("vi")}
          >
            <span>Chỉ VI</span>
          </button>
          <button
            type="button"
            className={`seg-btn ${subMode === "en" ? "active" : ""}`}
            onClick={() => setSubMode("en")}
          >
            <span>Chỉ EN</span>
          </button>
          <button
            type="button"
            className={`seg-btn ${subMode === "off" ? "active" : ""}`}
            onClick={() => setSubMode("off")}
          >
            <CaptionsOff size={14} strokeWidth={1.75} />
            <span>Tắt</span>
          </button>
        </div>

        <div style={{ display: "flex", alignItems: "center", gap: "8px" }}>
          <button
            type="button"
            className={`btn btn-sm ${overlayMode ? "btn-primary" : "btn-secondary"}`}
            onClick={() => setOverlayMode((v) => !v)}
            title="Chuyển đổi vị trí phụ đề: Gắn dưới video hoặc Nổi trên video"
          >
            {overlayMode ? (
              <Layers size={14} strokeWidth={1.75} />
            ) : (
              <PanelBottom size={14} strokeWidth={1.75} />
            )}
            <span>{overlayMode ? "Nổi trên video" : "Dưới video"}</span>
          </button>
          <button
            type="button"
            className="btn btn-sm btn-secondary"
            onClick={handleToggleFullscreen}
            title="Xem toàn màn hình kèm phụ đề đồng bộ"
          >
            <Maximize2 size={14} strokeWidth={1.75} />
            <span>Toàn màn hình</span>
          </button>
        </div>
      </div>

      {/* Unified Hero Master Stage */}
      <div className="cinema-stage-wrapper" ref={stageRef}>
        <div className="cinema-video-box">
          {activeShot && (
            <div className="cinema-hud-top">
              <div className="cinema-hud-pill mono">
                <Film size={12} strokeWidth={1.75} />
                <span>
                  HỒI {activeShot.scene_number} · CẢNH{" "}
                  {String(activeShot.shot_number).padStart(3, "0")} / {timelineShots.length}
                </span>
              </div>
              <div
                className="cinema-hud-pill"
                style={{ borderColor: `${speakerAccent}66`, color: speakerAccent }}
              >
                {activeShot.is_dialogue ? (
                  <Mic size={12} strokeWidth={1.75} />
                ) : (
                  <Clapperboard size={12} strokeWidth={1.75} />
                )}
                <span>
                  {activeShot.is_dialogue ? activeShot.speaker_name : "Diễn biến điện ảnh"}
                  {activeShot.speaker_role_vi && activeShot.is_dialogue
                    ? ` · ${activeShot.speaker_role_vi}`
                    : ""}
                </span>
              </div>
            </div>
          )}

          <video
            key={videoUrl}
            ref={videoRef}
            controls
            playsInline
            className="cinema-video-el"
            src={videoUrl}
            onPlay={startRafLoop}
            onPause={() => {
              stopRafLoop();
              syncFromVideoClock();
            }}
            onEnded={() => {
              stopRafLoop();
              syncFromVideoClock();
            }}
            onSeeked={syncFromVideoClock}
            onTimeUpdate={syncFromVideoClock}
            onLoadedMetadata={(e) => {
              const d = e.currentTarget.duration;
              if (Number.isFinite(d) && d > 0) setVideoDuration(d);
              syncFromVideoClock();
            }}
          />
        </div>

        {/* Live Synchronized Subtitle Stage with Natural Typography */}
        {subMode !== "off" && activeShot && (
          <div className={`live-subtitle-dock ${overlayMode ? "overlay-mode" : ""}`}>
            {(subMode === "dual" || subMode === "vi") && (
              <div className="sub-vi-live-box">
                {activeShot.is_dialogue && activeShot.words_vi.length > 0 ? (
                  <>
                    <span className="lang-chip vi" style={{ marginRight: "8px" }}>
                      VI
                    </span>
                    <strong style={{ color: speakerAccent, marginRight: "6px" }}>
                      {activeShot.speaker_name}:
                    </strong>
                    {activeShot.words_vi.map((w, idx) => {
                      const cls =
                        idx === playbackSnap.viActiveIdx
                          ? "kw-vi active"
                          : idx <= playbackSnap.viSpokenIdx
                            ? "kw-vi spoken"
                            : "kw-vi";
                      return (
                        <React.Fragment key={idx}>
                          <span className={cls}>{w.word}</span>
                          {idx < activeShot.words_vi.length - 1 ? " " : ""}
                        </React.Fragment>
                      );
                    })}
                  </>
                ) : (
                  <span style={{ color: "#bae6fd", fontStyle: "italic" }}>
                    {activeShot.action_vi || activeShot.dialogue_vi || activeShot.action_en}
                  </span>
                )}
              </div>
            )}

            {(subMode === "dual" || subMode === "en") &&
              (activeShot.is_dialogue ? (
                <div className="sub-en-karaoke-box">
                  <span className="lang-chip en" style={{ marginRight: "8px" }}>
                    EN
                  </span>
                  {activeShot.words_en.map((w, idx) => {
                    const cls =
                      idx === playbackSnap.enActiveIdx
                        ? "kw-en active"
                        : idx <= playbackSnap.enSpokenIdx
                          ? "kw-en spoken"
                          : "kw-en";
                    return (
                      <React.Fragment key={idx}>
                        <span className={cls}>{w.word}</span>
                        {idx < activeShot.words_en.length - 1 ? " " : ""}
                      </React.Fragment>
                    );
                  })}
                </div>
              ) : subMode === "en" ? (
                <div className="sub-en-karaoke-box" style={{ opacity: 0.85, fontStyle: "italic" }}>
                  {activeShot.action_en}
                </div>
              ) : null)}
          </div>
        )}

        {/* Clean Single-Row Transport Bar */}
        <div className="cinema-transport-bar">
          <div className="cinema-transport-left">
            <button
              type="button"
              className="btn btn-sm btn-secondary"
              onClick={() => seekToShot(playbackSnap.shotIdx - 1)}
              disabled={playbackSnap.shotIdx <= 0}
            >
              <SkipBack size={13} strokeWidth={1.75} />
              <span>Trước</span>
            </button>
            <button
              type="button"
              className="btn btn-sm btn-secondary"
              onClick={() => seekToShot(playbackSnap.shotIdx + 1)}
              disabled={playbackSnap.shotIdx >= timelineShots.length - 1}
            >
              <span>Tiếp</span>
              <SkipForward size={13} strokeWidth={1.75} />
            </button>

            {timelineShots.length > 0 && (
              <select
                aria-label="Chọn cảnh để nhảy tới"
                className="field-select"
                value={playbackSnap.shotIdx}
                onChange={(e) => seekToShot(Number(e.target.value), true)}
                style={{
                  flex: 1,
                  minWidth: "180px",
                  maxWidth: "420px",
                  padding: "5px 10px",
                  fontSize: "12.5px",
                }}
              >
                {timelineShots.map((s, i) => {
                  const preview = (s.dialogue_vi || s.action_vi || s.dialogue_en || "").slice(
                    0,
                    50
                  );
                  return (
                    <option key={s.shot_id} value={i}>
                      {formatTimecode(s.start_sec).slice(0, 5)} · Cảnh{" "}
                      {String(s.shot_number).padStart(3, "0")} — {preview}
                    </option>
                  );
                })}
              </select>
            )}
          </div>

          <div
            className="mono"
            style={{
              fontSize: "12.5px",
              color: "#f3f5f8",
              fontWeight: 600,
              whiteSpace: "nowrap",
              flexShrink: 0,
            }}
          >
            {formatTimecode(playbackSnap.displayTime)}
            <span style={{ color: "#8490a7", margin: "0 5px" }}>/</span>
            <span style={{ color: "#b6bfd2" }}>{formatTimecode(totalDur)}</span>
          </div>
        </div>

        {/* Interactive Visual Shot Timeline Strip */}
        {timelineShots.length > 0 && (
          <div className="timeline-strip-wrap">
            <div className="timeline-strip-head">
              <span>NLE SHOT TIMELINE ({timelineShots.length} SHOTS)</span>
              <span className="mono">
                {activeShot
                  ? `${activeShot.shot_id.toUpperCase()} · ${activeShot.duration_sec}s`
                  : ""}
              </span>
            </div>
            <div className="timeline-rail" role="list" aria-label="Dòng thời gian các cảnh">
              {timelineShots.map((s, idx) => {
                const isActive = idx === playbackSnap.shotIdx;
                const color = s.is_dialogue
                  ? getSpeakerAccent(s.speaker_id, "#f59e0b")
                  : "#525b70";
                return (
                  <button
                    key={s.shot_id}
                    type="button"
                    className={`timeline-block ${isActive ? "active" : ""}`}
                    style={{ backgroundColor: color }}
                    onClick={() => seekToShot(idx, true)}
                    title={`${formatTimecode(s.start_sec)} · Cảnh ${s.shot_number} (${s.speaker_name})`}
                    aria-label={`Nhảy tới cảnh ${s.shot_number}`}
                  />
                );
              })}
            </div>
          </div>
        )}
      </div>
    </div>
  );
});
