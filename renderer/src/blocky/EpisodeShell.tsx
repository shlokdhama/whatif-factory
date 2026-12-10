import React from "react";
import { AbsoluteFill } from "remotion";
import { loadFonts } from "./fonts";
import { Soundtrack } from "./Soundtrack";
import { Captions, Fade, Kicker, TextCards, Vignette } from "./Text";
import { TimelineProvider, type Timeline } from "./timeline";

loadFonts();

/**
 * Wrap every episode in this. It provides the timeline context, the soundtrack, and the on-screen
 * text for the mode (captions for voiceover, text cards for visual), plus a fade-out at the end.
 * Your episode only supplies the 3D scenes (and optional extra overlays like <Countdown>).
 */
export const EpisodeShell: React.FC<{
  timeline: Timeline;
  children: React.ReactNode;
  /** show the "WHAT IF...?" kicker over the hook */
  kicker?: boolean | string;
  captionsY?: number;
  cardsY?: number;
  hideText?: boolean;
  vignette?: number;
  extraSfx?: { file: string; start: number; volume?: number }[];
}> = ({ timeline, children, kicker = true, captionsY, cardsY, hideText = false, vignette = 0.35, extraSfx }) => {
  const hookEnd = timeline.beats[0]?.end ?? 2.5;
  return (
    <TimelineProvider timeline={timeline}>
      <AbsoluteFill style={{ backgroundColor: "#000" }}>
        {children}
        {vignette > 0 && <Vignette strength={vignette} />}
        {kicker && <Kicker start={0.1} end={Math.min(hookEnd, 3)} text={typeof kicker === "string" ? kicker : "WHAT IF...?"} />}
        {!hideText && timeline.mode === "voiceover" && <Captions words={timeline.words} y={captionsY} />}
        {!hideText && timeline.mode === "visual" && <TextCards events={timeline.text_events} y={cardsY} />}
        <Fade inEnd={0.25} outStart={timeline.duration_s - 0.6} outEnd={timeline.duration_s} />
        <Soundtrack timeline={timeline} extraSfx={extraSfx} />
      </AbsoluteFill>
    </TimelineProvider>
  );
};
