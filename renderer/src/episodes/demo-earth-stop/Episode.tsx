import React, { useMemo } from "react";
import {
  BlockyScene, Building, CameraRig, Car, City, Countdown, Earth, EpisodeShell, Flash, Ground, Humanoid, Ocean, P,
  Particles, Smoke, Span, Sun, Tree, Voxel, clamp01, hash, lerp, progress, shots, useLocalTime, useTimeline,
  type Timeline, type V3,
} from "../../blocky";

/** Seconds from the start of span `from` to the start of beat `id` (beat-local timing inside a Span). */
const useRel = (from: string) => {
  const tl = useTimeline();
  const s0 = tl.beats.find((b) => b.id === from)!.start;
  return (id: string, edge: "start" | "end" = "start") => tl.beats.find((b) => b.id === id)![edge] - s0;
};

/* ---------------- space: spinning Earth slams to a stop (b1-b2) ---------------- */

const StopScene: React.FC = () => {
  const t = useLocalTime();
  const rel = useRel("b1");
  const stopAt = rel("b1", "end") - 0.65;
  const w = 2.6;
  const spin = t < stopAt ? w * t : w * stopAt + (w / 10) * (1 - Math.exp(-(t - stopAt) * 10));
  const end = rel("b2", "end");
  const cam = shots(
    [{ t: 0, pos: [0, 14, 118], target: [0, -3, 0], fov: 40 }],
    [{ t: stopAt, pos: [0, 12, 108], target: [0, -3, 0], fov: 40 }],
    [{ t: end, pos: [0, 8, 92], target: [0, -4, 0], fov: 40 }],
  );
  return (
    <BlockyScene preset="space" fog={false} keyLightPosition={[70, 25, 60]} stars={1000}>
      <Earth radius={14} spin={spin} />
      {/* speed streaks while spinning */}
      {t < stopAt + 0.1 && (
        <Particles count={70} origin={[0, 0, 0]} spread={[18, 12, 2]} velocity={[-30, 0, 0]} velocityJitter={[6, 0, 0]} life={0.6} size={0.25} shrink={0} colors={["#9fd3ff", "#ffffff"]} emissive="#9fd3ff" seed={5} opacity={0.7} />
      )}
      <Sun radius={10} position={[240, 60, 140]} />
      <CameraRig keys={cam} shake={[{ start: stopAt - 0.05, end: stopAt + 0.9, amount: 1.3, freq: 18 }]} />
    </BlockyScene>
  );
};

/* ---------------- the equator town (b3-b6), and its ruins (b9) ---------------- */

type Walker = { x0: number; z: number; dir: number; seed: number; speed: number };

const ROAD_TREES: V3[] = [[-16, 0, -5.5], [-9, 0, -5.5], [-2, 0, -5.5], [6, 0, -5.5], [13, 0, -5.5], [-12, 0, 5.5], [-4, 0, 5.5], [4, 0, 5.5], [11, 0, 5.5]];

const Road: React.FC = () => (
  <group>
    <Voxel position={[0, 0.05, 0]} size={[120, 0.1, 6]} color={P.road} castShadow={false} />
    {Array.from({ length: 24 }, (_, i) => (
      <Voxel key={i} position={[-58 + i * 5, 0.12, 0]} size={[2.2, 0.04, 0.3]} color={P.roadLine} castShadow={false} />
    ))}
    <Voxel position={[0, 0.12, -3.6]} size={[120, 0.24, 1.2]} color="#c9ccd3" castShadow={false} />
    <Voxel position={[0, 0.12, 3.6]} size={[120, 0.24, 1.2]} color="#c9ccd3" castShadow={false} />
  </group>
);

/** Phase times are local seconds: walkUntil (ground stops), flingAt (everything flies east), crumbleAt. */
const Town: React.FC<{ walkUntil: number; flingAt: number; crumbleAt: number; ruins?: boolean; flingDir?: number }> = ({ walkUntil, flingAt, crumbleAt, ruins = false, flingDir = 1 }) => {
  const t = useLocalTime();
  const walkers = useMemo<Walker[]>(
    () => Array.from({ length: 9 }, (_, i) => ({ x0: -14 + i * 3.6 + hash(i, 1) * 2, z: hash(i, 2) > 0.5 ? 3.4 : -3.4, dir: hash(i, 3) > 0.5 ? 1 : -1, seed: 20 + i, speed: 1 + hash(i, 4) * 0.5 })),
    [],
  );
  const collapse = ruins ? 1 : clamp01((t - crumbleAt) / 2.6);
  return (
    <group>
      <Ground size={[300, 300]} color={P.grass} />
      <Road />
      <City rows={2} cols={7} spacing={9} seed={4} position={[0, 0, -24]} collapse={collapse} ground={false} litFraction={0.1} minFloors={3} maxFloors={10} />
      <Building position={[-20, 0, 14]} floors={3} width={5} depth={5} seed={2} />
      <Building position={[18, 0, 13]} floors={4} width={6} depth={5} seed={6} />
      {!ruins &&
        ROAD_TREES.map((p, i) => {
          const d = Math.max(0, t - flingAt - 0.4 - hash(i, 9) * 0.6);
          const bend = Math.min(0.9, Math.max(0, t - flingAt) * 1.4);
          return (
            <group key={i} position={[p[0] + 22 * d * d, p[1] + 4 * d, p[2]]} rotation={[0, 0, -bend * flingDir - d * 3]}>
              <Tree seed={i + 3} height={4} scale={0.55} />
            </group>
          );
        })}
      {!ruins &&
        walkers.map((w, i) => {
          const walkT = Math.min(t, walkUntil);
          const xFreeze = w.x0 + w.dir * w.speed * walkT;
          const d = Math.max(0, t - flingAt - hash(i, 7) * 0.25);
          const flying = d > 0;
          const lurch = t > walkUntil && !flying ? 0.25 * Math.sin(Math.min(1, (t - walkUntil) * 3) * Math.PI) : 0;
          return (
            <Humanoid
              key={i}
              position={[xFreeze + flingDir * 30 * d, 0, w.z]}
              lift={flying ? 2.2 * d + 1.5 * Math.sin(Math.min(d * 2, Math.PI / 2)) : 0}
              rotationY={(w.dir > 0 ? Math.PI / 2 : -Math.PI / 2)}
              pose={flying ? "panic" : t < walkUntil ? "walk" : "idle"}
              t={t < walkUntil ? undefined : walkUntil + (flying ? d : 0)}
              seed={w.seed}
              tumble={flying ? [d * 4 * (hash(i, 8) - 0.5), 0, -flingDir * d * 7] : lurch ? [0, 0, -lurch * flingDir] : undefined}
            />
          );
        })}
      {!ruins &&
        [[-10, 1.3, 1], [4, -1.3, -1], [14, 1.3, 1]].map(([x0, z, dir], i) => {
          const driveT = Math.min(t, walkUntil);
          const x = x0 + dir * 7 * driveT;
          const d = Math.max(0, t - flingAt - 0.1 * i);
          return (
            <group key={i} position={[x + flingDir * 26 * d * d + flingDir * 8 * d, 1.5 * d, z]} rotation={[d * 2, 0, -flingDir * d * 4]}>
              <Car rotationY={dir > 0 ? Math.PI / 2 : -Math.PI / 2} seed={i + 4} position={[0, 0, 0]} />
            </group>
          );
        })}
      {/* storm of debris + dust streaming with the wind */}
      {t > flingAt && (
        <>
          <Particles count={260} origin={[-30 * flingDir, 6, -6]} spread={[30, 6, 14]} velocity={[flingDir * 34, 1, 0]} velocityJitter={[8, 3, 2]} life={2.2} size={0.5} shrink={0.2}
            colors={[P.stone, P.dirt, P.leaf, P.woodDark, "#d9cbb0"]} seed={7} spin={8} intensity={clamp01((t - flingAt) * 2)} />
          <Particles count={140} origin={[-30 * flingDir, 3, -4]} spread={[30, 3, 12]} velocity={[flingDir * 26, 0.5, 0]} velocityJitter={[6, 1, 2]} life={2.6} size={0.9} shrink={-0.5}
            colors={["#d8c9a8", "#bfae8c", "#e6dcc4"]} seed={9} opacity={0.45} spin={1} intensity={clamp01((t - flingAt) * 1.5)} />
        </>
      )}
      {(collapse > 0.05 || ruins) && <Smoke position={[0, 0, -24]} scale={3} count={60} intensity={0.8} />}
    </group>
  );
};

const TownScene: React.FC = () => {
  const t = useLocalTime();
  const rel = useRel("b3");
  const walkUntil = rel("b4");
  const flingAt = rel("b5");
  const crumbleAt = rel("b6") - 0.4;
  const end = rel("b6", "end");
  const cam = shots(
    [{ t: 0, pos: [-20, 5, 24], target: [-2, 2.5, 0], fov: 40 }],
    [{ t: walkUntil, pos: [-12, 4.5, 21], target: [0, 2.5, 0], fov: 40 }],
    [{ t: flingAt, pos: [-9, 4, 18], target: [1, 2.5, 0], fov: 42 }],
    [{ t: crumbleAt, pos: [-4, 6, 22], target: [8, 4, -4], fov: 44 }],
    [{ t: end, pos: [-6, 16, 46], target: [4, 6, -18], fov: 44 }],
  );
  return (
    <BlockyScene preset="day" fog={[70, 260]} shadowSize={45} lightTarget={[0, 0, -6]}>
      <Town walkUntil={walkUntil} flingAt={flingAt} crumbleAt={crumbleAt} />
      <CameraRig keys={cam} shake={[
        { start: walkUntil - 0.05, end: walkUntil + 0.9, amount: 0.7, freq: 16 },
        { start: flingAt, end: end, amount: 0.35, freq: 12 },
      ]} />
    </BlockyScene>
  );
};

/* ---------------- ocean surge (b7) ---------------- */

const SurgeScene: React.FC = () => {
  const t = useLocalTime();
  const rel = useRel("b7");
  const len = rel("b7", "end");
  const surge = progress(t, 0.1, len - 0.3, (x) => x);
  const hit = clamp01((surge - 0.68) / 0.2);
  const cam = shots(
    [{ t: 0, pos: [46, 9, 22], target: [-6, 3, -2], fov: 46 }],
    [{ t: len, pos: [52, 11, 26], target: [4, 5, -2], fov: 48 }],
  );
  return (
    <BlockyScene preset="overcast" fog={[60, 220]} shadowSize={45}>
      <Ocean size={[60, 70]} position={[-16, 0, 0]} waveHeight={0.5} surge={surge} surgeHeight={13} speed={1.6} />
      <Ground size={[60, 80]} color={P.sand} position={[44, 0.6, 0]} />
      <Ground size={[50, 80]} color={P.grass} position={[60, 0.9, 0]} />
      {[[24, -8], [27, 3], [31, 12], [26, 18], [34, -16]].map(([x, z], i) => {
        const k = clamp01(hit * 1.4 - hash(i, 2) * 0.4);
        return (
          <group key={i} position={[x + 10 * k * k, 0.6, z]} rotation={[0, 0, -k * 1.2]}>
            <Building floors={2 + (i % 3)} width={4} depth={4} seed={30 + i} />
          </group>
        );
      })}
      {hit > 0 && (
        <Particles count={200} origin={[16, 3, 0]} spread={[2, 2, 30]} velocity={[10, 12, 0]} velocityJitter={[6, 6, 4]} gravity={14} life={1.4} size={0.6}
          colors={[P.waterFoam, P.water, "#ffffff"]} seed={4} intensity={hit} />
      )}
      <CameraRig keys={cam} shake={[{ start: len * 0.55, end: len, amount: 0.5 }]} />
    </BlockyScene>
  );
};

/* ---------------- space: Earth jolts back into rotation (b8) ---------------- */

const RestartScene: React.FC = () => {
  const t = useLocalTime();
  const go = 0.9;
  const spin = t < go ? 0 : 2.6 * (t - go) - (2.6 / 8) * (1 - Math.exp(-(t - go) * 8));
  const rel = useRel("b8");
  const len = rel("b8", "end");
  const cam = shots([{ t: 0, pos: [-10, 8, 96], target: [0, -4, 0], fov: 40 }], [{ t: len, pos: [-4, 10, 108], target: [0, -4, 0], fov: 40 }]);
  return (
    <BlockyScene preset="space" fog={false} keyLightPosition={[70, 25, 60]} stars={1000}>
      <Earth radius={14} spin={spin + 2} />
      <CameraRig keys={cam} shake={[{ start: go - 0.05, end: go + 1, amount: 1.2, freq: 18 }]} />
    </BlockyScene>
  );
};

/* ---------------- ruins swept the other way (b9) ---------------- */

const RuinsScene: React.FC = () => {
  const rel = useRel("b9");
  const len = rel("b9", "end");
  const cam = shots([{ t: 0, pos: [10, 9, 30], target: [-2, 3, -8], fov: 44 }], [{ t: len, pos: [4, 11, 36], target: [-4, 3, -10], fov: 44 }]);
  return (
    <BlockyScene preset="overcast" fog={[50, 200]} shadowSize={45}>
      <Town walkUntil={0} flingAt={0} crumbleAt={0} ruins flingDir={-1} />
      <Particles count={260} origin={[30, 6, -6]} spread={[30, 6, 14]} velocity={[-34, 1, 0]} velocityJitter={[8, 3, 2]} life={2.2} size={0.5} shrink={0.2}
        colors={[P.stone, P.dirt, P.woodDark, "#d9cbb0"]} seed={17} spin={8} />
      <CameraRig keys={cam} shake={[{ start: 0, end: len, amount: 0.45 }]} />
    </BlockyScene>
  );
};

/* ---------------- quiet ending (b10) ---------------- */

const EndScene: React.FC = () => {
  const t = useLocalTime();
  const rel = useRel("b10");
  const len = rel("b10", "end") + 0.8;
  const cam = shots([{ t: 0, pos: [0, 6, 92], target: [0, -4, 0], fov: 40 }], [{ t: len, pos: [0, 14, 150], target: [0, -2, 0], fov: 40 }]);
  return (
    <BlockyScene preset="space" fog={false} keyLightPosition={[70, 25, 60]} stars={1000}>
      <Earth radius={14} spin={0.3 * t + 4} />
      <Sun radius={10} position={[240, 60, 140]} />
      <CameraRig keys={cam} />
    </BlockyScene>
  );
};

export const Episode: React.FC<{ timeline: Timeline }> = ({ timeline }) => {
  const beat = (id: string) => timeline.beats.find((b) => b.id === id)!;
  const b1 = beat("b1"), b2 = beat("b2"), b7 = beat("b7");
  return (
    <EpisodeShell timeline={timeline}>
      <Span from="b1" to="b2"><StopScene /></Span>
      <Span from="b3" to="b6"><TownScene /></Span>
      <Span from="b7" to="b7"><SurgeScene /></Span>
      <Span from="b8" to="b8"><RestartScene /></Span>
      <Span from="b9" to="b9"><RuinsScene /></Span>
      <Span from="b10" to="b10" tail={1}><EndScene /></Span>
      <Flash at={b1.end - 0.65} duration={0.4} strength={0.7} />
      <Flash at={beat("b8").start + 0.9} duration={0.4} strength={0.6} />
      {/* the 5 real seconds, shown in slow motion across the chaos */}
      <Countdown variant="pill" start={b2.start} from={5} duration={b7.end - b2.start} label="slow-mo" />
    </EpisodeShell>
  );
};

void lerp;
