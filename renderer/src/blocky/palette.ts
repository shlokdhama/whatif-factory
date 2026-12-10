/** The blocky-3D palette: bold, flat, readable. Original colours (no game-derived textures). */
export const P = {
  grass: "#7bc950",
  grassDark: "#5aa63b",
  grassLight: "#9ad96a",
  dirt: "#9a6a3f",
  dirtDark: "#7a5030",
  stone: "#a3a9b3",
  stoneDark: "#7d8590",
  sand: "#f0d79a",
  sandDark: "#d9bb72",
  snow: "#f5f8fc",
  ice: "#bfe8ff",
  water: "#3aa0f0",
  waterDeep: "#1f66c4",
  waterFoam: "#e6f6ff",
  wood: "#8a5a34",
  woodDark: "#6b4426",
  leaf: "#3fae55",
  leafDark: "#2c8a43",
  leafLight: "#6fcf6a",
  lava: "#ff6a2b",
  rock: "#5c5f6b",

  skin: ["#f6cfa8", "#e3a877", "#b97a4b", "#7b4b2c"],
  hair: ["#3a2618", "#1d1a1a", "#c98b3c", "#8a3b22", "#e8d6a0"],
  shirt: ["#ff5d5d", "#4d8dff", "#ffc93c", "#38c172", "#a66cff", "#ff8a3d", "#2ec4c4"],
  pants: ["#2f3a56", "#3f3f46", "#5b4636", "#24506e"],

  building: ["#f1ebe0", "#e2d3b8", "#c3d0d9", "#f4bf8a", "#a9c3d6", "#eeb0b0", "#cfe3c3"],
  buildingDark: ["#c9bfae", "#b8a88c", "#9aa8b2", "#d39a64", "#86a1b5", "#c98d8d", "#a9c19c"],
  windowLit: "#ffd76e",
  windowDark: "#2b3646",
  roof: "#59606e",
  road: "#3b3f48",
  roadLine: "#f3f3f3",
  car: ["#ff4f4f", "#3b82f6", "#facc15", "#22c55e", "#f5f5f5"],

  earthOcean: "#2a7fe0",
  earthOceanDeep: "#1b5bb8",
  earthLand: "#5fbf4a",
  earthLandDry: "#c9b465",
  earthMountain: "#8c8f7a",
  earthIce: "#f2f7ff",
  moon: "#c9c9cf",
  moonDark: "#8f9099",
  sun: "#ffd65a",
  sunCore: "#fff3c4",

  fire: ["#fff5c2", "#ffd23f", "#ff9f1c", "#ff5a1f", "#d62828"],
  smoke: ["#5d5d66", "#7a7a85", "#9a9aa5"],
  sparkle: ["#ffffff", "#fff3a8", "#bde7ff"],

  accent: "#ffd400",
  accent2: "#ff3d6e",
  textWhite: "#ffffff",
  textStroke: "#101018",
};

export type Rgb = [number, number, number];

export const hexToRgb = (hex: string): Rgb => {
  const h = hex.replace("#", "");
  return [parseInt(h.slice(0, 2), 16) / 255, parseInt(h.slice(2, 4), 16) / 255, parseInt(h.slice(4, 6), 16) / 255];
};

export const mixHex = (a: string, b: string, k: number): string => {
  const A = hexToRgb(a), B = hexToRgb(b);
  const c = A.map((v, i) => Math.round((v + (B[i] - v) * k) * 255));
  return "#" + c.map((v) => v.toString(16).padStart(2, "0")).join("");
};

/** Shade a hex colour: k<0 darker, k>0 lighter. */
export const shade = (hex: string, k: number) => (k < 0 ? mixHex(hex, "#000000", -k) : mixHex(hex, "#ffffff", k));

export const pick = <T,>(arr: T[], r: number): T => arr[Math.floor(r * arr.length) % arr.length];
