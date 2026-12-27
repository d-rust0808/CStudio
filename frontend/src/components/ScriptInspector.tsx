"use client";

import React, { useEffect, useState } from "react";
import { Clapperboard, MessageSquare, Play, Search, X } from "lucide-react";
import {
  formatTimecode,
  getSpeakerAccent,
  type VietsubBilingualPack,
} from "@/types/studio";

function useDebouncedValue<T>(value: T, delayMs = 350): T {
  const [debounced, setDebounced] = useState<T>(value);
  useEffect(() => {
    const timer = setTimeout(() => setDebounced(value), Math.max(300, delayMs));
    return () => clearTimeout(timer);
  }, [value, delayMs]);
  return debounced;
}

interface ScriptInspectorProps {
  bilingualPack: VietsubBilingualPack | null;
  shots: Array<Record<string, unknown>>;
  onSeekShot: (shotIndex: number) => void;
  onClose?: () => void;
}

export function ScriptInspector({
  bilingualPack,
  shots,
  onSeekShot,
  onClose,
}: ScriptInspectorProps) {
  const [filterText, setFilterText] = useState("");
  const debouncedFilter = useDebouncedValue(filterText, 350);
  const [dialogueOnly, setDialogueOnly] = useState(false);
  const [speakerFilter, setSpeakerFilter] = useState("ALL");

  const items = bilingualPack
    ? bilingualPack.shots
    : shots.map((s, idx) => ({
        shot_id: String(s.shot_id || `shot_${idx + 1}`),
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
        start_sec: undefined as number | undefined,
      }));

  const filtered = items.filter((item) => {
    if (dialogueOnly && !item.is_dialogue) return false;
    if (speakerFilter !== "ALL" && item.speaker_id !== speakerFilter) return false;
    const q = debouncedFilter.trim().toLowerCase();
    if (!q) return true;
    return (
      item.shot_id.toLowerCase().includes(q) ||
      item.speaker_name.toLowerCase().includes(q) ||
      item.dialogue_vi.toLowerCase().includes(q) ||
      item.dialogue_en.toLowerCase().includes(q) ||
      item.action_vi.toLowerCase().includes(q)
    );
  });

  return (
    <section className="surface-panel">
      <div className="panel-header">
        <div className="panel-heading">
          <MessageSquare size={15} strokeWidth={1.75} />
          <span>
            Tra cứu kịch bản &amp; Nhảy tới cảnh ({filtered.length}/{items.length})
          </span>
        </div>
        {onClose && (
          <button type="button" className="btn btn-sm btn-ghost" onClick={onClose}>
            <X size={14} strokeWidth={1.75} />
            <span>Đóng</span>
          </button>
        )}
      </div>

      <div className="panel-body">
        {bilingualPack && bilingualPack.characters.length > 0 && (
          <div style={{ display: "flex", flexWrap: "wrap", gap: "6px" }}>
            <button
              type="button"
              className={`btn btn-sm ${speakerFilter === "ALL" ? "btn-primary" : "btn-secondary"}`}
              onClick={() => setSpeakerFilter("ALL")}
            >
              Tất cả nhân vật
            </button>
            {bilingualPack.characters.map((ch) => (
              <button
                key={ch.id}
                type="button"
                className={`btn btn-sm ${
                  speakerFilter === ch.id ? "btn-primary" : "btn-secondary"
                }`}
                onClick={() => setSpeakerFilter(speakerFilter === ch.id ? "ALL" : ch.id)}
                title={ch.role_vi}
              >
                <span>{ch.name}</span>
                {ch.role_vi && (
                  <span style={{ opacity: 0.7, fontWeight: 500 }}>· {ch.role_vi}</span>
                )}
              </button>
            ))}
          </div>
        )}

        <div style={{ display: "flex", gap: "10px", flexWrap: "wrap", alignItems: "center" }}>
          <div className="input-with-icon" style={{ flex: 1, minWidth: "240px" }}>
            <Search size={14} strokeWidth={1.75} />
            <input
              type="text"
              className="field-input"
              value={filterText}
              onChange={(e) => setFilterText(e.target.value)}
              placeholder="Tìm thoại Tiếng Việt / Tiếng Anh hoặc mã cảnh (bấm để tua tới cảnh)..."
            />
          </div>
          <button
            type="button"
            className={`btn btn-sm ${dialogueOnly ? "btn-accent" : "btn-secondary"}`}
            onClick={() => setDialogueOnly((v) => !v)}
          >
            {dialogueOnly ? (
              <MessageSquare size={13} strokeWidth={1.75} />
            ) : (
              <Clapperboard size={13} strokeWidth={1.75} />
            )}
            <span>{dialogueOnly ? "Chỉ lời thoại" : "Cả thoại & hành động"}</span>
          </button>
        </div>

        <div
          style={{
            display: "flex",
            flexDirection: "column",
            gap: "7px",
            maxHeight: "400px",
            overflowY: "auto",
            paddingRight: "4px",
          }}
        >
          {filtered.map((item) => {
            const accent = getSpeakerAccent(item.speaker_id, "#71717a");
            return (
              <button
                key={item.shot_id}
                type="button"
                className="script-row"
                style={{ borderLeftColor: accent }}
                onClick={() => onSeekShot(Math.max(0, item.shot_number - 1))}
                title="Bấm để tua video tới đúng cảnh này"
              >
                <div
                  style={{
                    display: "flex",
                    justifyContent: "space-between",
                    alignItems: "center",
                    gap: "8px",
                    width: "100%",
                  }}
                >
                  <div style={{ display: "flex", alignItems: "center", gap: "8px" }}>
                    <span
                      className="mono"
                      style={{
                        display: "inline-flex",
                        alignItems: "center",
                        gap: "4px",
                        fontSize: "11px",
                        fontWeight: 600,
                        color: "#f59e0b",
                      }}
                    >
                      <Play size={10} fill="currentColor" strokeWidth={1.75} />
                      {typeof item.start_sec === "number"
                        ? formatTimecode(item.start_sec)
                        : item.shot_id}
                    </span>
                    <strong style={{ fontSize: "12.5px", color: accent }}>
                      {item.speaker_name}
                    </strong>
                  </div>
                  <span className="mono" style={{ fontSize: "11px", color: "#71717a" }}>
                    Hồi {item.scene_number} · {item.shot_id}
                  </span>
                </div>

                {item.is_dialogue ? (
                  <div style={{ display: "flex", flexDirection: "column", gap: "3px" }}>
                    {item.dialogue_vi && (
                      <div
                        style={{
                          fontSize: "13px",
                          fontWeight: 600,
                          color: "#fafafa",
                          display: "flex",
                          alignItems: "baseline",
                          gap: "6px",
                        }}
                      >
                        <span className="lang-chip vi">VI</span>
                        <span>&ldquo;{item.dialogue_vi}&rdquo;</span>
                      </div>
                    )}
                    <div
                      style={{
                        fontSize: "12px",
                        color: "#a1a1aa",
                        fontStyle: "italic",
                        display: "flex",
                        alignItems: "baseline",
                        gap: "6px",
                      }}
                    >
                      <span className="lang-chip en">EN</span>
                      <span>&ldquo;{item.dialogue_en}&rdquo;</span>
                    </div>
                  </div>
                ) : (
                  <div style={{ fontSize: "12.5px", color: "#a1a1aa" }}>
                    {item.action_vi || item.action_en}
                  </div>
                )}
              </button>
            );
          })}
          {filtered.length === 0 && (
            <div className="empty-state">
              <Search size={20} strokeWidth={1.5} />
              <span>Không tìm thấy câu thoại hoặc cảnh phù hợp bộ lọc.</span>
            </div>
          )}
        </div>
      </div>
    </section>
  );
}
