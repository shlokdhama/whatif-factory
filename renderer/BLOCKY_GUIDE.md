# BLOCKY_GUIDE — how to write an episode

Read this before writing `src/episodes/<id>/Episode.tsx`. The two demos (`demo-moon`, `demo-earth-stop`) are the reference: copy their structure.

## Hard rules

1. **Imports**: only `react`, `remotion`, `three` and `../../blocky`. No other packages, no network, no images from the web.
2. **Export** exactly `export const Episode: React.FC<{ timeline: Timeline }>`.
3. Wrap everything in `<EpisodeShell timeline={timeline}>`. The shell already draws captions (voiceover) or text cards (visual), music, voice, SFX, vignette and the end fade. **Don't render the script's text yourself.**
   - **Audio rule:** never add `<Audio>` elements, and never change music or SFX volume. In voiceover videos, music and SFX stay at one constant level for the whole video (they are never raised in gaps between spoken lines). Extra SFX via `extraSfx` are played at that same level.
4. One scene per beat or per group of beats: `<BeatScene id="b3">` or `<Span from="b3" to="b5">`. **Inside a scene, time is local** (0 = scene start). Read lengths with `useSpanLength("b3", "b5")` and offsets from the timeline (see `useRel` in demo-earth-stop). **Never hard-code absolute beat times**: they change with every voice take.
5. Every scene is a `<BlockyScene preset=...>` containing objects plus **exactly one** `<CameraRig keys={...} />`.
6. **Deterministic**: no `Math.random()`, `Date`, `useFrame`, `useEffect` timers or state. Everything is a pure function of `useLocalTime()` / `useCurrentFrame()`. Use `hash(i, seed)` and `noise2/3` for variety.
7. **Original look**: chunky flat-coloured cubes from the library. No logos, brand names, game textures or recognisable characters.
8. Overlays that span scenes (`Countdown`, `Flash`) go directly inside `EpisodeShell`, outside any Span, and use absolute seconds from `timeline.beats`.

## Frame and safe area (1080×1920 portrait)

- Instagram and Shorts UI covers the **top 10%** and **bottom 20%**. Text components clamp themselves to stay clear of those bands.
- Voiceover captions sit at about 66% of the height and text cards at about 28%. **Keep the main subject between 30% and 62% of the height**, or put it behind the text, never in the bottom 20%.
- Portrait is narrow: horizontal FOV ≈ 0.56 × vertical. At `fov: 40`, an object **D** units wide needs the camera about **1.9 × D** away to fit the width. Earth (radius 14 plus glow) needs about 95–120 units.

## Units and scale

- 1 unit ≈ 1 metre for human-scale scenes. A `Humanoid` is about 2.1 tall (feet at y = 0, faces +z). A car is 3.2 long. A building floor is 1.4.
- Ground is y = 0. `Ground` top surface is at its `position.y`.
- Space scenes have their own scale: Earth radius 14, Moon 4–11, the Sun drawn far away (≥ 200 units).

## Components (all from `../../blocky`)

| Need | Component | Key props |
|---|---|---|
| Stage | `BlockyScene` | `preset` day/sunset/dawn/night/space/overcast, `fog=[near,far]` or false, `stars`, `lightIntensity`, `keyLightPosition`, `skyColors`, `shadowSize`, `lightTarget` |
| Camera | `CameraRig` | `keys: CamKey[]` (`{t,pos,target,fov}`, seconds local), `shake=[{start,end,amount,freq}]` |
| Camera moves | `shots(...)`, `dolly`, `orbit(t0,t1,center,radius,height,a0,a1)`, `pushIn`, `hold` | compose key lists |
| Single cube | `Voxel` | `position,size,color,rotation,emissive,opacity` |
| Many static cubes | `VoxelGroup` | `voxels` (memoised `VoxelSpec[]`: `{p,c,s?,r?}`), `size` |
| Per-frame cubes | `AnimatedVoxels` | `count`, `update(i, obj, color)` |
| Sphere of cubes | `VoxelSphere`, `voxelSphere()` | `radius`, `color(nx,ny,nz)` |
| Landscape | `Terrain` | `width,depth,seed,amplitude,scale,waterLevel,snowLine` |
| Flat ground | `Ground` | `size,color,position` |
| Person | `Humanoid` | `pose` idle/walk/run/wave/cheer/panic/fall/float/sit/point/lookUp, `fall` 0..1, `lift`, `tumble`, `seed`, `rotationY`, `scale`, `t` (freeze time) |
| People | `Crowd` | `count, area, pose|poses, fall, fallStagger` (≤ 25 people) |
| City | `City` | `rows,cols,spacing,seed,litFraction,collapse 0..1,emptyCenter,ground` |
| One building | `Building` | `floors,width,depth,color,litFraction` |
| Car | `Car` | `drive, speed, rotationY` |
| Trees | `Tree`, `Forest` | `kind` round/pine, `count, area, avoid` |
| Water | `Ocean` | `size, waveHeight, surge 0..1, surgeHeight, tilt` |
| Clouds | `Cloud` | `drift, scale` |
| Earth | `Earth` | `radius, spin (rad), tilt, clouds, atmosphere` |
| Moon / Sun / planets | `Moon`, `Sun`, `Planet` (`colors, banded, ring`), `Asteroid`, `Stars`, `Glow` |
| Effects | `Fire`, `Smoke`, `Dust`, `Sparkles`, `Debris(startTime)`, `Precipitation(kind)`, `Particles` (generic) |
| Overlays | `Countdown` (`variant="pill"` for long ones, `duration` for slow-mo), `Flash(at)`, `Fade`, `Kicker`, `TextCard` (rarely needed) |
| Timing | `useLocalTime()`, `useSpanLength()`, `useTimeline()`, `progress(t,a,b,ease)`, `clamp01`, `lerp` |
| Colour | `P` palette, `mixHex`, `shade`, `pick` |

## Scene vocabulary (beat `visual` → what to build)

Use these as building blocks. A beat's `visual` should be one of these or a combination of them.

- **Town / street / people living normally** → `Ground` + road (`Voxel` slabs) + `Building`s or `City` behind + `Tree`s + walking `Humanoid`s + `Car drive`. Preset day.
- **City skyline / downtown** → `City rows={3..5} cols={5..7}`, camera high and far (≥ 40 units), `litFraction` 0.6 at night.
- **Destruction / collapse / earthquake** → `City collapse={progress}`, `Debris startTime`, `Smoke`, `CameraRig shake`, `Flash`, `Humanoid pose="fall"|"panic"`.
- **Wind / everything flung** → objects translate along one axis with `tumble`, `Particles` streaming fast along the same axis, trees bending (rotate z).
- **Ocean / beach / tides / tsunami** → `Ocean` (+ `surge`) with sand `Ground` or a custom `VoxelGroup` beach; camera on the shore looking out.
- **Nature / forest / mountains** → `Terrain` + `Forest` + `Cloud`s; preset day/dawn.
- **Fire / heat / lava** → `Fire`, `Smoke`, orange `P.lava` voxels, preset sunset.
- **Cold / ice age / freezing** → `P.ice`, `P.snow` voxels, `Precipitation kind="snow"`, preset overcast.
- **Night / darkness** → preset night, raise `lightIntensity` (≥ 1.0) so shapes still read, with lit windows.
- **Earth from space / rotation / tilt** → `Earth` + `Stars` + far `Sun`, preset space, camera 95–150 away, `orbit()`.
- **Moon / planets / asteroid impact** → `Moon`, `Planet`, `Asteroid` moving with `progress`, `Flash` + `Debris` on impact.
- **Something disappears** → scale it to 0 over ~0.35 s after a short swell and jitter, with `Sparkles` and `Flash`.
- **Gravity changes / floating** → `Humanoid pose="float"` with `lift` rising, objects drifting up with slow `tumble`.
- **Counting time ("for 5 seconds")** → `Countdown` (ring for short spans, `variant="pill"` with `duration` for slow-mo across beats).
- **Scale comparison** → place objects side by side and `pushIn` or pull out; a `Humanoid` makes a good size reference.

## Camera

- Start every beat with a clear establishing framing, then move: a slow push-in for tension, an orbit for reveals, a pull-out for endings, shake on impacts.
- `fov` 38–50. Ease is built in (in/out cubic). `orbit()` keys are linear so the speed stays constant.
- Look slightly down at people from 4–9 units up and 12–25 away. Look up at the sky with the camera low (y ≈ 1.5).
- Never put the camera inside geometry. Check that the target is between the subject and the camera's line of sight.

## Performance budget (CPU render, about 3 min per minute of video)

- Prefer `VoxelGroup` / `AnimatedVoxels` / `Forest` / `City` (instanced) over hundreds of separate `Voxel`s.
- Stay under about 25 `Humanoid`s per scene, about 6k static voxels per `VoxelGroup`, about 2k animated instances in total.
- `useMemo` every generated `VoxelSpec[]`, with the right dependencies.

## Template

```tsx
import React from "react";
import { BlockyScene, CameraRig, EpisodeShell, Span, shots, useLocalTime, useSpanLength, type Timeline } from "../../blocky";

const SceneA: React.FC = () => {
  const t = useLocalTime();
  const len = useSpanLength("b1", "b2");
  const cam = shots([{ t: 0, pos: [0, 6, 30], target: [0, 2, 0], fov: 42 }], [{ t: len, pos: [0, 4, 20], target: [0, 2, 0], fov: 42 }]);
  return (
    <BlockyScene preset="day">
      {/* objects, animated with t */}
      <CameraRig keys={cam} />
    </BlockyScene>
  );
};

export const Episode: React.FC<{ timeline: Timeline }> = ({ timeline }) => (
  <EpisodeShell timeline={timeline}>
    <Span from="b1" to="b2"><SceneA /></Span>
    {/* ...every beat id must be covered by exactly one Span/BeatScene... */}
  </EpisodeShell>
);
```
