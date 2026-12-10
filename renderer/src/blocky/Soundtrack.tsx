import React from "react";
import { Audio, Sequence, staticFile, useVideoConfig } from "remotion";
import type { Timeline } from "./timeline";

/** Voice + music + SFX cues from timeline.audio. In voiceover mode music and SFX are held at one constant level. */
export const Soundtrack: React.FC<{ timeline: Timeline; extraSfx?: { file: string; start: number; volume?: number }[] }> = ({ timeline, extraSfx = [] }) => {
  const { fps } = useVideoConfig();
  const { voice, music, sfx } = timeline.audio;
  const total = timeline.duration_s;

  // VOICEOVER RULE (owner): music and SFX stay at ONE constant level for the whole video.
  // They are never raised in gaps between spoken lines. Only a short fade-in at 0 s and a fade-out at the end.
  const isVoiceover = timeline.mode === "voiceover";
  const musicLevel = music ? (isVoiceover && music.duck_volume != null ? music.duck_volume : music.volume) : 0;
  const sfxLevel = timeline.audio.sfx_volume ?? 0.75;

  const musicVolume = (f: number) => {
    if (!music) return 0;
    const t = f / fps;
    const fadeIn = music.fade_in ?? 0.5, fadeOut = music.fade_out ?? 1.5;
    let v = musicLevel;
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
          <Audio src={staticFile(s.file)} volume={isVoiceover ? sfxLevel : s.volume ?? sfxLevel} />
        </Sequence>
      ))}
    </>
  );
};
