import React, { useMemo } from "react";
import { Audio, Sequence, staticFile, useVideoConfig } from "remotion";
import type { Timeline } from "./timeline";

/** Voice + music (ducked under speech in voiceover mode) + SFX cues, all from timeline.audio. */
export const Soundtrack: React.FC<{ timeline: Timeline; extraSfx?: { file: string; start: number; volume?: number }[] }> = ({ timeline, extraSfx = [] }) => {
  const { fps } = useVideoConfig();
  const { voice, music, sfx } = timeline.audio;
  const total = timeline.duration_s;

  // speech intervals for ducking (merge words closer than 0.5 s)
  const speech = useMemo(() => {
    const out: [number, number][] = [];
    for (const w of timeline.words) {
      const last = out[out.length - 1];
      if (last && w.start - last[1] < 0.5) last[1] = w.end;
      else out.push([w.start, w.end]);
    }
    return out;
  }, [timeline.words]);

  const musicVolume = (f: number) => {
    if (!music) return 0;
    const t = f / fps;
    const fadeIn = music.fade_in ?? 0.5, fadeOut = music.fade_out ?? 1.5;
    let v = music.volume;
    if (music.duck_volume !== null && music.duck_volume !== undefined && speech.length) {
      let d = Infinity;
      for (const [a, b] of speech) {
        if (t >= a - 0.15 && t <= b + 0.15) { d = 0; break; }
        d = Math.min(d, Math.abs(t - a), Math.abs(t - b));
      }
      const k = Math.min(1, d / 0.4);
      v = music.duck_volume + (music.volume - music.duck_volume) * k;
    }
    v *= Math.min(1, t / Math.max(0.01, fadeIn));
    v *= Math.min(1, Math.max(0, (total - t) / Math.max(0.01, fadeOut)));
    return Math.max(0, v);
  };

  return (
    <>
      {voice && <Audio src={staticFile(voice)} volume={1} />}
      {music && <Audio src={staticFile(music.file)} volume={musicVolume} loop />}
      {[...sfx, ...extraSfx].map((s, i) => (
        <Sequence key={i} from={Math.max(0, Math.round(s.start * fps))} layout="none" name={`sfx ${s.file}`}>
          <Audio src={staticFile(s.file)} volume={s.volume ?? 0.75} />
        </Sequence>
      ))}
    </>
  );
};
