import React, { useMemo } from "react";
import * as THREE from "three";
import { PRESETS, type PresetName } from "./Lighting";

/** Big inverted sphere with a vertical 3-stop gradient. Follows the camera implicitly (huge radius). */
export const SkyGradient: React.FC<{ top?: string; horizon?: string; bottom?: string; preset?: PresetName; radius?: number }> = ({ top, horizon, bottom, preset = "day", radius = 900 }) => {
  const p = PRESETS[preset].sky;
  const [t, h, b] = [top ?? p[0], horizon ?? p[1], bottom ?? p[2]];
  const mat = useMemo(
    () =>
      new THREE.ShaderMaterial({
        uniforms: { top: { value: new THREE.Color(t) }, hor: { value: new THREE.Color(h) }, bot: { value: new THREE.Color(b) } },
        vertexShader: `varying vec3 vP; void main(){ vP = normalize(position); gl_Position = projectionMatrix*modelViewMatrix*vec4(position,1.0); }`,
        fragmentShader: `uniform vec3 top; uniform vec3 hor; uniform vec3 bot; varying vec3 vP;
          void main(){ float y = vP.y; vec3 c = y > 0.0 ? mix(hor, top, pow(smoothstep(0.0, 0.85, y), 0.8)) : mix(hor, bot, smoothstep(0.0, -0.5, y)); gl_FragColor = vec4(c, 1.0); }`,
        side: THREE.BackSide,
        depthWrite: false,
        fog: false,
      }),
    [t, h, b],
  );
  return (
    <mesh material={mat} renderOrder={-1}>
      <sphereGeometry args={[radius, 32, 16]} />
    </mesh>
  );
};

/** Linear distance fog in the preset's colour. */
export const Fog: React.FC<{ preset?: PresetName; color?: string; near?: number; far?: number }> = ({ preset = "day", color, near = 40, far = 180 }) => (
  <fog attach="fog" args={[color ?? PRESETS[preset].fog, near, far]} />
);
