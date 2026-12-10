import React, { useMemo } from "react";
import * as THREE from "three";
import type { V3 } from "./Voxel";

export type PresetName = "day" | "sunset" | "night" | "space" | "overcast" | "dawn";

export type LightPreset = {
  sky: [string, string, string]; // top, horizon, bottom
  fog: string;
  ambient: number;
  hemi: [string, string, number];
  key: { color: string; intensity: number; position: V3 };
  rim: { color: string; intensity: number; position: V3 };
  exposure: number;
};

export const PRESETS: Record<PresetName, LightPreset> = {
  day: {
    sky: ["#3d8fe6", "#a9d8ff", "#e9f6ff"], fog: "#bfe2ff", ambient: 0.35,
    hemi: ["#cfe9ff", "#7a9a5a", 0.8],
    key: { color: "#fff4e0", intensity: 2.4, position: [30, 50, 25] },
    rim: { color: "#ffc38a", intensity: 1.1, position: [-30, 18, -35] },
    exposure: 1.0,
  },
  sunset: {
    sky: ["#3b2a6b", "#ff8a5c", "#ffd29a"], fog: "#f2a07a", ambient: 0.3,
    hemi: ["#ffb38a", "#4a3a5a", 0.7],
    key: { color: "#ffb070", intensity: 2.6, position: [-40, 14, 20] },
    rim: { color: "#ff6a8a", intensity: 1.4, position: [35, 12, -30] },
    exposure: 1.0,
  },
  dawn: {
    sky: ["#4a6fb5", "#f7b7a3", "#fde2c8"], fog: "#e9c3b8", ambient: 0.32,
    hemi: ["#ffd9c7", "#5a6a7a", 0.7],
    key: { color: "#ffd2b0", intensity: 2.2, position: [40, 16, 20] },
    rim: { color: "#a8c8ff", intensity: 0.9, position: [-30, 20, -30] },
    exposure: 1.0,
  },
  night: {
    sky: ["#05081c", "#1a2550", "#2a3570"], fog: "#141c3d", ambient: 0.25,
    hemi: ["#6070c0", "#101020", 0.55],
    key: { color: "#b8c8ff", intensity: 1.2, position: [-25, 40, 20] },
    rim: { color: "#ffb36b", intensity: 0.9, position: [30, 10, -30] },
    exposure: 1.05,
  },
  space: {
    sky: ["#000005", "#03061a", "#000005"], fog: "#000000", ambient: 0.12,
    hemi: ["#5a6a9a", "#000000", 0.25],
    key: { color: "#fff6e6", intensity: 3.0, position: [60, 20, 40] },
    rim: { color: "#7ab8ff", intensity: 1.2, position: [-40, 10, -50] },
    exposure: 1.0,
  },
  overcast: {
    sky: ["#8a96a6", "#c4ccd6", "#dfe4ea"], fog: "#c9d0d9", ambient: 0.55,
    hemi: ["#dfe6ee", "#6a6f66", 0.9],
    key: { color: "#eef2f7", intensity: 1.2, position: [10, 50, 10] },
    rim: { color: "#d0d8e8", intensity: 0.4, position: [-20, 20, -30] },
    exposure: 1.0,
  },
};

/** Key (shadow-casting) + warm rim + hemisphere + ambient. `target` aims the key light's shadow frustum. */
export const Lights: React.FC<{ preset?: PresetName; intensity?: number; shadowSize?: number; target?: V3; keyPosition?: V3 }> = ({
  preset = "day", intensity = 1, shadowSize = 40, target = [0, 0, 0], keyPosition,
}) => {
  const p = PRESETS[preset];
  const targetObj = useMemo(() => {
    const o = new THREE.Object3D();
    o.position.set(...target);
    return o;
  }, [target[0], target[1], target[2]]); // eslint-disable-line
  const kp = keyPosition ?? p.key.position;
  return (
    <>
      <ambientLight intensity={p.ambient * intensity} />
      <hemisphereLight args={[p.hemi[0], p.hemi[1], p.hemi[2] * intensity]} />
      <primitive object={targetObj} />
      <directionalLight
        position={[kp[0] + target[0], kp[1] + target[1], kp[2] + target[2]]}
        color={p.key.color}
        intensity={p.key.intensity * intensity}
        target={targetObj}
        castShadow
        shadow-mapSize-width={2048}
        shadow-mapSize-height={2048}
        shadow-bias={-0.0004}
        shadow-normalBias={0.04}
        shadow-camera-left={-shadowSize}
        shadow-camera-right={shadowSize}
        shadow-camera-top={shadowSize}
        shadow-camera-bottom={-shadowSize}
        shadow-camera-near={1}
        shadow-camera-far={300}
      />
      <directionalLight position={p.rim.position} color={p.rim.color} intensity={p.rim.intensity * intensity} />
    </>
  );
};
