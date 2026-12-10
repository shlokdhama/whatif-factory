import React, { useMemo } from "react";
import { useCurrentFrame, useVideoConfig } from "remotion";
import { hash } from "./noise";
import { P, pick, shade } from "./palette";
import { Voxel, type V3 } from "./Voxel";

export type Pose = "idle" | "walk" | "run" | "wave" | "panic" | "fall" | "float" | "sit" | "point" | "lookUp" | "cheer";

export type HumanoidColors = { skin: string; shirt: string; pants: string; hair: string; shoes?: string };

export const humanColors = (seed: number): HumanoidColors => ({
  skin: pick(P.skin, hash(seed, 1)),
  shirt: pick(P.shirt, hash(seed, 2)),
  pants: pick(P.pants, hash(seed, 3)),
  hair: pick(P.hair, hash(seed, 4)),
  shoes: "#2a2a2e",
});

/**
 * A chunky box-built person (~2.1 units tall, feet at y=0, facing +z).
 * Animation is a pure function of time; pass `t` (seconds) to override, or `phase` to desync crowds.
 */
export const Humanoid: React.FC<{
  position?: V3;
  rotationY?: number;
  scale?: number;
  pose?: Pose;
  /** 0..1, used by pose="fall" (0 standing, 1 lying flat) */
  fall?: number;
  speed?: number;
  phase?: number;
  t?: number;
  seed?: number;
  colors?: Partial<HumanoidColors>;
  /** lift off the ground (e.g. floating away) */
  lift?: number;
  /** extra whole-body tumble (radians) for floating/thrown figures */
  tumble?: V3;
}> = ({ position = [0, 0, 0], rotationY = 0, scale = 1, pose = "idle", fall = 0, speed = 1, phase = 0, t, seed = 0, colors, lift = 0, tumble }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const time = (t ?? frame / fps) * speed + phase + hash(seed, 9) * 3;
  const col = useMemo(() => ({ ...humanColors(seed), ...colors }), [seed, colors]);

  const s = Math.sin, TAU = Math.PI * 2;
  let legL = 0, legR = 0, armLx = 0, armRx = 0, armLz = 0.08, armRz = -0.08, bob = 0, lean = 0, headX = 0, headY = 0, bodyRoll = 0;
  let mouth = false;

  switch (pose) {
    case "idle":
      bob = 0.015 * s(time * TAU * 0.4);
      armLz = 0.08 + 0.03 * s(time * TAU * 0.4);
      armRz = -armLz;
      headY = 0.15 * s(time * 0.7);
      break;
    case "walk": {
      const w = s(time * TAU * 1.0);
      legL = 0.55 * w; legR = -0.55 * w; armLx = -0.5 * w; armRx = 0.5 * w;
      bob = 0.05 * Math.abs(Math.cos(time * TAU * 1.0));
      break;
    }
    case "run": {
      const w = s(time * TAU * 1.7);
      legL = 0.95 * w; legR = -0.95 * w; armLx = -0.9 * w; armRx = 0.9 * w;
      bob = 0.12 * Math.abs(Math.cos(time * TAU * 1.7));
      lean = 0.22;
      armLz = 0.15; armRz = -0.15;
      break;
    }
    case "wave":
      armRx = Math.PI; armRz = -0.35 - 0.35 * s(time * TAU * 2);
      bob = 0.01 * s(time * TAU);
      mouth = true;
      break;
    case "cheer":
      armLx = Math.PI; armRx = Math.PI; armLz = 0.4 + 0.15 * s(time * TAU * 2); armRz = -armLz;
      bob = 0.12 * Math.abs(s(time * TAU * 1.5));
      mouth = true;
      break;
    case "panic":
      armLx = Math.PI * 0.9 + 0.4 * s(time * TAU * 4); armRx = Math.PI * 0.9 + 0.4 * s(time * TAU * 4 + 1.6);
      armLz = 0.5; armRz = -0.5;
      legL = 0.25 * s(time * TAU * 3); legR = -legL;
      headY = 0.4 * s(time * TAU * 1.5);
      bob = 0.04 * Math.abs(s(time * TAU * 3));
      mouth = true;
      break;
    case "fall": {
      const k = Math.min(1, Math.max(0, fall));
      lean = (Math.PI / 2) * k * k;
      armLx = -1.8 * k; armRx = -1.8 * k; armLz = 0.5 * k; armRz = -0.5 * k;
      legL = 0.15 * k; legR = -0.1 * k;
      mouth = k > 0.05 && k < 0.95;
      break;
    }
    case "float":
      armLz = 1.1 + 0.2 * s(time * 1.3); armRz = -1.1 - 0.2 * s(time * 1.1);
      legL = 0.3 * s(time * 1.2); legR = -0.25 * s(time * 1.4 + 1);
      bodyRoll = 0.15 * s(time * 0.8);
      mouth = true;
      break;
    case "sit":
      legL = -Math.PI / 2; legR = -Math.PI / 2; bob = -0.75;
      armLx = -0.5; armRx = -0.5;
      break;
    case "point":
      armRx = -Math.PI / 2; armRz = 0;
      headX = -0.1;
      break;
    case "lookUp":
      headX = -0.6;
      armLz = 0.12; armRz = -0.12;
      bob = 0.01 * s(time * TAU * 0.4);
      break;
  }

  // leaning forward rotates around the feet (fall) or the hips (run)
  const pivotY = pose === "fall" ? 0 : 0.8;
  return (
    <group position={[position[0], position[1] + lift, position[2]]} rotation={[0, rotationY, 0]} scale={scale}>
      <group rotation={tumble ?? [0, 0, 0]} position={tumble ? [0, 1.05, 0] : [0, 0, 0]}>
        <group position={tumble ? [0, -1.05, 0] : [0, 0, 0]}>
          <group position={[0, pivotY + bob, 0]} rotation={[lean, 0, bodyRoll]}>
            <group position={[0, -pivotY, 0]}>
              {/* legs (pivot at hip) */}
              <group position={[-0.16, 0.8, 0]} rotation={[legL, 0, 0]}>
                <Voxel position={[0, -0.36, 0]} size={[0.28, 0.72, 0.3]} color={col.pants} />
                <Voxel position={[0, -0.76, 0.04]} size={[0.3, 0.1, 0.36]} color={col.shoes ?? "#2a2a2e"} />
              </group>
              <group position={[0.16, 0.8, 0]} rotation={[legR, 0, 0]}>
                <Voxel position={[0, -0.36, 0]} size={[0.28, 0.72, 0.3]} color={col.pants} />
                <Voxel position={[0, -0.76, 0.04]} size={[0.3, 0.1, 0.36]} color={col.shoes ?? "#2a2a2e"} />
              </group>
              {/* torso */}
              <Voxel position={[0, 1.16, 0]} size={[0.64, 0.74, 0.36]} color={col.shirt} />
              <Voxel position={[0, 0.84, 0]} size={[0.62, 0.1, 0.34]} color={shade(col.pants, -0.15)} />
              {/* arms (pivot at shoulder) */}
              <group position={[-0.44, 1.47, 0]} rotation={[armLx, 0, armLz]}>
                <Voxel position={[0, -0.27, 0]} size={[0.24, 0.5, 0.26]} color={col.shirt} />
                <Voxel position={[0, -0.6, 0]} size={[0.22, 0.2, 0.24]} color={col.skin} />
              </group>
              <group position={[0.44, 1.47, 0]} rotation={[armRx, 0, armRz]}>
                <Voxel position={[0, -0.27, 0]} size={[0.24, 0.5, 0.26]} color={col.shirt} />
                <Voxel position={[0, -0.6, 0]} size={[0.22, 0.2, 0.24]} color={col.skin} />
              </group>
              {/* head (pivot at neck) */}
              <group position={[0, 1.55, 0]} rotation={[headX, headY, 0]}>
                <Voxel position={[0, 0.29, 0]} size={0.58} color={col.skin} />
                <Voxel position={[0, 0.6, -0.03]} size={[0.62, 0.13, 0.64]} color={col.hair} />
                <Voxel position={[0, 0.38, -0.27]} size={[0.62, 0.36, 0.1]} color={col.hair} />
                {/* eyes */}
                <Voxel position={[-0.13, 0.33, 0.295]} size={[0.1, 0.12, 0.02]} color="#15151c" castShadow={false} />
                <Voxel position={[0.13, 0.33, 0.295]} size={[0.1, 0.12, 0.02]} color="#15151c" castShadow={false} />
                <Voxel position={[-0.11, 0.36, 0.302]} size={[0.035, 0.035, 0.01]} color="#ffffff" castShadow={false} />
                <Voxel position={[0.15, 0.36, 0.302]} size={[0.035, 0.035, 0.01]} color="#ffffff" castShadow={false} />
                {mouth ? (
                  <Voxel position={[0, 0.15, 0.295]} size={[0.14, 0.1, 0.02]} color="#5a1f1f" castShadow={false} />
                ) : (
                  <Voxel position={[0, 0.16, 0.295]} size={[0.16, 0.035, 0.02]} color={shade(col.skin, -0.35)} castShadow={false} />
                )}
              </group>
            </group>
          </group>
        </group>
      </group>
    </group>
  );
};

/** A group of people with varied colours/phases. Positions are deterministic from seed. */
export const Crowd: React.FC<{
  count: number;
  area: [number, number];
  center?: V3;
  seed?: number;
  pose?: Pose;
  poses?: Pose[];
  facing?: number;
  fall?: number;
  speed?: number;
  scale?: number;
  /** stagger the `fall` per person: each starts falling at a random delay within this fraction */
  fallStagger?: number;
}> = ({ count, area, center = [0, 0, 0], seed = 3, pose = "idle", poses, facing, fall = 0, speed = 1, scale = 1, fallStagger = 0.4 }) => {
  const people = useMemo(() => {
    const out: { p: V3; ry: number; seed: number; pose: Pose; delay: number }[] = [];
    for (let i = 0; i < count; i++) {
      const x = center[0] + (hash(i, seed) - 0.5) * area[0];
      const z = center[2] + (hash(i, seed + 1) - 0.5) * area[1];
      out.push({
        p: [x, center[1], z],
        ry: facing ?? (hash(i, seed + 2) - 0.5) * Math.PI * 2,
        seed: seed * 100 + i,
        pose: poses ? poses[Math.floor(hash(i, seed + 3) * poses.length)] : pose,
        delay: hash(i, seed + 4) * fallStagger,
      });
    }
    return out;
  }, [count, area[0], area[1], center[0], center[1], center[2], seed, pose, poses, facing, fallStagger]);
  return (
    <group>
      {people.map((h, i) => (
        <Humanoid
          key={i}
          position={h.p}
          rotationY={h.ry}
          seed={h.seed}
          pose={h.pose}
          speed={speed}
          scale={scale}
          fall={Math.min(1, Math.max(0, (fall - h.delay) / Math.max(0.0001, 1 - fallStagger)))}
        />
      ))}
    </group>
  );
};
