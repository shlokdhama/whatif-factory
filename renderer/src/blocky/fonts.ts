import { continueRender, delayRender, staticFile } from "remotion";

/** Bundled OFL fonts (renderer/public/fonts). Loaded once, blocking the first frame until ready. */
export const FONT_DISPLAY = "LilitaOne, 'Arial Black', Impact, sans-serif";
export const FONT_BODY = "Rubik, 'Segoe UI', Arial, sans-serif";

let started = false;
export const loadFonts = () => {
  if (started || typeof document === "undefined") return;
  started = true;
  const handle = delayRender("fonts");
  const faces = [
    new FontFace("LilitaOne", `url(${staticFile("fonts/LilitaOne-Regular.ttf")})`),
    new FontFace("Rubik", `url(${staticFile("fonts/Rubik.ttf")})`, { weight: "300 900" }),
  ];
  Promise.all(faces.map((f) => f.load().then((l) => (document.fonts as unknown as { add: (f: FontFace) => void }).add(l))))
    .catch((e) => console.warn("font load failed", e))
    .finally(() => continueRender(handle));
};
