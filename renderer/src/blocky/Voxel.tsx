import React, { useLayoutEffect, useMemo, useRef } from "react";
import * as THREE from "three";
import { fbm2 } from "./noise";
import { P, mixHex } from "./palette";

export type V3 = [number, number, number];
export type VoxelSpec = { p: V3; c: string; s?: number | V3; r?: V3; e?: number };

type MatProps = { roughness?: number; metalness?: number; emissive?: string; emissiveIntensity?: number; opacity?: number; transparent?: boolean };

const BOX = new THREE.BoxGeometry(1, 1, 1);

/** One flat-coloured cube. Use for a handful of objects; use VoxelGroup for many. */
export const Voxel: React.FC<{
  position?: V3;
  size?: number | V3;
  color: string;
  rotation?: V3;
  castShadow?: boolean;
  receiveShadow?: boolean;
} & MatProps> = ({ position = [0, 0, 0], size = 1, color, rotation, castShadow = true, receiveShadow = true, roughness = 0.85, metalness = 0, emissive, emissiveIntensity = 1, opacity = 1, transparent }) => {
  const s: V3 = typeof size === "number" ? [size, size, size] : size;
  return (
    <mesh position={position} rotation={rotation} scale={s} geometry={BOX} castShadow={castShadow} receiveShadow={receiveShadow}>
      <meshStandardMaterial
        color={color}
        roughness={roughness}
        metalness={metalness}
        emissive={emissive ?? "#000000"}
        emissiveIntensity={emissive ? emissiveIntensity : 0}
        transparent={transparent ?? opacity < 1}
        opacity={opacity}
        flatShading
      />
    </mesh>
  );
};

/** Many static cubes in ONE draw call (InstancedMesh). `voxels` must be memoised by the caller. */
export const VoxelGroup: React.FC<{
  voxels: VoxelSpec[];
  size?: number;
  position?: V3;
  rotation?: V3;
  scale?: number | V3;
  castShadow?: boolean;
  receiveShadow?: boolean;
} & MatProps> = ({ voxels, size = 1, position, rotation, scale, castShadow = true, receiveShadow = true, roughness = 0.85, metalness = 0, emissive, emissiveIntensity = 1, opacity = 1, transparent }) => {
  const ref = useRef<THREE.InstancedMesh>(null);
  useLayoutEffect(() => {
    const m = ref.current;
    if (!m) return;
    const o = new THREE.Object3D();
    const c = new THREE.Color();
    voxels.forEach((v, i) => {
      o.position.set(v.p[0] * size, v.p[1] * size, v.p[2] * size);
      const s = v.s ?? 1;
      if (typeof s === "number") o.scale.setScalar(s * size);
      else o.scale.set(s[0] * size, s[1] * size, s[2] * size);
      if (v.r) o.rotation.set(v.r[0], v.r[1], v.r[2]);
      else o.rotation.set(0, 0, 0);
      o.updateMatrix();
      m.setMatrixAt(i, o.matrix);
      m.setColorAt(i, c.set(v.c));
    });
    m.count = voxels.length;
    m.instanceMatrix.needsUpdate = true;
    if (m.instanceColor) m.instanceColor.needsUpdate = true;
    m.computeBoundingSphere();
  }, [voxels, size]);
  const sc: V3 | undefined = scale === undefined ? undefined : typeof scale === "number" ? [scale, scale, scale] : scale;
  return (
    <group position={position} rotation={rotation} scale={sc}>
      <instancedMesh key={voxels.length} ref={ref} args={[BOX, undefined, Math.max(1, voxels.length)]} castShadow={castShadow} receiveShadow={receiveShadow} frustumCulled={false}>
        <meshStandardMaterial
          roughness={roughness}
          metalness={metalness}
          emissive={emissive ?? "#000000"}
          emissiveIntensity={emissive ? emissiveIntensity : 0}
          transparent={transparent ?? opacity < 1}
          opacity={opacity}
          flatShading
        />
      </instancedMesh>
    </group>
  );
};

/**
 * Many cubes whose transforms change every frame (ocean, particles, debris).
 * `update(i, obj, color)` sets obj.position/scale/rotation and color; return false to hide instance i.
 * It is called on every render, so keep it cheap (a few thousand instances is fine).
 */
export const AnimatedVoxels: React.FC<{
  count: number;
  update: (i: number, o: THREE.Object3D, c: THREE.Color) => boolean | void;
  castShadow?: boolean;
  receiveShadow?: boolean;
  position?: V3;
} & MatProps> = ({ count, update, castShadow = false, receiveShadow = false, position, roughness = 0.8, metalness = 0, emissive, emissiveIntensity = 1, opacity = 1, transparent }) => {
  const ref = useRef<THREE.InstancedMesh>(null);
  const o = useMemo(() => new THREE.Object3D(), []);
  const c = useMemo(() => new THREE.Color(), []);
  const apply = () => {
    const m = ref.current;
    if (!m) return;
    for (let i = 0; i < count; i++) {
      o.position.set(0, 0, 0);
      o.rotation.set(0, 0, 0);
      o.scale.setScalar(1);
      c.set("#ffffff");
      const vis = update(i, o, c);
      if (vis === false) o.scale.setScalar(0);
      o.updateMatrix();
      m.setMatrixAt(i, o.matrix);
      m.setColorAt(i, c);
    }
    m.instanceMatrix.needsUpdate = true;
    if (m.instanceColor) m.instanceColor.needsUpdate = true;
  };
  // run during render (so the very first frame is correct) and after commit
  apply();
  useLayoutEffect(apply);
  return (
    <instancedMesh key={count} ref={ref} position={position} args={[BOX, undefined, Math.max(1, count)]} castShadow={castShadow} receiveShadow={receiveShadow} frustumCulled={false}>
      <meshStandardMaterial
        roughness={roughness}
        metalness={metalness}
        emissive={emissive ?? "#000000"}
        emissiveIntensity={emissive ? emissiveIntensity : 0}
        transparent={transparent ?? opacity < 1}
        opacity={opacity}
        toneMapped={!emissive}
        flatShading
      />
    </instancedMesh>
  );
};

/** Voxelised sphere shell. `color(nx, ny, nz)` gets the unit normal; return null to leave a hole. */
export const voxelSphere = (radius: number, color: (nx: number, ny: number, nz: number) => string | null, shell = 1.6): VoxelSpec[] => {
  const out: VoxelSpec[] = [];
  const R = Math.ceil(radius);
  for (let x = -R; x <= R; x++)
    for (let y = -R; y <= R; y++)
      for (let z = -R; z <= R; z++) {
        const d = Math.sqrt(x * x + y * y + z * z);
        if (d > radius || d < radius - shell) continue;
        const col = color(x / d, y / d, z / d);
        if (col) out.push({ p: [x, y, z], c: col });
      }
  return out;
};

export const VoxelSphere: React.FC<{
  radius: number;
  color: (nx: number, ny: number, nz: number) => string | null;
  /** change this to rebuild (the colour function itself is not watched) */
  cacheKey?: string;
  voxelSize?: number;
  position?: V3;
  rotation?: V3;
} & MatProps & { castShadow?: boolean; receiveShadow?: boolean }> = ({ radius, color, cacheKey = "", voxelSize = 1, position, rotation, ...rest }) => {
  // eslint-disable-next-line react-hooks/exhaustive-deps
  const voxels = useMemo(() => voxelSphere(radius, color), [radius, cacheKey]);
  return <VoxelGroup voxels={voxels} size={voxelSize} position={position} rotation={rotation} {...rest} />;
};

export type TerrainOptions = {
  width: number;
  depth: number;
  seed?: number;
  /** world units per noise unit (bigger = smoother) */
  scale?: number;
  amplitude?: number;
  base?: number;
  waterLevel?: number | null;
  /** optional custom height (column x,z -> integer height) */
  height?: (x: number, z: number) => number;
  snowLine?: number;
};

export const buildTerrain = ({ width, depth, seed = 1, scale = 14, amplitude = 6, base = 0, waterLevel = null, height, snowLine = 99 }: TerrainOptions) => {
  const H = (x: number, z: number) =>
    height ? height(x, z) : Math.round(base + amplitude * (fbm2((x + 1000) / scale, (z + 1000) / scale, seed) - 0.35) * 2);
  const land: VoxelSpec[] = [];
  const water: VoxelSpec[] = [];
  const x0 = -Math.floor(width / 2), z0 = -Math.floor(depth / 2);
  for (let i = 0; i < width; i++)
    for (let j = 0; j < depth; j++) {
      const x = x0 + i, z = z0 + j;
      const h = H(x, z);
      const nmin = Math.min(H(x + 1, z), H(x - 1, z), H(x, z + 1), H(x, z - 1), h);
      const bottom = Math.min(nmin, h) - (i === 0 || j === 0 || i === width - 1 || j === depth - 1 ? 3 : 0);
      for (let y = bottom; y <= h; y++) {
        let c: string;
        const depthFromTop = h - y;
        if (waterLevel !== null && h <= waterLevel + 0) c = depthFromTop === 0 ? P.sand : P.sandDark;
        else if (h >= snowLine) c = depthFromTop === 0 ? P.snow : P.stone;
        else if (depthFromTop === 0) c = mixHex(P.grass, P.grassLight, fbm2(x * 0.3, z * 0.3, seed + 9));
        else if (depthFromTop < 3) c = P.dirt;
        else c = P.stone;
        land.push({ p: [x, y, z], c });
      }
      if (waterLevel !== null && h < waterLevel) {
        for (let y = h + 1; y <= waterLevel; y++) water.push({ p: [x, y, z], c: y === waterLevel ? P.water : P.waterDeep });
      }
    }
  return { land, water, heightAt: H };
};

/** Voxel landscape (grass/dirt/stone, sand at the shore, optional water). */
export const Terrain: React.FC<TerrainOptions & { voxelSize?: number; position?: V3 }> = ({ voxelSize = 1, position, ...opts }) => {
  // eslint-disable-next-line react-hooks/exhaustive-deps
  const t = useMemo(() => buildTerrain(opts), [opts.width, opts.depth, opts.seed, opts.scale, opts.amplitude, opts.base, opts.waterLevel, opts.snowLine]);
  return (
    <group position={position}>
      <VoxelGroup voxels={t.land} size={voxelSize} />
      {t.water.length > 0 && <VoxelGroup voxels={t.water} size={voxelSize} opacity={0.82} roughness={0.25} castShadow={false} />}
    </group>
  );
};
