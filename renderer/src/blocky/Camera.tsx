import React from "react";
import { useThree } from "@react-three/fiber";
import { Easing, useCurrentFrame, useVideoConfig } from "remotion";
import * as THREE from "three";
import { noise2 } from "./noise";
import type { V3 } from "./Voxel";

export type CamKey = {
  /** time in seconds */
  t: number;
  pos: V3;
  target: V3;
  fov?: number;
  /** easing INTO this key (default inOut cubic) */
  ease?: (x: number) => number;
};

export type Shake = { start: number; end: number; amount?: number; freq?: number };

const lerp = (a: number, b: number, k: number) => a + (b - a) * k;

export const sampleKeys = (keys: CamKey[], t: number) => {
  if (t <= keys[0].t) return { pos: keys[0].pos, target: keys[0].target, fov: keys[0].fov ?? 40 };
  const last = keys[keys.length - 1];
  if (t >= last.t) return { pos: last.pos, target: last.target, fov: last.fov ?? 40 };
  let i = 0;
  while (i < keys.length - 1 && keys[i + 1].t < t) i++;
  const a = keys[i], b = keys[i + 1];
  const k = (b.ease ?? Easing.inOut(Easing.cubic))((t - a.t) / Math.max(0.0001, b.t - a.t));
  return {
    pos: [lerp(a.pos[0], b.pos[0], k), lerp(a.pos[1], b.pos[1], k), lerp(a.pos[2], b.pos[2], k)] as V3,
    target: [lerp(a.target[0], b.target[0], k), lerp(a.target[1], b.target[1], k), lerp(a.target[2], b.target[2], k)] as V3,
    fov: lerp(a.fov ?? 40, b.fov ?? 40, k),
  };
};

/**
 * Drives the scene camera from keyframes (time in seconds). Put exactly one inside a BlockyScene.
 * Shakes add deterministic jitter between start/end with a smooth envelope.
 */
export const CameraRig: React.FC<{ keys: CamKey[]; shake?: Shake[]; roll?: number }> = ({ keys, shake = [], roll = 0 }) => {
  const camera = useThree((s) => s.camera) as THREE.PerspectiveCamera;
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const t = frame / fps;
  const s = sampleKeys(keys, t);
  let sx = 0, sy = 0, sz = 0;
  for (const sh of shake) {
    if (t < sh.start || t > sh.end) continue;
    const env = Math.sin(Math.PI * Math.min(1, (t - sh.start) / Math.max(0.001, sh.end - sh.start)));
    const f = sh.freq ?? 14, a = (sh.amount ?? 0.4) * env;
    sx += (noise2(t * f, 1.3) - 0.5) * 2 * a;
    sy += (noise2(t * f, 7.7) - 0.5) * 2 * a;
    sz += (noise2(t * f, 3.1) - 0.5) * 2 * a * 0.5;
  }
  camera.position.set(s.pos[0] + sx, s.pos[1] + sy, s.pos[2] + sz);
  camera.up.set(Math.sin(roll), Math.cos(roll), 0);
  camera.lookAt(s.target[0] + sx * 0.3, s.target[1] + sy * 0.3, s.target[2]);
  if (Math.abs(camera.fov - s.fov) > 1e-4) {
    camera.fov = s.fov;
    camera.updateProjectionMatrix();
  }
  return null;
};

// ---------- key builders (compose them: [...dolly(...), ...orbit(...)]) ----------

/** Straight move between two framings. */
export const dolly = (t0: number, t1: number, from: { pos: V3; target: V3; fov?: number }, to: { pos: V3; target: V3; fov?: number }, ease?: (x: number) => number): CamKey[] => [
  { t: t0, ...from },
  { t: t1, ...to, ease },
];

/** Circle around `center` from angle a0 to a1 (radians), sampled into keys. */
export const orbit = (t0: number, t1: number, center: V3, radius: number, height: number, a0: number, a1: number, opts: { fov?: number; steps?: number; targetY?: number } = {}): CamKey[] => {
  const steps = opts.steps ?? 24;
  const out: CamKey[] = [];
  for (let i = 0; i <= steps; i++) {
    const k = i / steps;
    const a = a0 + (a1 - a0) * k;
    out.push({
      t: t0 + (t1 - t0) * k,
      pos: [center[0] + Math.sin(a) * radius, center[1] + height, center[2] + Math.cos(a) * radius],
      target: [center[0], opts.targetY ?? center[1], center[2]],
      fov: opts.fov,
      ease: (x) => x, // linear between samples -> smooth constant-speed orbit
    });
  }
  return out;
};

/** Push in (or pull out) along the line from pos to target. `amount` 0..1 of the distance. */
export const pushIn = (t0: number, t1: number, pos: V3, target: V3, amount = 0.4, fov?: number, ease?: (x: number) => number): CamKey[] => {
  const p2: V3 = [pos[0] + (target[0] - pos[0]) * amount, pos[1] + (target[1] - pos[1]) * amount, pos[2] + (target[2] - pos[2]) * amount];
  return [
    { t: t0, pos, target, fov },
    { t: t1, pos: p2, target, fov, ease: ease ?? Easing.out(Easing.cubic) },
  ];
};

/** Hold a framing (useful between moves). */
export const hold = (t0: number, t1: number, pos: V3, target: V3, fov?: number): CamKey[] => [
  { t: t0, pos, target, fov },
  { t: t1, pos, target, fov },
];

/** Concatenate key lists, dropping keys that go backwards in time. */
export const shots = (...lists: CamKey[][]): CamKey[] => {
  const out: CamKey[] = [];
  for (const k of lists.flat()) if (!out.length || k.t > out[out.length - 1].t) out.push(k);
  return out;
};
