import React, { useMemo } from "react";
import { useCurrentFrame, useVideoConfig } from "remotion";
import * as THREE from "three";
import { hash } from "./noise";
import { P, mixHex, shade } from "./palette";
import { AnimatedVoxels, VoxelGroup, type V3, type VoxelSpec } from "./Voxel";

/** Trunk + layered leaf blob, as voxel specs relative to the tree base. */
export const treeVoxels = (seed: number, height = 4, kind: "round" | "pine" = "round"): VoxelSpec[] => {
  const out: VoxelSpec[] = [];
  for (let y = 0; y < height; y++) out.push({ p: [0, y + 0.5, 0], c: y % 2 ? P.wood : P.woodDark });
  if (kind === "pine") {
    for (let layer = 0; layer < 4; layer++) {
      const r = 3 - layer;
      const y = height - 1 + layer;
      for (let x = -r; x <= r; x++)
        for (let z = -r; z <= r; z++) {
          if (Math.abs(x) + Math.abs(z) > r + 0.5) continue;
          out.push({ p: [x * 0.7, y + 0.5, z * 0.7], c: hash(x * 7 + z * 13 + y, seed) > 0.7 ? P.leafDark : "#2f8f4e", s: 0.7 });
        }
    }
    return out;
  }
  const R = 2;
  for (let x = -R; x <= R; x++)
    for (let y = 0; y <= 3; y++)
      for (let z = -R; z <= R; z++) {
        const d = Math.hypot(x, (y - 1.3) * 1.2, z);
        if (d > 2.4 || hash(x * 31 + y * 17 + z * 7, seed) < 0.12) continue;
        const c = hash(x + y * 5 + z * 11, seed + 1);
        out.push({ p: [x * 0.75, height + y * 0.75, z * 0.75], c: c > 0.75 ? P.leafLight : c > 0.3 ? P.leaf : P.leafDark, s: 0.75 });
      }
  return out;
};

export const Tree: React.FC<{ position?: V3; seed?: number; height?: number; kind?: "round" | "pine"; scale?: number; sway?: number }> = ({
  position = [0, 0, 0], seed = 1, height = 4, kind = "round", scale = 0.6, sway = 0,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const v = useMemo(() => treeVoxels(seed, height, kind), [seed, height, kind]);
  const rz = sway * Math.sin((frame / fps) * 2.2 + seed);
  return <VoxelGroup voxels={v} position={position} scale={scale} rotation={[0, hash(seed, 3) * 6.28, rz]} />;
};

/** Many trees merged into one instanced draw. `avoid` keeps a circle clear (x,z,r). */
export const Forest: React.FC<{ count: number; area: [number, number]; center?: V3; seed?: number; scale?: number; kind?: "round" | "pine" | "mixed"; avoid?: [number, number, number] }> = ({
  count, area, center = [0, 0, 0], seed = 5, scale = 0.6, kind = "mixed", avoid,
}) => {
  const voxels = useMemo(() => {
    const out: VoxelSpec[] = [];
    for (let i = 0; i < count; i++) {
      const x = center[0] + (hash(i, seed) - 0.5) * area[0];
      const z = center[2] + (hash(i, seed + 1) - 0.5) * area[1];
      if (avoid && Math.hypot(x - avoid[0], z - avoid[1]) < avoid[2]) continue;
      const k = kind === "mixed" ? (hash(i, seed + 2) > 0.5 ? "pine" : "round") : kind;
      const h = 3 + Math.floor(hash(i, seed + 3) * 3);
      for (const v of treeVoxels(seed * 50 + i, h, k)) {
        const s = (typeof v.s === "number" ? v.s : 1) * scale;
        out.push({ p: [x / scale + v.p[0], center[1] / scale + v.p[1], z / scale + v.p[2]], c: v.c, s: s / scale });
      }
    }
    return out;
  }, [count, area[0], area[1], center[0], center[1], center[2], seed, scale, kind, avoid?.[0], avoid?.[1], avoid?.[2]]); // eslint-disable-line
  return <VoxelGroup voxels={voxels} size={scale} />;
};

/**
 * Animated voxel ocean: a grid of columns whose heights follow travelling waves.
 * `tilt` (radians) leans the whole water surface (for sloshing oceans); `surge` pushes a big wave along +x.
 */
export const Ocean: React.FC<{
  size?: [number, number];
  cell?: number;
  position?: V3;
  waveHeight?: number;
  speed?: number;
  color?: string;
  deepColor?: string;
  /** 0..1 travelling tsunami-like surge along +x */
  surge?: number;
  surgeHeight?: number;
  tilt?: number;
}> = ({ size = [40, 40], cell = 1, position = [0, 0, 0], waveHeight = 0.5, speed = 1, color = P.water, deepColor = P.waterDeep, surge = -1, surgeHeight = 6, tilt = 0 }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const t = (frame / fps) * speed;
  const [nx, nz] = [Math.round(size[0] / cell), Math.round(size[1] / cell)];
  const cTop = useMemo(() => new THREE.Color(), []);
  const surgeX = surge >= 0 ? -size[0] / 2 + surge * size[0] * 1.3 : -9999;
  return (
    <AnimatedVoxels
      count={nx * nz}
      position={position}
      roughness={0.3}
      receiveShadow
      update={(i, o, c) => {
        const ix = i % nx, iz = Math.floor(i / nx);
        const x = (ix - nx / 2 + 0.5) * cell, z = (iz - nz / 2 + 0.5) * cell;
        let h = waveHeight * (Math.sin(x * 0.35 + t * 1.6) * 0.6 + Math.sin(z * 0.5 - t * 1.1) * 0.4 + Math.sin((x + z) * 0.2 + t) * 0.3);
        const ds = x - surgeX;
        if (surge >= 0) h += surgeHeight * Math.exp(-(ds * ds) / (ds < 0 ? 60 : 14));
        h += Math.tan(tilt) * x;
        const top = Math.round(h * 2) / 2;
        o.position.set(x, top / 2 - 0.5, z);
        o.scale.set(cell, top + 1, cell);
        const k = Math.min(1, Math.max(0, (top + waveHeight) / (2 * waveHeight + 0.001)));
        c.set(mixHex(deepColor, color, 0.55 + 0.45 * k));
        if ((waveHeight > 0.6 && top > waveHeight * 1.5) || (surge >= 0 && Math.abs(ds) < 1.6 && h > 1.5)) c.set(mixHex(color, P.waterFoam, 0.75));
        void cTop;
      }}
    />
  );
};

/** Puffy voxel cloud; drifts along +x at `drift` units/s. */
export const Cloud: React.FC<{ position?: V3; seed?: number; scale?: number; drift?: number; color?: string; opacity?: number }> = ({
  position = [0, 12, 0], seed = 1, scale = 1, drift = 0.4, color = "#ffffff", opacity = 0.95,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const v = useMemo(() => {
    const out: VoxelSpec[] = [];
    const n = 5 + Math.floor(hash(seed, 1) * 4);
    for (let i = 0; i < n; i++) {
      const x = (i - n / 2) * 1.1 + hash(i, seed) * 0.6;
      const h = 1 + Math.floor(hash(i, seed + 2) * 2.5);
      for (let y = 0; y < h; y++)
        for (let z = -1; z <= 1; z++) {
          if (hash(i * 9 + y * 3 + z, seed + 4) < 0.15) continue;
          out.push({ p: [x, y, z], c: y === h - 1 ? color : shade(color, -0.06), s: 1.2 });
        }
    }
    return out;
  }, [seed, color]);
  const dx = (frame / fps) * drift;
  return <VoxelGroup voxels={v} position={[position[0] + dx, position[1], position[2]]} scale={scale} castShadow={false} opacity={opacity} />;
};

/** Ground slab helper (flat grass/sand/etc.). */
export const Ground: React.FC<{ size?: [number, number]; color?: string; position?: V3; thickness?: number }> = ({ size = [60, 60], color = P.grass, position = [0, 0, 0], thickness = 1 }) => (
  <mesh position={[position[0], position[1] - thickness / 2, position[2]]} receiveShadow>
    <boxGeometry args={[size[0], thickness, size[1]]} />
    <meshStandardMaterial color={color} roughness={0.95} flatShading />
  </mesh>
);
