import React from "react";
import { useCurrentFrame, useVideoConfig } from "remotion";
import { hash } from "./noise";
import { P, mixHex } from "./palette";
import { AnimatedVoxels, type V3 } from "./Voxel";

export type ParticleOptions = {
  count: number;
  origin?: V3;
  /** spawn box half-size */
  spread?: V3;
  /** base velocity + random spread per axis (units/s) */
  velocity?: V3;
  velocityJitter?: V3;
  gravity?: number;
  /** particle lifetime in seconds */
  life?: number;
  /** loop forever (emitter) or fire once at `startTime` (burst) */
  loop?: boolean;
  startTime?: number;
  size?: number;
  /** shrink towards end of life (0 none, 1 to zero) */
  shrink?: number;
  colors?: string[];
  /** colour over life: blend from colors[0] .. colors[n-1] */
  colorOverLife?: boolean;
  spin?: number;
  seed?: number;
  emissive?: string;
  opacity?: number;
  /** stop emitting (0..1 fade) */
  intensity?: number;
  floorY?: number | null;
};

/** Deterministic particle system: every particle's state is a pure function of time. */
export const Particles: React.FC<ParticleOptions> = ({
  count, origin = [0, 0, 0], spread = [1, 0, 1], velocity = [0, 2, 0], velocityJitter = [1, 1, 1], gravity = 0, life = 2, loop = true,
  startTime = 0, size = 0.3, shrink = 0.8, colors = ["#ffffff"], colorOverLife = false, spin = 2, seed = 1, emissive, opacity = 1, intensity = 1, floorY = null,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const t = frame / fps - startTime;
  return (
    <AnimatedVoxels
      count={count}
      emissive={emissive}
      emissiveIntensity={1.2}
      opacity={opacity}
      castShadow={false}
      update={(i, o, c) => {
        if (t < 0) return false;
        if (hash(i, seed + 99) > intensity) return false;
        const delay = loop ? hash(i, seed) * life : hash(i, seed) * life * 0.15;
        let age = t - delay;
        if (loop) age = ((age % life) + life) % life;
        if (age < 0 || age > life) return false;
        const k = age / life;
        const j = (a: number, axis: number) => (hash(i, seed + 10 + axis) - 0.5) * 2 * a;
        const vx = velocity[0] + j(velocityJitter[0], 0), vy = velocity[1] + j(velocityJitter[1], 1), vz = velocity[2] + j(velocityJitter[2], 2);
        let y = origin[1] + j(spread[1], 4) + vy * age - 0.5 * gravity * age * age;
        if (floorY !== null && y < floorY) y = floorY;
        o.position.set(origin[0] + j(spread[0], 3) + vx * age, y, origin[2] + j(spread[2], 5) + vz * age);
        o.rotation.set(age * spin * hash(i, seed + 6), age * spin * hash(i, seed + 7), 0);
        o.scale.setScalar(size * (0.6 + 0.8 * hash(i, seed + 8)) * (1 - shrink * k));
        if (colorOverLife && colors.length > 1) {
          const f = k * (colors.length - 1);
          const a = Math.floor(f);
          c.set(mixHex(colors[a], colors[Math.min(colors.length - 1, a + 1)], f - a));
        } else c.set(colors[Math.floor(hash(i, seed + 9) * colors.length)]);
      }}
    />
  );
};

/** Rising flames + embers. */
export const Fire: React.FC<{ position?: V3; scale?: number; count?: number; seed?: number; intensity?: number }> = ({ position = [0, 0, 0], scale = 1, count = 140, seed = 4, intensity = 1 }) => (
  <group position={position} scale={scale}>
    <Particles count={count} spread={[0.8, 0.1, 0.8]} velocity={[0, 2.6, 0]} velocityJitter={[0.4, 0.8, 0.4]} life={1.1} size={0.45} shrink={0.95}
      colors={P.fire} colorOverLife emissive="#ff8a2a" seed={seed} intensity={intensity} />
    <Particles count={Math.round(count / 3)} spread={[0.6, 0.1, 0.6]} velocity={[0, 4, 0]} velocityJitter={[1, 1.5, 1]} life={1.8} size={0.12} shrink={0.5}
      colors={["#ffe08a", "#ffb347"]} emissive="#ffb347" seed={seed + 1} intensity={intensity} />
  </group>
);

/** Billowing smoke column. */
export const Smoke: React.FC<{ position?: V3; scale?: number; count?: number; seed?: number; intensity?: number }> = ({ position = [0, 0, 0], scale = 1, count = 80, seed = 6, intensity = 1 }) => (
  <group position={position} scale={scale}>
    <Particles count={count} spread={[0.8, 0.2, 0.8]} velocity={[0.4, 2.2, 0]} velocityJitter={[0.6, 0.6, 0.6]} life={3.5} size={1.1} shrink={-0.8}
      colors={P.smoke} seed={seed} opacity={0.75} intensity={intensity} spin={0.6} />
  </group>
);

/** Ambient floating dust motes. */
export const Dust: React.FC<{ area?: V3; center?: V3; count?: number; seed?: number; color?: string }> = ({ area = [30, 15, 30], center = [0, 6, 0], count = 160, seed = 8, color = "#fff6dd" }) => (
  <Particles count={count} origin={center} spread={[area[0] / 2, area[1] / 2, area[2] / 2]} velocity={[0.3, 0.15, 0]} velocityJitter={[0.2, 0.2, 0.2]}
    life={8} size={0.09} shrink={0} colors={[color]} emissive={color} seed={seed} opacity={0.8} />
);

/** Twinkly sparkles (magic, highlights, "poof"). */
export const Sparkles: React.FC<{ position?: V3; radius?: number; count?: number; seed?: number; colors?: string[] }> = ({ position = [0, 0, 0], radius = 2, count = 60, seed = 9, colors = P.sparkle }) => (
  <Particles count={count} origin={position} spread={[radius, radius, radius]} velocity={[0, 0.4, 0]} velocityJitter={[0.3, 0.3, 0.3]}
    life={1.4} size={0.16} shrink={1} colors={colors} emissive="#ffffff" seed={seed} spin={6} />
);

/** One-shot explosion of chunky debris at `startTime` (seconds, absolute). */
export const Debris: React.FC<{ position?: V3; startTime: number; count?: number; power?: number; colors?: string[]; seed?: number; size?: number; floorY?: number }> = ({
  position = [0, 0, 0], startTime, count = 120, power = 10, colors = [P.stone, P.dirt, P.stoneDark], seed = 12, size = 0.5, floorY = 0,
}) => (
  <Particles count={count} origin={position} spread={[0.6, 0.6, 0.6]} velocity={[0, power * 0.7, 0]} velocityJitter={[power, power * 0.5, power]}
    gravity={18} life={3} loop={false} startTime={startTime} size={size} shrink={0.3} colors={colors} seed={seed} spin={5} floorY={floorY} />
);

/** Falling rain or snow over an area. */
export const Precipitation: React.FC<{ kind?: "rain" | "snow"; area?: [number, number]; height?: number; count?: number; seed?: number }> = ({
  kind = "rain", area = [40, 40], height = 25, count = 400, seed = 14,
}) => (
  <Particles count={count} origin={[0, height, 0]} spread={[area[0] / 2, 2, area[1] / 2]}
    velocity={kind === "rain" ? [0, -22, 0] : [0.4, -2.5, 0]} velocityJitter={kind === "rain" ? [0, 2, 0] : [0.5, 0.4, 0.5]}
    life={kind === "rain" ? height / 20 : height / 2.4} size={kind === "rain" ? 0.08 : 0.16} shrink={0}
    colors={kind === "rain" ? ["#9fc9ff"] : ["#ffffff"]} seed={seed} opacity={kind === "rain" ? 0.7 : 0.95} spin={kind === "rain" ? 0 : 1} />
);

void mixHex;
