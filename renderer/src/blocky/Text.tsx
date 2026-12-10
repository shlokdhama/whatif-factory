import React from "react";
import { AbsoluteFill, Easing, interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { FONT_DISPLAY } from "./fonts";
import { P } from "./palette";
import type { TextEvent, Word } from "./timeline";

/**
 * SAFE AREA (Instagram/Shorts UI): keep text out of the top 10% and bottom 20% of the frame.
 * Captions sit in the lower-middle band; cards in the upper-middle band.
 */
export const SAFE = { top: 0.1, bottom: 0.2 };

const stroke = (px: number, color = P.textStroke) => ({
  WebkitTextStroke: `${px}px ${color}`,
  paintOrder: "stroke fill" as const,
  textShadow: `0 ${px * 0.6}px 0 ${color}, 0 ${px * 1.2}px ${px * 2}px rgba(0,0,0,0.45)`,
});

/** Split narration words into short caption pages (<= maxWords, breaks on punctuation and pauses). */
export const paginate = (words: Word[], maxWords = 3, maxChars = 16) => {
  const pages: Word[][] = [];
  let cur: Word[] = [];
  const flush = () => {
    if (cur.length) pages.push(cur);
    cur = [];
  };
  words.forEach((w, i) => {
    const chars = cur.reduce((n, x) => n + x.text.length + 1, 0) + w.text.length;
    if (cur.length && (cur.length >= maxWords || chars > maxChars)) flush();
    cur.push(w);
    const next = words[i + 1];
    const punct = /[.,!?;:—]$/.test(w.text);
    const pause = next ? next.start - w.end > 0.35 : true;
    if (punct || pause) flush();
  });
  flush();
  return pages;
};

/** Big bold captions with word-by-word highlight (voiceover mode). */
export const Captions: React.FC<{ words: Word[]; maxWords?: number; y?: number; fontSize?: number; highlight?: string; uppercase?: boolean }> = ({
  words, maxWords = 3, y = 0.66, fontSize = 92, highlight = P.accent, uppercase = true,
}) => {
  const frame = useCurrentFrame();
  const { fps, height } = useVideoConfig();
  const t = frame / fps;
  const pages = React.useMemo(() => paginate(words, maxWords), [words, maxWords]);
  const page = pages.find((p, i) => t >= p[0].start - 0.05 && t < (pages[i + 1]?.[0].start ?? p[p.length - 1].end + 0.6) - 0.05);
  if (!page) return null;
  const pageStart = page[0].start - 0.05;
  const enter = spring({ frame: Math.round((t - pageStart) * fps), fps, config: { damping: 14, stiffness: 220, mass: 0.6 } });
  const top = Math.min(y, 1 - SAFE.bottom - 0.08) * height;
  return (
    <AbsoluteFill style={{ pointerEvents: "none" }}>
      <div
        style={{
          position: "absolute", left: 60, right: 60, top, transform: `translateY(-50%) scale(${0.85 + 0.15 * enter})`,
          display: "flex", flexWrap: "wrap", justifyContent: "center", columnGap: 30, rowGap: 0,
          fontFamily: FONT_DISPLAY, fontSize, lineHeight: 1.05, textAlign: "center", color: "#fff",
          textTransform: uppercase ? "uppercase" : "none", letterSpacing: 1,
        }}
      >
        {page.map((w, i) => {
          const active = t >= w.start - 0.03 && t < w.end + 0.08;
          const past = t >= w.end + 0.08;
          const pop = active ? spring({ frame: Math.round((t - w.start) * fps), fps, config: { damping: 10, stiffness: 300 } }) : 0;
          return (
            <span
              key={i}
              style={{
                display: "inline-block", color: active ? highlight : past ? "#ffffff" : "rgba(255,255,255,0.92)",
                transform: `scale(${1 + 0.06 * pop}) translateY(${-6 * pop}px)`, transformOrigin: "50% 60%", margin: "0 6px", ...stroke(12),
              }}
            >
              {w.text.replace(/[—]/g, "")}
            </span>
          );
        })}
      </div>
    </AbsoluteFill>
  );
};

export type CardStyle = "pop" | "slide" | "stamp" | "typewriter";

/** Render **highlighted** words (wrapped in asterisks) in the accent colour. */
const renderRich = (text: string, accent: string) =>
  text.split(/(\*[^*]+\*)/g).map((part, i) =>
    part.startsWith("*") && part.endsWith("*") ? (
      <span key={i} style={{ color: accent }}>{part.slice(1, -1)}</span>
    ) : (
      <span key={i}>{part}</span>
    ),
  );

/** A punchy on-screen text card for `start..end` seconds (visual mode). */
export const TextCard: React.FC<{
  text: string;
  start: number;
  end: number;
  style?: CardStyle;
  /** vertical centre as a fraction of height (kept inside the safe area) */
  y?: number;
  fontSize?: number;
  accent?: string;
  background?: string | null;
}> = ({ text, start, end, style = "pop", y = 0.28, fontSize, accent = P.accent, background = null }) => {
  const plain = text.replace(/\*/g, "");
  const fs = fontSize ?? (plain.length > 26 ? 84 : plain.length > 16 ? 96 : 108);
  const frame = useCurrentFrame();
  const { fps, height } = useVideoConfig();
  const t = frame / fps;
  if (t < start || t > end) return null;
  const f = Math.round((t - start) * fps);
  const inK = spring({ frame: f, fps, config: { damping: 12, stiffness: 180, mass: 0.7 } });
  const outK = interpolate(t, [end - 0.25, end], [1, 0], { extrapolateLeft: "clamp", extrapolateRight: "clamp", easing: Easing.in(Easing.quad) });
  let transform = "";
  let shown = text;
  if (style === "pop") transform = `scale(${0.4 + 0.6 * inK})`;
  if (style === "slide") transform = `translateX(${(1 - inK) * -900}px)`;
  if (style === "stamp") transform = `scale(${interpolate(inK, [0, 1], [2.2, 1])}) rotate(${(1 - inK) * -8}deg)`;
  if (style === "typewriter") {
    const n = Math.floor(interpolate(t - start, [0, Math.min(0.9, (end - start) * 0.5)], [0, text.length], { extrapolateRight: "clamp" }));
    shown = text.slice(0, n);
  }
  const cy = Math.min(Math.max(y, SAFE.top + 0.06), 1 - SAFE.bottom - 0.06) * height;
  return (
    <AbsoluteFill style={{ pointerEvents: "none" }}>
      <div style={{ position: "absolute", left: 70, right: 70, top: cy, transform: `translateY(-50%) ${transform}`, opacity: outK * Math.min(1, inK * 2), display: "flex", justifyContent: "center" }}>
        <div
          style={{
            fontFamily: FONT_DISPLAY, fontSize: fs, lineHeight: 1.08, textAlign: "center", color: "#fff", textTransform: "uppercase",
            padding: background ? "18px 34px" : 0, background: background ?? "transparent", borderRadius: 28, ...stroke(13),
          }}
        >
          {renderRich(shown, accent)}
        </div>
      </div>
    </AbsoluteFill>
  );
};

/** Renders every text event from the timeline as cards (visual mode default). Alternates styles. */
export const TextCards: React.FC<{ events: TextEvent[]; y?: number; styles?: CardStyle[]; fontSize?: number }> = ({ events, y = 0.28, styles = ["pop", "stamp", "slide"], fontSize }) => (
  <>
    {events.map((e, i) => (
      <TextCard key={i} text={e.text} start={e.start} end={e.end} y={y} style={i === 0 ? "stamp" : styles[i % styles.length]} fontSize={fontSize} />
    ))}
  </>
);

/**
 * Countdown / timer, e.g. "for 5 seconds" topics. Shows `from` -> 0. By default it runs in real time
 * (start .. start+from); pass `duration` (screen seconds) to stretch it, e.g. slow motion over several beats.
 */
export const Countdown: React.FC<{
  start: number; from: number; duration?: number; y?: number; label?: string; size?: number; color?: string; showMs?: boolean;
  /** "ring" = big centred timer; "pill" = compact bar near the top that leaves room for text cards */
  variant?: "ring" | "pill";
}> = ({ start, from, duration, y, label, size = 230, color = P.accent2, showMs = true, variant = "ring" }) => {
  const frame = useCurrentFrame();
  const { fps, height } = useVideoConfig();
  const span = duration ?? from;
  const t = ((frame / fps - start) * from) / span;
  if (t < -0.3 || t > from + 1.2) return null;
  const remain = Math.max(0, from - Math.max(0, t));
  const secs = Math.floor(remain);
  const ms = Math.floor((remain - secs) * 100);
  const tick = remain > 0 ? 1 - (remain % 1) : 1;
  const pulse = 1 + 0.08 * Math.exp(-tick * 10) * (remain > 0 ? 1 : 0);
  const appear = spring({ frame: Math.round((t + 0.3) * fps), fps, config: { damping: 12 } });
  const fadeOut = interpolate(t, [from + 0.7, from + 1.2], [1, 0], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  const ring = remain / from;
  const R = size * 0.9;
  const done = remain <= 0;
  if (variant === "pill") {
    const py = Math.max(y ?? 0.125, SAFE.top + 0.012) * height;
    return (
      <AbsoluteFill style={{ pointerEvents: "none" }}>
        <div style={{ position: "absolute", top: py, left: 0, right: 0, display: "flex", justifyContent: "center", opacity: fadeOut, transform: `scale(${appear * pulse})` }}>
          <div style={{ display: "flex", alignItems: "center", gap: 22, background: "rgba(12,12,22,0.78)", border: `5px solid ${done ? "#fff" : color}`, borderRadius: 60, padding: "10px 34px 10px 26px" }}>
            <svg width={64} height={64} viewBox="0 0 64 64">
              <circle cx={32} cy={32} r={26} stroke="rgba(255,255,255,0.25)" strokeWidth={8} fill="none" />
              <circle cx={32} cy={32} r={26} stroke={done ? "#fff" : color} strokeWidth={8} fill="none" strokeLinecap="round"
                strokeDasharray={`${2 * Math.PI * 26 * ring} ${2 * Math.PI * 26}`} transform="rotate(-90 32 32)" />
            </svg>
            <div style={{ fontFamily: FONT_DISPLAY, fontSize: 84, color: done ? color : "#fff", lineHeight: 1, minWidth: 210 }}>
              {secs}<span style={{ fontSize: 46 }}>.{String(ms).padStart(2, "0")}s</span>
            </div>
            {label && <div style={{ fontFamily: FONT_DISPLAY, fontSize: 40, color: color, textTransform: "uppercase" }}>{label}</div>}
          </div>
        </div>
      </AbsoluteFill>
    );
  }
  const cy = Math.min(Math.max(y ?? 0.36, SAFE.top + 0.1), 1 - SAFE.bottom - 0.1) * height;
  return (
    <AbsoluteFill style={{ pointerEvents: "none" }}>
      <div style={{ position: "absolute", left: 0, right: 0, top: cy, transform: `translateY(-50%) scale(${appear * pulse})`, opacity: fadeOut, display: "flex", flexDirection: "column", alignItems: "center" }}>
        <div style={{ position: "relative", width: R * 2 + 40, height: R * 2 + 40, display: "flex", alignItems: "center", justifyContent: "center" }}>
          <svg width={R * 2 + 40} height={R * 2 + 40} style={{ position: "absolute", inset: 0 }}>
            <circle cx={R + 20} cy={R + 20} r={R} stroke="rgba(0,0,0,0.45)" strokeWidth={34} fill="rgba(10,10,20,0.35)" />
            <circle cx={R + 20} cy={R + 20} r={R} stroke={done ? "#ffffff" : color} strokeWidth={22} fill="none" strokeLinecap="round"
              strokeDasharray={`${2 * Math.PI * R * ring} ${2 * Math.PI * R}`} transform={`rotate(-90 ${R + 20} ${R + 20})`} />
          </svg>
          <div style={{ fontFamily: FONT_DISPLAY, fontSize: size, color: done ? color : "#fff", lineHeight: 1, ...stroke(12) }}>
            {secs}
            {showMs && <span style={{ fontSize: size * 0.38 }}>.{String(ms).padStart(2, "0")}</span>}
          </div>
        </div>
        {label && <div style={{ marginTop: 10, fontFamily: FONT_DISPLAY, fontSize: 64, color: "#fff", textTransform: "uppercase", ...stroke(9) }}>{label}</div>}
      </div>
    </AbsoluteFill>
  );
};

/** Small "WHAT IF...?" kicker shown with the hook. */
export const Kicker: React.FC<{ start?: number; end?: number; text?: string; y?: number }> = ({ start = 0, end = 2.5, text = "WHAT IF...?", y = 0.135 }) => {
  const frame = useCurrentFrame();
  const { fps, height } = useVideoConfig();
  const t = frame / fps;
  if (t < start || t > end) return null;
  const k = spring({ frame: Math.round((t - start) * fps), fps, config: { damping: 12 } });
  const out = interpolate(t, [end - 0.3, end], [1, 0], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  return (
    <AbsoluteFill style={{ pointerEvents: "none" }}>
      <div style={{ position: "absolute", top: Math.max(y, SAFE.top + 0.02) * height, left: 0, right: 0, display: "flex", justifyContent: "center", opacity: out, transform: `scale(${k})` }}>
        <div style={{ fontFamily: FONT_DISPLAY, fontSize: 64, color: P.textStroke, background: P.accent, padding: "8px 30px", borderRadius: 18, transform: "rotate(-3deg)", letterSpacing: 2 }}>{text}</div>
      </div>
    </AbsoluteFill>
  );
};

/** Screen flash (white/colored) for impacts. */
export const Flash: React.FC<{ at: number; duration?: number; color?: string; strength?: number }> = ({ at, duration = 0.5, color = "#ffffff", strength = 0.9 }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const t = frame / fps - at;
  if (t < 0 || t > duration) return null;
  return <AbsoluteFill style={{ backgroundColor: color, opacity: strength * (1 - t / duration) ** 2, pointerEvents: "none" }} />;
};

/** Fade from/to black. */
export const Fade: React.FC<{ inEnd?: number; outStart?: number; outEnd?: number; color?: string }> = ({ inEnd = 0, outStart, outEnd, color = "#000" }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const t = frame / fps;
  let o = 0;
  if (inEnd > 0 && t < inEnd) o = 1 - t / inEnd;
  if (outStart !== undefined && outEnd !== undefined && t > outStart) o = Math.min(1, (t - outStart) / (outEnd - outStart));
  if (o <= 0) return null;
  return <AbsoluteFill style={{ backgroundColor: color, opacity: o, pointerEvents: "none" }} />;
};

/** Soft vignette for depth/focus. */
export const Vignette: React.FC<{ strength?: number }> = ({ strength = 0.45 }) => (
  <AbsoluteFill style={{ pointerEvents: "none", background: `radial-gradient(ellipse at 50% 45%, rgba(0,0,0,0) 55%, rgba(0,0,0,${strength}) 100%)` }} />
);
