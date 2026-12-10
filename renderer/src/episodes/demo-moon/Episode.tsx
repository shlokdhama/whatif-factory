import React, { useMemo } from "react";
import {
  BeatScene, BlockyScene, Building, CameraRig, Dust, Earth, EpisodeShell, Flash, Forest, Glow, Ground, Humanoid, Moon,
  Ocean, P, Span, Sparkles, Stars, Sun, Terrain, Tree, Voxel, VoxelGroup, clamp01, hash, lerp, mixHex, orbit, progress,
  shots, useLocalTime, useSpanLength, type Timeline, type V3, type VoxelSpec,
} from "../../blocky";

/* ---------------- b1-b2: the Moon vanishes over a sleepy town ---------------- */

const MOON_POS: V3 = [-6, 46, -110];

const Town: React.FC = () => (
  <group>
    <Ground size={[260, 260]} color="#3f7a3a" />
    <Terrain width={70} depth={26} seed={3} amplitude={9} scale={12} position={[0, -1, -55]} />
    {[
      [-11, -20, 4, 4], [-4, -26, 5, 5], [6, -22, 3, 6], [12, -28, 6, 4], [-17, -30, 5, 5], [18, -19, 3, 6],
    ].map(([x, z, floors, s], i) => (
      <Building key={i} position={[x, 0, z]} floors={floors} width={s} depth={s} seed={40 + i} litFraction={0.55} />
    ))}
    <Forest count={22} area={[70, 30]} center={[0, 0, -8]} seed={8} avoid={[0, 6, 9]} />
    <Tree position={[-7, 0, 3]} seed={3} height={5} />
    <Tree position={[7, 0, -3]} seed={9} kind="pine" />
  </group>
);

const VanishingMoon: React.FC<{ vanishAt: number }> = ({ vanishAt }) => {
  const t = useLocalTime();
  // wobble, swell, then collapse to nothing
  const swell = progress(t, vanishAt - 0.5, vanishAt, (x) => x);
  const collapse = progress(t, vanishAt, vanishAt + 0.35, (x) => x * x);
  const s = (1 + 0.18 * swell) * (1 - collapse);
  const jitter = t > vanishAt - 0.5 && t < vanishAt ? Math.sin(t * 70) * 0.4 : 0;
  return (
    <group position={[MOON_POS[0] + jitter, MOON_POS[1], MOON_POS[2]]}>
      {s > 0.001 && (
        <group scale={s}>
          <Moon radius={11} spin={t * 0.05} />
          <Glow radius={17} color="#dfe9ff" intensity={0.9} power={1.8} />
          <Glow radius={28} color="#9fb6ff" intensity={0.35} power={1.2} />
        </group>
      )}
      {t > vanishAt - 0.05 && t < vanishAt + 2.5 && (
        <group position={[0, 0, 0]}>
          <Sparkles radius={10} count={160} seed={4} colors={["#ffffff", "#dfe9ff", "#fff3b0"]} />
        </group>
      )}
    </group>
  );
};

const MoonVanishScene: React.FC = () => {
  const t = useLocalTime();
  const len = useSpanLength("b1", "b2");
  const vanishAt = 3.75;
  const dark = progress(t, vanishAt + 0.2, vanishAt + 2.6);
  const cam = shots(
    [{ t: 0, pos: [0.5, 1.4, 14], target: [-1.5, 13, -40], fov: 52 }],
    [{ t: 3.4, pos: [0.4, 1.4, 12.8], target: [-2, 15, -45], fov: 48 }],
    [{ t: 5.4, pos: [0.4, 1.4, 12.8], target: [-2, 15, -45], fov: 48 }],
    [{ t: len - 0.2, pos: [22, 17, 34], target: [0, 3, -8], fov: 42 }],
  );
  return (
    <BlockyScene
      preset="night"
      fog={[70, 260]}
      lightIntensity={lerp(1.35, 0.8, dark)}
      skyColors={[mixHex("#0c1640", "#040818", dark), mixHex("#2a3c7a", "#121c48", dark), mixHex("#33427a", "#16204a", dark)]}
      keyLightPosition={[-20, 40, -60]}
      stars={false}
    >
      <Stars count={700} opacity={1} />
      <Town />
      <Humanoid position={[1.4, 0, 5]} rotationY={Math.PI * 1.06} pose={t < vanishAt + 0.6 ? "lookUp" : "panic"} seed={7} />
      <Humanoid position={[-0.9, 0, 5.6]} rotationY={Math.PI * 0.95} scale={0.8} pose={t < vanishAt + 0.9 ? "lookUp" : "point"} seed={12} />
      <VanishingMoon vanishAt={vanishAt} />
      <CameraRig keys={cam} shake={[{ start: vanishAt - 0.1, end: vanishAt + 0.7, amount: 0.18 }]} />
    </BlockyScene>
  );
};

/* ---------------- b3-b4: tides shrink, tide pools dry ---------------- */

const beachHeight = (x: number, z: number) => Math.round(-x / 5 + 1 + 0.6 * Math.sin(z * 0.35));

const Beach: React.FC<{ rocks?: boolean }> = ({ rocks = true }) => {
  const voxels = useMemo(() => {
    const out: VoxelSpec[] = [];
    for (let x = -26; x <= 22; x++)
      for (let z = -22; z <= 22; z++) {
        const h = beachHeight(x, z);
        for (let y = h - 2; y <= h; y++) {
          const wet = h <= 0;
          out.push({ p: [x, y, z], c: y < h ? P.sandDark : wet ? mixHex(P.sand, "#b89a5a", 0.5) : mixHex(P.sand, "#fff0c0", hash(x * 99 + z, 2) * 0.4) });
        }
      }
    // rocks around the tide pool at (-6, 8)
    for (let i = 0; i < (rocks ? 26 : 0); i++) {
      const a = (i / 26) * Math.PI * 2;
      const r = 3.6 + hash(i, 5) * 0.8;
      const x = Math.round(-6 + Math.cos(a) * r), z = Math.round(8 + Math.sin(a) * r);
      const h = beachHeight(x, z) + 1 + Math.floor(hash(i, 6) * 2);
      for (let y = beachHeight(x, z) + 1; y <= h; y++) out.push({ p: [x, y, z], c: hash(i + y, 7) > 0.5 ? P.rock : "#6b6e78" });
    }
    return out;
  }, [rocks]);
  return <VoxelGroup voxels={voxels} />;
};

const Crab: React.FC<{ position: V3; seed: number }> = ({ position, seed }) => {
  const t = useLocalTime();
  const x = position[0] + Math.sin(t * 1.6 + seed) * 0.5;
  const c = "#e8553a";
  return (
    <group position={[x, position[1], position[2]]} rotation={[0, hash(seed, 1) * 6, 0]} scale={0.55}>
      <Voxel position={[0, 0.35, 0]} size={[1.1, 0.5, 0.8]} color={c} />
      <Voxel position={[-0.75, 0.45, 0.45]} size={[0.4, 0.35, 0.35]} color={c} rotation={[0, 0, Math.sin(t * 6 + seed) * 0.3]} />
      <Voxel position={[0.75, 0.45, 0.45]} size={[0.4, 0.35, 0.35]} color={c} rotation={[0, 0, -Math.sin(t * 6 + seed) * 0.3]} />
      <Voxel position={[-0.2, 0.7, 0.35]} size={[0.12, 0.25, 0.12]} color="#15151c" />
      <Voxel position={[0.2, 0.7, 0.35]} size={[0.12, 0.25, 0.12]} color="#15151c" />
      {[-0.45, 0, 0.45].map((dz, i) => (
        <React.Fragment key={i}>
          <Voxel position={[-0.65, 0.12, dz * 0.6]} size={[0.4, 0.1, 0.1]} color="#c9442c" />
          <Voxel position={[0.65, 0.12, dz * 0.6]} size={[0.4, 0.1, 0.1]} color="#c9442c" />
        </React.Fragment>
      ))}
    </group>
  );
};

const Starfish: React.FC<{ position: V3; color?: string }> = ({ position, color = "#ff8a3d" }) => (
  <group position={position} scale={0.5}>
    <Voxel position={[0, 0.1, 0]} size={[0.6, 0.2, 0.6]} color={color} />
    {[0, 1, 2, 3, 4].map((i) => (
      <Voxel key={i} position={[Math.cos((i / 5) * 6.283) * 0.6, 0.1, Math.sin((i / 5) * 6.283) * 0.6]} size={[0.7, 0.16, 0.3]} rotation={[0, -(i / 5) * 6.283, 0]} color={color} />
    ))}
  </group>
);

const TideScene: React.FC = () => {
  const t = useLocalTime();
  const len = useSpanLength("b3", "b4");
  const b3len = useSpanLength("b3");
  // time-lapse tide: big range first, then shrinks to ~1/3
  const shrink = progress(t, 2.5, 5.5);
  const amp = lerp(2.4, 0.8, shrink);
  const level = -0.5 + amp * Math.sin(t * 2.2);
  // pool dries during b4
  const dry = progress(t, b3len + 0.5, len - 0.5);
  const poolY = beachHeight(-6, 8) + 0.6;
  const cam = shots(
    [{ t: 0, pos: [-34, 26, 14], target: [8, -2, -2], fov: 46 }],
    [{ t: b3len - 0.3, pos: [-30, 22, 12], target: [8, -2, -2], fov: 46 }],
    [{ t: b3len + 1.2, pos: [-15, 11, 19], target: [-6, poolY - 1, 8], fov: 42 }],
    [{ t: len, pos: [-13.5, 9.5, 17.5], target: [-6, poolY - 1, 8], fov: 40 }],
  );
  return (
    <BlockyScene preset="sunset" fog={[70, 260]} lightTarget={[0, 0, 0]} shadowSize={35} keyLightPosition={[60, 25, -10]}>
      <Beach />
      <Ocean size={[70, 70]} position={[30, level, 0]} waveHeight={0.35} speed={1.4} />
      {/* tide pool water */}
      <Voxel position={[-6, poolY - 0.35 * dry, 8]} size={[5.6, Math.max(0.05, 1.2 * (1 - dry)), 5.6]} color={P.water} opacity={0.85} roughness={0.2} castShadow={false} />
      {dry > 0.1 && dry < 0.95 && <Sparkles position={[-6, poolY + 1, 8]} radius={2.4} count={30} seed={3} />}
      <Crab position={[-5, poolY - 0.2, 7]} seed={1} />
      <Crab position={[-7.5, poolY - 0.2, 9.5]} seed={2} />
      <Starfish position={[-4.8, poolY - 0.4, 9.6]} />
      <Starfish position={[-7.6, poolY - 0.4, 6.8]} color="#c45cff" />
      <Sun radius={9} position={[160, 12, -30]} />
      <CameraRig keys={cam} />
    </BlockyScene>
  );
};

/* ---------------- b5: confused turtle hatchlings at night ---------------- */

const Hatchling: React.FC<{ seed: number }> = ({ seed }) => {
  const t = useLocalTime();
  const ang = hash(seed, 1) * Math.PI * 2;
  const wander = Math.sin(t * 0.9 + seed) * 0.8;
  const dist = t * (0.5 + hash(seed, 2) * 0.5);
  const a = ang + wander;
  const x = 4 + (hash(seed, 3) - 0.5) * 8 + Math.cos(ang) * dist;
  const z = -2 + (hash(seed, 4) - 0.5) * 8 + Math.sin(ang) * dist;
  const step = Math.sin(t * 10 + seed) * 0.35;
  return (
    <group position={[x, beachHeight(Math.round(x), Math.round(z)) + 0.5, z]} rotation={[0, -a + Math.PI / 2, 0]} scale={0.7}>
      <Voxel position={[0, 0.3, 0]} size={[1.0, 0.45, 1.2]} color="#3c6b3a" />
      <Voxel position={[0, 0.5, 0]} size={[0.7, 0.2, 0.85]} color="#557f4a" />
      <Voxel position={[0, 0.3, 0.8]} size={[0.45, 0.35, 0.45]} color="#7a8f6a" />
      <Voxel position={[-0.65, 0.15, 0.35]} size={[0.5, 0.1, 0.25]} color="#5f7a55" rotation={[0, step, 0]} />
      <Voxel position={[0.65, 0.15, 0.35]} size={[0.5, 0.1, 0.25]} color="#5f7a55" rotation={[0, -step, 0]} />
    </group>
  );
};

const TurtleScene: React.FC = () => {
  const t = useLocalTime();
  const len = useSpanLength("b5");
  const cam = shots(
    [{ t: 0, pos: [-9, 9, 12], target: [5, 0, -3], fov: 44 }],
    [{ t: len, pos: [-5, 6.5, 8], target: [5, 0, -3], fov: 42 }],
  );
  return (
    <BlockyScene preset="night" fog={[60, 200]} lightIntensity={1.5} stars={600} exposure={1.25}>
      <Beach rocks={false} />
      <Ocean size={[70, 70]} position={[30, -0.7 + 0.5 * Math.sin(t * 1.2), 0]} waveHeight={0.3} color="#2a5fb0" deepColor="#163a78" />
      {Array.from({ length: 16 }, (_, i) => <Hatchling key={i} seed={i + 1} />)}
      {/* distant town lights pulling them the wrong way */}
      <Building position={[-28, 0, -10]} floors={5} width={5} depth={5} seed={3} litFraction={0.8} />
      <Building position={[-34, 0, 2]} floors={7} width={5} depth={4} seed={5} litFraction={0.8} />
      <Dust center={[-2, 3, 4]} area={[20, 6, 20]} count={60} color="#cfe0ff" />
      <CameraRig keys={cam} />
    </BlockyScene>
  );
};

/* ---------------- b6-b7: Earth's tilt wobbles; the Moon returns ---------------- */

const SpaceScene: React.FC = () => {
  const t = useLocalTime();
  const len6 = useSpanLength("b6");
  const len = useSpanLength("b6", "b7");
  const wobble = progress(t, 1.5, len6 - 1);
  const back = progress(t, len6, len6 + 1.5);
  const tilt = 0.41 + (1 - back) * wobble * (0.65 * Math.sin(t * 2.1) + 0.25 * Math.sin(t * 5.3));
  const moonIn = clamp01((t - len6 - 0.3) / 0.6);
  const moonScale = moonIn <= 0 ? 0 : 1 + 0.25 * Math.sin(moonIn * Math.PI) * (1 - moonIn);
  const moonAng = 0.9 + (t - len6) * 0.25;
  const cam = shots(
    orbit(0, len6, [0, 0, 0], 88, 10, -0.4, 0.35, { fov: 40, targetY: 0 }),
    [{ t: len, pos: [30, 26, 140], target: [-8, 2, 0], fov: 40 }],
  );
  return (
    <BlockyScene preset="space" fog={false} keyLightPosition={[80, 20, 60]} stars={1100}>
      <Earth radius={14} spin={t * 0.6} tilt={tilt} />
      {/* axis marker shows the wobble */}
      <group rotation={[0, 0, tilt]}>
        <Voxel position={[0, 19.5, 0]} size={[0.6, 7, 0.6]} color="#ff3d6e" emissive="#ff3d6e" emissiveIntensity={0.6} castShadow={false} />
        <Voxel position={[0, -19.5, 0]} size={[0.6, 7, 0.6]} color="#ff3d6e" emissive="#ff3d6e" emissiveIntensity={0.6} castShadow={false} />
      </group>
      {moonScale > 0 && (
        <group position={[Math.cos(moonAng) * -42, 8, Math.sin(moonAng) * 30]} scale={moonScale}>
          <Moon radius={4} spin={t * 0.1} />
          {moonIn < 1 && <Sparkles radius={6} count={80} seed={11} />}
        </group>
      )}
      <Sun radius={10} position={[260, 60, 160]} />
      <CameraRig keys={cam} shake={[{ start: 2, end: len6 - 1, amount: 0.15, freq: 6 }]} />
    </BlockyScene>
  );
};

export const Episode: React.FC<{ timeline: Timeline }> = ({ timeline }) => {
  const b1 = timeline.beats[0];
  return (
    <EpisodeShell timeline={timeline}>
      <Span from="b1" to="b2"><MoonVanishScene /></Span>
      <Span from="b3" to="b4"><TideScene /></Span>
      <BeatScene id="b5"><TurtleScene /></BeatScene>
      <Span from="b6" to="b7"><SpaceScene /></Span>
      <Flash at={b1.start + 3.75} duration={0.45} color="#e8f0ff" strength={0.75} />
    </EpisodeShell>
  );
};
