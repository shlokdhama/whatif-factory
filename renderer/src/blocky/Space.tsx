import React, { useMemo } from "react";
import { useCurrentFrame, useVideoConfig } from "remotion";
import * as THREE from "three";
import { fbm3, hash } from "./noise";
import { P, mixHex } from "./palette";
import { AnimatedVoxels, VoxelGroup, voxelSphere, type V3 } from "./Voxel";

/** Soft additive glow shell (atmosphere, sun corona). */
export const Glow: React.FC<{ radius: number; color: string; intensity?: number; power?: number; position?: V3 }> = ({ radius, color, intensity = 1, power = 2.5, position }) => {
  const mat = useMemo(
    () =>
      new THREE.ShaderMaterial({
        uniforms: { c: { value: new THREE.Color(color) }, k: { value: intensity }, p: { value: power } },
        vertexShader: `varying vec3 vN; varying vec3 vV;
          void main(){ vec4 mv = modelViewMatrix*vec4(position,1.0); vN = normalize(normalMatrix*normal); vV = normalize(-mv.xyz); gl_Position = projectionMatrix*mv; }`,
        fragmentShader: `uniform vec3 c; uniform float k; uniform float p; varying vec3 vN; varying vec3 vV;
          void main(){ float f = pow(1.0 - abs(dot(vN, vV)), p); gl_FragColor = vec4(c, f*k); }`,
        transparent: true,
        blending: THREE.AdditiveBlending,
        depthWrite: false,
        side: THREE.FrontSide,
      }),
    [color, intensity, power],
  );
  return (
    <mesh position={position} material={mat}>
      <sphereGeometry args={[radius, 48, 32]} />
    </mesh>
  );
};

const earthColor = (seed: number) => (nx: number, ny: number, nz: number) => {
  const lat = Math.abs(ny);
  const n = fbm3(nx * 1.8 + 10, ny * 1.8, nz * 1.8, seed, 5);
  if (lat > 0.86 - n * 0.12) return P.earthIce;
  if (n > 0.52) {
    if (n > 0.66) return P.earthMountain;
    return lat < 0.35 && fbm3(nx * 4, ny * 4, nz * 4, seed + 3) > 0.55 ? P.earthLandDry : mixHex(P.earthLand, "#3f9a3a", hash(Math.round(nx * 40) + Math.round(nz * 40) * 99, seed) * 0.5);
  }
  return n > 0.47 ? "#3d96ea" : n > 0.38 ? P.earthOcean : P.earthOceanDeep;
};

/** Voxel Earth with continents, ice caps, clouds and atmosphere. `spin` in radians. */
export const Earth: React.FC<{ radius?: number; position?: V3; spin?: number; tilt?: number; clouds?: boolean; atmosphere?: boolean; seed?: number; voxelSize?: number }> = ({
  radius = 14, position = [0, 0, 0], spin = 0, tilt = 0.41, clouds = true, atmosphere = true, seed = 4, voxelSize = 1,
}) => {
  const body = useMemo(() => voxelSphere(radius, earthColor(seed)), [radius, seed]);
  const cloudV = useMemo(
    () => voxelSphere(radius + 1.4, (nx, ny, nz) => (fbm3(nx * 3.2 + 50, ny * 3.2, nz * 3.2, seed + 8) > 0.64 ? "#ffffff" : null), 0.9).map((v) => ({ ...v, s: 0.85 })),
    [radius, seed],
  );
  return (
    <group position={position} rotation={[0, 0, tilt]}>
      <group rotation={[0, spin, 0]} scale={voxelSize}>
        <VoxelGroup voxels={body} roughness={0.7} />
        {clouds && (
          <group rotation={[0, spin * 0.25, 0]}>
            <VoxelGroup voxels={cloudV} opacity={0.8} castShadow={false} />
          </group>
        )}
      </group>
      {atmosphere && <Glow radius={(radius + 2.4) * voxelSize} color="#6cc3ff" intensity={1.1} power={2.2} />}
    </group>
  );
};

/** Voxel Moon with craters. */
export const Moon: React.FC<{ radius?: number; position?: V3; spin?: number; seed?: number; voxelSize?: number; opacity?: number }> = ({
  radius = 5, position = [0, 0, 0], spin = 0, seed = 21, voxelSize = 1, opacity = 1,
}) => {
  const v = useMemo(
    () =>
      voxelSphere(radius, (nx, ny, nz) => {
        const n = fbm3(nx * 3 + 5, ny * 3, nz * 3, seed, 4);
        return n > 0.6 ? P.moonDark : n > 0.52 ? mixHex(P.moon, P.moonDark, 0.4) : mixHex(P.moon, "#e2e2e8", hash(Math.round(nx * 20) * 31 + Math.round(ny * 20), seed) * 0.6);
      }),
    [radius, seed],
  );
  return <VoxelGroup voxels={v} position={position} rotation={[0, spin, 0]} scale={voxelSize} opacity={opacity} roughness={0.95} />;
};

/** Glowing voxel Sun with corona. Pulses gently. */
export const Sun: React.FC<{ radius?: number; position?: V3; seed?: number; color?: string }> = ({ radius = 6, position = [0, 0, 0], seed = 3, color = P.sun }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const v = useMemo(
    () => voxelSphere(radius, (nx, ny, nz) => mixHex(color, P.sunCore, fbm3(nx * 3, ny * 3, nz * 3, seed) > 0.55 ? 0.7 : 0.1)),
    [radius, seed, color],
  );
  const pulse = 1 + 0.03 * Math.sin((frame / fps) * 3);
  return (
    <group position={position} scale={pulse}>
      <VoxelGroup voxels={v} emissive={color} emissiveIntensity={1.4} castShadow={false} receiveShadow={false} />
      <Glow radius={radius * 1.5} color="#ffb347" intensity={1.6} power={1.6} />
      <Glow radius={radius * 2.4} color="#ff8c2a" intensity={0.7} power={1.2} />
    </group>
  );
};

/** Generic planet: base colour + band/patch colours. */
export const Planet: React.FC<{ radius?: number; position?: V3; colors?: string[]; banded?: boolean; spin?: number; seed?: number; ring?: string }> = ({
  radius = 8, position = [0, 0, 0], colors = ["#e0a05a", "#c47a3d", "#f2d29b"], banded = true, spin = 0, seed = 7, ring,
}) => {
  const v = useMemo(
    () =>
      voxelSphere(radius, (nx, ny, nz) => {
        const n = banded ? fbm3(ny * 6, nx * 0.6, nz * 0.6, seed, 3) : fbm3(nx * 2.5, ny * 2.5, nz * 2.5, seed, 4);
        return colors[Math.min(colors.length - 1, Math.floor(n * colors.length))];
      }),
    [radius, banded, seed, colors.join()], // eslint-disable-line
  );
  const ringV = useMemo(() => {
    if (!ring) return [];
    const out = [];
    for (let a = 0; a < 360; a += 3)
      for (let r = radius * 1.4; r < radius * 2.1; r += 0.9) out.push({ p: [Math.cos((a * Math.PI) / 180) * r, 0, Math.sin((a * Math.PI) / 180) * r] as V3, c: ring, s: 0.8 });
    return out;
  }, [ring, radius]);
  return (
    <group position={position} rotation={[0.3, 0, 0.15]}>
      <VoxelGroup voxels={v} rotation={[0, spin, 0]} />
      {ring && <VoxelGroup voxels={ringV} castShadow={false} opacity={0.9} />}
    </group>
  );
};

/** Starfield on a big sphere, with twinkle. */
export const Stars: React.FC<{ count?: number; radius?: number; seed?: number; size?: number; opacity?: number }> = ({ count = 900, radius = 300, seed = 2, size = 1.2, opacity = 1 }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const t = frame / fps;
  return (
    <AnimatedVoxels
      count={count}
      emissive="#ffffff"
      emissiveIntensity={1}
      opacity={opacity}
      update={(i, o, c) => {
        const u = hash(i, seed) * 2 - 1;
        const th = hash(i, seed + 1) * Math.PI * 2;
        const r = Math.sqrt(1 - u * u);
        o.position.set(r * Math.cos(th) * radius, u * radius, r * Math.sin(th) * radius);
        const tw = 0.6 + 0.4 * Math.sin(t * (1 + hash(i, seed + 2) * 3) + i);
        o.scale.setScalar(size * (0.5 + hash(i, seed + 3)) * tw);
        o.lookAt(0, 0, 0);
        const k = hash(i, seed + 4);
        c.set(k > 0.9 ? "#ffd9a8" : k > 0.8 ? "#a8c8ff" : "#ffffff");
      }}
    />
  );
};

/** Lumpy voxel asteroid. */
export const Asteroid: React.FC<{ radius?: number; position?: V3; rotation?: V3; seed?: number }> = ({ radius = 3, position, rotation, seed = 13 }) => {
  const v = useMemo(
    () =>
      voxelSphere(radius, (nx, ny, nz) => {
        const n = fbm3(nx * 2 + 3, ny * 2, nz * 2, seed);
        if (n < 0.32) return null;
        return n > 0.6 ? P.rock : "#6f6a66";
      }, 2.2),
    [radius, seed],
  );
  return <VoxelGroup voxels={v} position={position} rotation={rotation} roughness={1} />;
};
