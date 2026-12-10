import React, { useMemo } from "react";
import { useCurrentFrame, useVideoConfig } from "remotion";
import { hash } from "./noise";
import { P, pick, shade } from "./palette";
import { Voxel, VoxelGroup, type V3, type VoxelSpec } from "./Voxel";

export type BuildingSpec = { p: V3; w: number; d: number; floors: number; color: string; seed: number };

/** Windows on all four faces of a building, as voxel specs (one instanced draw for a whole city). */
const windowVoxels = (b: BuildingSpec, litFraction: number, floorH: number): VoxelSpec[] => {
  const out: VoxelSpec[] = [];
  const [bx, , bz] = b.p;
  const cols = (len: number) => Math.max(1, Math.floor((len - 0.6) / 1.0));
  for (let f = 0; f < b.floors; f++) {
    const y = 0.75 + f * floorH;
    const faces: [number, number, number, number, boolean][] = [
      [0, b.d / 2 + 0.03, b.w, 0, true], [0, -b.d / 2 - 0.03, b.w, Math.PI, true],
      [b.w / 2 + 0.03, 0, b.d, Math.PI / 2, false], [-b.w / 2 - 0.03, 0, b.d, -Math.PI / 2, false],
    ];
    faces.forEach(([ox, oz, len], fi) => {
      const n = cols(len);
      for (let k = 0; k < n; k++) {
        const off = -len / 2 + (len / n) * (k + 0.5);
        const along: V3 = fi < 2 ? [off, 0, 0] : [0, 0, off];
        const lit = hash(f * 97 + k * 13 + fi * 7, b.seed) < litFraction;
        out.push({
          p: [bx + ox + along[0], y, bz + oz + along[2]],
          c: lit ? P.windowLit : P.windowDark,
          s: fi < 2 ? [0.5, 0.62, 0.06] : [0.06, 0.62, 0.5],
        });
      }
    });
  }
  return out;
};

/** One building: body, roof trim, windows. Feet at y=0. */
export const Building: React.FC<{ position?: V3; width?: number; depth?: number; floors?: number; color?: string; litFraction?: number; seed?: number }> = ({
  position = [0, 0, 0], width = 4, depth = 4, floors = 6, color, litFraction = 0.35, seed = 1,
}) => {
  const floorH = 1.4;
  const col = color ?? pick(P.building, hash(seed, 5));
  const spec: BuildingSpec = { p: [0, 0, 0], w: width, d: depth, floors, color: col, seed };
  const wins = useMemo(() => windowVoxels(spec, litFraction, floorH), [width, depth, floors, litFraction, seed]); // eslint-disable-line
  const h = floors * floorH + 0.3;
  return (
    <group position={position}>
      <Voxel position={[0, h / 2, 0]} size={[width, h, depth]} color={col} />
      <Voxel position={[0, h + 0.15, 0]} size={[width + 0.3, 0.3, depth + 0.3]} color={shade(col, -0.25)} />
      <VoxelGroup voxels={wins} castShadow={false} emissive={litFraction > 0 ? P.windowLit : undefined} emissiveIntensity={0.25} />
    </group>
  );
};

export type CityProps = {
  rows?: number;
  cols?: number;
  /** block pitch (building + street) */
  spacing?: number;
  seed?: number;
  litFraction?: number;
  minFloors?: number;
  maxFloors?: number;
  position?: V3;
  /** 0..1: buildings crumble/sink with per-building delays (destruction topics) */
  collapse?: number;
  /** leave the centre block empty (room for a hero object) */
  emptyCenter?: boolean;
  /** show roads and ground slab */
  ground?: boolean;
};

/** A grid of city blocks with roads. Origin at the centre, ground at y=0. */
export const City: React.FC<CityProps> = ({
  rows = 5, cols = 5, spacing = 7, seed = 11, litFraction = 0.3, minFloors = 3, maxFloors = 12, position, collapse = 0, emptyCenter = false, ground = true,
}) => {
  const buildings = useMemo(() => {
    const out: BuildingSpec[] = [];
    for (let r = 0; r < rows; r++)
      for (let c = 0; c < cols; c++) {
        if (emptyCenter && r === Math.floor(rows / 2) && c === Math.floor(cols / 2)) continue;
        const i = r * cols + c;
        const w = 3 + Math.floor(hash(i, seed) * 2.5);
        const d = 3 + Math.floor(hash(i, seed + 1) * 2.5);
        // taller towards the centre -> nicer skyline
        const centre = 1 - Math.hypot(r - (rows - 1) / 2, c - (cols - 1) / 2) / Math.hypot(rows / 2, cols / 2);
        const floors = Math.round(minFloors + (maxFloors - minFloors) * (0.35 * hash(i, seed + 2) + 0.65 * centre * hash(i, seed + 6)));
        out.push({
          p: [(c - (cols - 1) / 2) * spacing, 0, (r - (rows - 1) / 2) * spacing],
          w, d, floors: Math.max(2, floors), color: pick(P.building, hash(i, seed + 3)), seed: seed * 1000 + i,
        });
      }
    return out;
  }, [rows, cols, spacing, seed, minFloors, maxFloors, emptyCenter]);

  const windows = useMemo(() => buildings.flatMap((b) => windowVoxels(b, litFraction, 1.4)), [buildings, litFraction]);
  const W = cols * spacing, D = rows * spacing;

  return (
    <group position={position}>
      {ground && (
        <>
          <Voxel position={[0, -0.25, 0]} size={[W + 6, 0.5, D + 6]} color={P.road} castShadow={false} />
          {buildings.map((b, i) => (
            <Voxel key={`s${i}`} position={[b.p[0], 0.08, b.p[2]]} size={[spacing - 2.2, 0.16, spacing - 2.2]} color="#b9bec7" castShadow={false} />
          ))}
        </>
      )}
      {collapse <= 0 ? (
        <>
          {buildings.map((b, i) => {
            const h = b.floors * 1.4 + 0.3;
            return (
              <group key={i} position={b.p}>
                <Voxel position={[0, h / 2, 0]} size={[b.w, h, b.d]} color={b.color} />
                <Voxel position={[0, h + 0.15, 0]} size={[b.w + 0.3, 0.3, b.d + 0.3]} color={shade(b.color, -0.25)} />
              </group>
            );
          })}
          <VoxelGroup voxels={windows} castShadow={false} emissive={litFraction > 0 ? P.windowLit : undefined} emissiveIntensity={0.25} />
        </>
      ) : (
        buildings.map((b, i) => {
          const delay = hash(i, seed + 9) * 0.5;
          const k = Math.min(1, Math.max(0, (collapse - delay) / 0.5));
          const h = b.floors * 1.4 + 0.3;
          const tilt = (hash(i, seed + 10) - 0.5) * 0.9 * k;
          return (
            <group key={i} position={[b.p[0], -h * 0.75 * k * k, b.p[2]]} rotation={[tilt, 0, tilt * 0.6]}>
              <Voxel position={[0, h / 2, 0]} size={[b.w, h, b.d]} color={shade(b.color, -0.2 * k)} />
            </group>
          );
        })
      )}
    </group>
  );
};

/** A simple blocky car. Drives along +z at `speed` units/s when `drive` is true. */
export const Car: React.FC<{ position?: V3; rotationY?: number; color?: string; seed?: number; drive?: boolean; speed?: number }> = ({
  position = [0, 0, 0], rotationY = 0, color, seed = 2, drive = false, speed = 6,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const col = color ?? pick(P.car, hash(seed, 1));
  const dz = drive ? (frame / fps) * speed : 0;
  return (
    <group position={position} rotation={[0, rotationY, 0]}>
      <group position={[0, 0, dz]}>
        <Voxel position={[0, 0.55, 0]} size={[1.6, 0.6, 3.2]} color={col} />
        <Voxel position={[0, 1.05, -0.2]} size={[1.4, 0.5, 1.7]} color={shade(col, 0.15)} />
        <Voxel position={[0, 1.05, 0.66]} size={[1.3, 0.42, 0.04]} color="#9fd3ff" castShadow={false} />
        {[[-0.8, 1.0], [0.8, 1.0], [-0.8, -1.0], [0.8, -1.0]].map(([x, z], i) => (
          <Voxel key={i} position={[x, 0.3, z]} size={[0.3, 0.6, 0.6]} color="#1d1d22" />
        ))}
        <Voxel position={[-0.5, 0.6, 1.61]} size={[0.3, 0.18, 0.04]} color="#fff6c8" emissive="#fff2a0" emissiveIntensity={0.6} castShadow={false} />
        <Voxel position={[0.5, 0.6, 1.61]} size={[0.3, 0.18, 0.04]} color="#fff6c8" emissive="#fff2a0" emissiveIntensity={0.6} castShadow={false} />
      </group>
    </group>
  );
};
