import React from "react";
import { Sequence, useCurrentFrame, useVideoConfig } from "remotion";
import { useTimeline } from "./timeline";

/**
 * Show children only during one beat. INSIDE, TIME IS LOCAL: useCurrentFrame()/useTime() start at 0
 * at the beat's start, so camera keys, particles and figure animations are authored in beat-local seconds.
 * `tail` keeps the scene alive a little past the beat end (seconds) to avoid a 1-frame gap.
 */
export const BeatScene: React.FC<{ id: string; children: React.ReactNode; tail?: number; name?: string }> = ({ id, children, tail = 0.05, name }) => (
  <Span from={id} to={id} tail={tail} name={name ?? id}>
    {children}
  </Span>
);

/** One scene that runs from the start of beat `from` to the end of beat `to` (local time inside). */
export const Span: React.FC<{ from: string; to: string; children: React.ReactNode; tail?: number; name?: string }> = ({ from, to, children, tail = 0.05, name }) => {
  const tl = useTimeline();
  const a = tl.beats.find((b) => b.id === from);
  const b = tl.beats.find((x) => x.id === to);
  if (!a || !b) throw new Error(`Span: unknown beat ${!a ? from : to}; known: ${tl.beats.map((x) => x.id).join(", ")}`);
  const start = Math.round(a.start * tl.fps);
  const end = Math.round(Math.min(tl.duration_s, b.end + tail) * tl.fps);
  return (
    <Sequence from={start} durationInFrames={Math.max(1, end - start)} name={name ?? `${from}-${to}`}>
      {children}
    </Sequence>
  );
};

/** Length in seconds of a beat (or a from..to span). Use inside scenes to scale camera moves. */
export const useSpanLength = (from: string, to?: string): number => {
  const tl = useTimeline();
  const a = tl.beats.find((b) => b.id === from);
  const b = tl.beats.find((x) => x.id === (to ?? from));
  if (!a || !b) return 1;
  return b.end - a.start;
};

/** Local seconds since the enclosing Sequence (BeatScene/Span) started. */
export const useLocalTime = (): number => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  return frame / fps;
};
