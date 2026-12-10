import React from "react";
import { ThreeCanvas } from "@remotion/three";
import { AbsoluteFill, useVideoConfig } from "remotion";
import * as THREE from "three";
import { Lights, PRESETS, type PresetName } from "./Lighting";
import { Fog, SkyGradient } from "./Sky";
import { Stars } from "./Space";
import type { V3 } from "./Voxel";

/**
 * The standard 3D stage: full-frame canvas, soft shadows, sky gradient, fog, preset lighting.
 * Children: your objects + exactly one <CameraRig>.
 */
export const BlockyScene: React.FC<{
  preset?: PresetName;
  /** [near, far] fog distances, or false for no fog */
  fog?: [number, number] | false;
  sky?: boolean;
  stars?: boolean | number;
  lightTarget?: V3;
  shadowSize?: number;
  lightIntensity?: number;
  keyLightPosition?: V3;
  exposure?: number;
  skyColors?: [string, string, string];
  children: React.ReactNode;
}> = ({ preset = "day", fog = [60, 220], sky = true, stars, lightTarget, shadowSize = 40, lightIntensity = 1, keyLightPosition, exposure, skyColors, children }) => {
  const { width, height } = useVideoConfig();
  const p = PRESETS[preset];
  const showStars = stars ?? (preset === "night" || preset === "space");
  return (
    <AbsoluteFill style={{ backgroundColor: p.sky[1] }}>
      <ThreeCanvas
        width={width}
        height={height}
        shadows
        dpr={1}
        gl={{ antialias: true, powerPreference: "high-performance" }}
        camera={{ fov: 40, near: 0.1, far: 3000, position: [0, 10, 30] }}
        onCreated={({ gl }) => {
          gl.toneMapping = THREE.NeutralToneMapping;
          gl.toneMappingExposure = exposure ?? p.exposure;
          gl.outputColorSpace = THREE.SRGBColorSpace;
        }}
      >
        {sky && <SkyGradient preset={preset} top={skyColors?.[0]} horizon={skyColors?.[1]} bottom={skyColors?.[2]} />}
        {showStars && <Stars count={typeof stars === "number" ? stars : 900} />}
        {fog && <Fog preset={preset} near={fog[0]} far={fog[1]} />}
        <Lights preset={preset} target={lightTarget} shadowSize={shadowSize} intensity={lightIntensity} keyPosition={keyLightPosition} />
        {children}
      </ThreeCanvas>
    </AbsoluteFill>
  );
};
