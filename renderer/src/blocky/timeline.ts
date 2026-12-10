import React, { createContext, useContext } from "react";
import { Easing, interpolate, useCurrentFrame, useVideoConfig } from "remotion";

/** Mirrors pipeline timeline.json (written by pipeline/steps/voice.py). Times are seconds. */
export type Word = { text: string; start: number; end: number };
export type Beat = {
  id: string;
  start: number;
  end: number;
  visual: string;
  narration?: string;
  on_screen_text?: string;
  music_cue?: string;
};
export type TextEvent = { text: string; start: number; end: number; beat_id?: string; kind?: string };
export type SfxCue = { file: string; start: number; volume?: number; cue?: string; beat_id?: string };
export type Music = { file: string; volume: number; duck_volume: number | null; fade_in?: number; fade_out?: number };
export type Timeline = {
  mode: "voiceover" | "visual";
  fps: number;
  duration_s: number;
  duration_frames: number;
  title?: string;
  hook?: { pattern: string; text: string; visual: string };
  beats: Beat[];
  words: Word[];
  text_events: TextEvent[];
  audio: { voice: string | null; music: Music | null; sfx: SfxCue[]; sfx_volume?: number };
};

export const TimelineContext = createContext<Timeline | null>(null);

export const useTimeline = (): Timeline => {
  const t = useContext(TimelineContext);
  if (!t) throw new Error("useTimeline must be used inside <EpisodeShell>");
  return t;
};

/** Current time in seconds. */
export const useTime = (): number => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  return frame / fps;
};

/** A beat by id, with frame numbers. */
export const useBeat = (id: string) => {
  const tl = useTimeline();
  const b = tl.beats.find((x) => x.id === id);
  if (!b) throw new Error(`unknown beat id ${id}; known: ${tl.beats.map((x) => x.id).join(", ")}`);
  return { ...b, from: Math.round(b.start * tl.fps), durationInFrames: Math.max(1, Math.round((b.end - b.start) * tl.fps)) };
};

/** The beat playing now (by time). */
export const useCurrentBeat = (): Beat & { index: number; progress: number } => {
  const tl = useTimeline();
  const t = useTime();
  let i = tl.beats.findIndex((b) => t >= b.start && t < b.end);
  if (i === -1) i = t < tl.beats[0].start ? 0 : tl.beats.length - 1;
  const b = tl.beats[i];
  return { ...b, index: i, progress: clamp01((t - b.start) / Math.max(0.001, b.end - b.start)) };
};

export const clamp01 = (x: number) => Math.min(1, Math.max(0, x));

/** 0..1 progress between two times (seconds), eased. */
export const progress = (t: number, start: number, end: number, ease: (x: number) => number = Easing.inOut(Easing.cubic)) =>
  ease(clamp01((t - start) / Math.max(0.0001, end - start)));

/** Progress through a beat (0..1) at time t; optional sub-range in beat-relative 0..1. */
export const beatProgress = (t: number, b: { start: number; end: number }, from = 0, to = 1, ease = Easing.inOut(Easing.cubic)) => {
  const s = b.start + (b.end - b.start) * from;
  const e = b.start + (b.end - b.start) * to;
  return progress(t, s, e, ease);
};

export const lerp = (a: number, b: number, k: number) => a + (b - a) * k;
export const lerp3 = (a: [number, number, number], b: [number, number, number], k: number): [number, number, number] => [
  lerp(a[0], b[0], k),
  lerp(a[1], b[1], k),
  lerp(a[2], b[2], k),
];

export { interpolate, Easing };

export const TimelineProvider: React.FC<{ timeline: Timeline; children: React.ReactNode }> = ({ timeline, children }) =>
  React.createElement(TimelineContext.Provider, { value: timeline }, children);
