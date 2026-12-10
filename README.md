# whatif-factory

An automated daily pipeline for **"What if…?" science shorts** on Instagram Reels and YouTube Shorts. Every video is an original **blocky voxel 3D animation written in code** (Remotion + three.js). There is no AI imagery. It runs entirely on a Windows laptop: Claude (via the `claude` CLI) writes and checks, local tools speak and render, and you approve each video with one tap in Telegram.

- 🎬 Demo renders: `out/demo_voiceover.mp4` (the Moon disappears) and `out/demo_visual.mp4` (Earth stops spinning for 5 seconds), made with `python -m pipeline.demo` + the render commands below.
- 🧰 Setup: **[SETUP.md](SETUP.md)**.

## How it works

```mermaid
flowchart TD
    A[05:30 Analytics job] -->|posts ≥72h old| M1[(memory/performance.json)]
    A -->|hit| HT[hook-tester agent → 3 test hooks] --> HB[(memory/hook_bank.json)]
    A -->|flop| LE[lesson agent → 1 lesson] --> CM[(memory/content_map.json)]

    B[06:00 Build job: python -m pipeline.run] --> R1[1 Research<br/>IG Business Discovery, outliers ≥10× median,<br/>whisper first 5 s, haiku tags]
    R1 --> R2[2 Hook<br/>patterns → hook bank]
    R2 --> R3[3 Strategy<br/>pick one new topic]
    R3 --> R4[4 Script · opus<br/>voiceover or visual mode, beats, claims]
    R4 --> R5[5 Fact-check · web search<br/>+ optional Gemini; ≤2 rewrites, then cut]
    R5 --> R6[6 Style<br/>blocky3d registry]
    R6 --> R7[7 Voice + timing<br/>Kokoro TTS + faster-whisper → timeline.json]
    R7 --> R8[8 Code + render<br/>coder agent writes Episode.tsx → Remotion MP4<br/>retry ×3, sonnet→opus, still review]
    R8 --> R9[9 Cover + caption · haiku]
    R9 --> R10[10 Telegram: Post / Skip / Redo caption]
    R10 --> C[Every 30 min: Post job]
    C -->|approved and after 19:00 IST| P[Instagram Reel + YouTube Short] --> TG[Links to Telegram]
    HB -.-> R2 & R4
    CM -.-> R3 & R4
```

Each run lives in `runs/YYYY-MM-DD/`. Each step reads the previous step's JSON and writes its own, so runs can be resumed. Every agent output is validated against `pipeline/schemas/*.json` (plus semantic checks); an invalid answer is re-asked once and then fails loudly. Failures are sent to Telegram with the step name, the error and the log path (`runs/logs/`).

### The brain: Claude
- Agents live in `.claude/agents/<name>.md` (frontmatter `model:`, optional `tools:`). The pipeline runs them headless: `claude -p --safe-mode --model … --system-prompt … --output-format json --json-schema … --tools …`.
- If the CLI hits its usage limit, that call is retried through the Anthropic API (`ANTHROPIC_API_KEY`). Each fallback's estimated cost goes to `runs/api_spend.json`, and fallbacks are refused once the total passes `api_fallback.budget_usd` (default $20).

| Agent | Model | Used for |
|---|---|---|
| research-tagger | haiku | tag outlier topics |
| hook | sonnet | outlier openings → abstract hook patterns |
| strategy | sonnet | pick today's topic |
| script | opus | mode choice + beats + claims, and fact-check rewrites |
| factcheck | sonnet + WebSearch/WebFetch | verdict + sources per claim |
| coder | sonnet → opus | write `Episode.tsx`, review stills |
| cover-caption | haiku | cover frame + IG/YT copy |
| lesson / hook-tester | sonnet | learning loop |

## Run steps by hand

```powershell
.\.venv\Scripts\python.exe -m pipeline.run                       # today's build, resumes where it stopped
.\.venv\Scripts\python.exe -m pipeline.run --from script          # redo from a step
.\.venv\Scripts\python.exe -m pipeline.run --only factcheck       # just one step
.\.venv\Scripts\python.exe -m pipeline.run --to voice             # stop after a step
.\.venv\Scripts\python.exe -m pipeline.run --date 2026-12-24
.\.venv\Scripts\python.exe -m pipeline.run --dry-run [--no-render]  # fixtures everywhere
.\.venv\Scripts\python.exe -m pipeline.run --mock-social          # real Claude, fake Instagram/YouTube, scratch memory

.\.venv\Scripts\python.exe -m pipeline.post                       # read Telegram buttons, post if approved + time
.\.venv\Scripts\python.exe -m pipeline.analytics                  # measure posts ≥72 h old, learn

# renderer
.\.venv\Scripts\python.exe -m pipeline.demo                       # rebuild demo timelines (TTS)
.\.venv\Scripts\python.exe -m pipeline.steps.render --episode demo-moon --out out/demo_voiceover.mp4
.\.venv\Scripts\python.exe -m pipeline.steps.render --episode demo-earth-stop --out out/demo_visual.mp4
cd renderer; npx remotion studio src/index.ts                    # live preview in the browser
```

Steps: `research, hook, strategy, script, factcheck, style, voice, render, cover, approval`.

## Two modes
- **voiceover**: 35 to 55 s of Kokoro narration (100 to 140 words). Big captions highlight each word as it's spoken, and the music ducks under the voice.
- **visual**: 20 to 45 s with no voice. Punchy text cards (≥ 0.3 s per word, 1.2 s minimum), music carries the video, plus SFX and a countdown for "for N seconds" topics.

The script agent picks the mode. A run of more than 3 videos in the same mode is broken automatically, unless the lessons say otherwise. Once each mode has ≥ 5 measured posts, `content_map.json` keeps a running voiceover-vs-visual comparison that the strategy and script agents read.

## The renderer
`renderer/src/blocky/` is the shared component library: voxels (instanced), box-built humanoids with poses, city, cars, trees, ocean (with surge), clouds, terrain, Earth, Moon, Sun, planets, stars, particles (fire, smoke, dust, sparkles, debris), sky gradients, lighting presets, a keyframe camera rig (dolly, orbit, push-in, shake), captions, text cards, countdown and soundtrack. **`renderer/BLOCKY_GUIDE.md`** is the contract the coder agent follows. The output is 1080×1920, 30 fps, H.264, SDR bt709, about 12 Mbps, with audio loudness-normalised to -14 LUFS.

## Add a new style
1. Build a component library in `renderer/src/<style>/` that follows the same contract (scene wrapper, camera rig, shell with captions and cards). Copy `blocky/` as a starting point.
2. Write `renderer/<STYLE>_GUIDE.md` (rules, components, scene vocabulary).
3. Register it in `styles/registry.py` with `enabled=True`. The picker weights enabled styles by median views (with a 15% exploration floor).
4. In `pipeline/steps/render.py`, `coder_prompt()` reads `BLOCKY_GUIDE.md` and the blocky exports. Make it read the guide and library from `style.json` (`guide`, `library_dir`) and give the coder an example episode in that style.

## Layout
```
.claude/agents/   agent prompts          pipeline/        orchestrator, steps, API clients, schemas
renderer/         Remotion project       memory/          accounts, hook bank, content map, performance
styles/           style registry         assets/          music + sfx (+ LICENSES.md)
scheduler/        Task Scheduler setup   tests/           pytest for pure logic
fixtures/         dry-run responses      config.yaml      times, thresholds, budgets, models
```

## Costs
No paid services beyond your Claude Pro plan. The Anthropic API is used only as a capped fallback. Gemini is optional (free tier). Kokoro, faster-whisper, Remotion and ffmpeg are local and free. Music and SFX are procedurally generated (CC0) unless you add your own free-licence tracks.
