# AGENTS.md

Instructions for AI coding agents (Claude Code, Codex, Cursor, and others) working **on this
repository**. If you are *running* the skill to make a video, follow
`skills/shenghua/SKILL.md` instead.

## What this repo is

One skill, `shenghua`, packaged as a plugin for Claude Code and Kimi Code CLI. It is
model-agnostic and turns a voice recording into an animated vertical video. With no recording (script
mode), `speak.py` voices a written script with one offline voice per character, and cartoon hosts in the
template act it out. Everything lives in `skills/shenghua/`.

```
skills/shenghua/
├── SKILL.md                     the core workflow the agent follows at run time (every mode)
├── brand.example.json           fallback brand kit (version 2) when the user has none
├── examples/kits/               two fictional kits (dark Northwind, light Lumen) for testing and copying
├── references/
│   ├── scene-blocks.md          scene catalogue, pacing rules, sound cues, safe zones
│   ├── presenter.md             presenter mode: keying, layouts, speaker position, pacing
│   ├── long-form.md             long form: chapter projects, holds, captions off, landscape zones, assembly
│   ├── declarative.md           optional versioned shots.json plans compiled into the standard engine
│   ├── jobs.md                  local start/status/logs/cancel control for long steps
│   ├── mcp.md                   optional stdio MCP adapter over the same validated APIs
│   ├── face-bookends.md         bookends mode: face shots, [FACE]/[VOICE] sections, extract_face.sh
│   ├── brand-kits.md            creating and managing kits, the kits folder, the brand board, glyphs
│   └── explainers.md            script mode: explainer shape, analogy, cast, script format, voices
├── templates/                   visual theme engine + themes
│   ├── kinetic.html             the shared HTML/JS engine + demo shots
│   ├── board.html               the brand board: one kit shown in one theme, for approval
│   ├── sounds.json              CC0 sound packs (audio.pack) and the music library (audio.music): archive URLs, sha256, files
│   ├── templates.json           theme catalogue: canvas (dark/light), mood, extra fonts, motion profile
│   └── themes/                  shared.css (kit tokens, backgrounds, people/footage blocks) + one CSS per theme
├── tests/                       unittest suite (numpy; synthetic ffmpeg tests skip without it), run from the repo root
└── scripts/
    ├── setup.sh                 dependency check, locked npm/assets, Chromium, GSAP, fonts; --voices, --vision, --enhance
    ├── setup_assets.py          assets.lock.json hashes, atomic downloads, offline cache reuse
    ├── assets.lock.json         reviewed versions and sha256 for GSAP, theme fonts, Kokoro and YuNet
    ├── model_assets.py          immutable Whisper downloads and verified DeepFilterNet extraction
    ├── models.lock.json         upstream model revisions and per-file sha256; local folders used as-is
    ├── lock_models.py           maintenance-only refresh of reviewed model revisions and digests
    ├── requirements/            pinned core, voices, vision and enhance Python dependency sets
    ├── doctor.sh                install health check: required + optional pieces, kit fonts; names the fix, exit 1 on gaps
    ├── make.sh                  fast path: prepare (doctor+transcribe+trim+theme suggestions) / finish (render+deliver+verify)
    ├── suggest_theme.py         ranks themes for a mode/topic from templates.json, deterministic
    ├── speak.py                 script mode: script → voice.wav + speech.json/js + aligned words.json
    ├── transcribe.py            faster-whisper, word-level timestamps; config.json for model/device defaults
    ├── trim_take.py             cut dead air: lossless voice.wav, word times shifted to 0, take.json (+ probe block for video); --remove-fillers (audio-only)
    ├── enhance_voice.py         optional DeepFilterNet cleanup: voice.wav → voice-clean.wav (setup.sh --enhance)
    ├── episodes.py              split a script/transcript into epN folders at sentence boundaries; status shows series progress
    ├── key_greenscreen.py       green-screen take → presenter/fNNNNN.webp with alpha, resumable; 30 fps edit frames
    ├── retime.py                re-time an edit onto a retake of the same script
    ├── build_captions.py        applies fixes.json → words.js + captions.srt/vtt; --from-srt re-imports externally edited captions
    ├── brand_kit.py             kit validation, colour derivation, contrast/glyph report, kits folder, per-kit install
    ├── init_kit.py              answers or client files → a kit in the kits folder; --from converts a version-1 brand.json
    ├── fill_template.py         kit + theme + geometry + duration → work/index.html (or board.html); keeps authored shots; --shots, --energy, --captions, --platform
    ├── shots.py                 validates shots.schema.json and compiles catalogue/raw shots into the standard engine
    ├── jobs.py                  allowlisted local jobs: atomic state, JSON events, logs, duplicate lock, group cancel
    ├── mcp_server.py            optional root-scoped stdio MCP tools over doctor, pipeline, shots, jobs and delivery
    ├── extract_face.sh          to-camera video → face/fNNNNN.jpg, numbered by edit frame
    ├── face_zones.py            optional YuNet face boxes from face/ frames → facezones.js for overlap checks
    ├── find_media.py            photo/video search (Commons, Openverse, Archive, Pexels, web, YouTube) + credits.json
    ├── excerpt.js               article/PDF passage → excerpts/<name>.png + highlight box in excerpts.js + credits.json
    ├── extract_clip.sh          fetched clip → clips/<name>/fNNNNN.jpg (+ clips/<name>.wav)
    ├── render.js                stills | frames | stream | cues | check | board, driven by window.renderAt(t)
    ├── render-frames.sh         parallel frame rendering, resumable; --resolution 4k, --blur, --force
    ├── render_fingerprint.py    hashes visual inputs/settings so chunk resume never reuses stale video
    ├── render-chunks.sh         default for finals: streams frames into the encoder in chunks, fingerprinted resume, no frames directory
    ├── preview.py               serve a work dir with a browser shell: play/scrub/click-to-seek around renderAt; --check self-tests headless
    ├── contact-sheet.sh         stills → one review image
    ├── synth_audio.py           cues.json + the kit's audio block → sfx.wav + music.wav + mix.json (+ duck envelope from words.js)
    ├── mix-audio.sh             the soundtrack both encoders share: voice + ducked clip audio + ducked music + SFX → mix.wav
    ├── mix-encode.sh            frames + mix-audio.sh → mp4; --10bit, --embed; bitrate cap scales with the canvas
    ├── check_quality.py         VMAF gate: encoded output vs source video, skips cleanly without libvmaf
    ├── deliver.sh               master + stereo web copy + captions + cover + credits.txt → delivery/; quality gate vs the source (--source, --skip-quality)
    └── assemble.py              long form: chapters.json → one master, one loudness pass, merged captions, YouTube chapters
```

`.claude-plugin/marketplace.json` registers the skill for Claude Code's `/plugin install`, and
`.kimi-plugin/plugin.json` registers it for Kimi Code CLI's `/plugins install`. Both are additive: other
hosts ignore them and read `SKILL.md` directly. `install.sh` at the root is the install path for
everyone else: it copies the skill into an agent's skills directory (auto-detect, or `--dir`), updates
in place without losing setup.sh's downloads, checks for updates (`--check`, comparing each install's
`.installed-from` commit against the remote main), and uninstalls. Keep it dependency-free, working on
macOS's bash 3.2, and working when piped through `curl | bash`.

## What an agent needs to run this

The skill is model-agnostic by construction — no script calls a model, and `SKILL.md` names no vendor.
Keep it that way:

- **Required:** a shell, file writing, reading text output. Every script prints a one-line result and a
  `Next:` line, so an agent can follow the workflow from stdout alone.
- **Optional:** vision. Step 5 (judging a downloaded image), Step 7 (reading the contact sheet), and
  automatic face measurements benefit. The visual checks have a documented text path: list images for
  the user to confirm, and `render.js check`, which measures every shot and reports defects as text.
- **Never assumed:** audio. Nothing can hear the mix, so the workflow always asks the user to listen.

A change that makes any step impossible without vision, or that ties the workflow to one agent's tool
names, breaks this.

## Invariants — do not break these

1. **Rendering is deterministic.** The composition exposes `window.renderAt(t)` and every frame is a
   seek to `f / 30`. No `Math.random()`, no `Date.now()`, no `requestAnimationFrame`-driven state, no
   GSAP `repeat: -1` or `yoyo` on the main timeline. Grain uses the seeded PRNG in the template.
   Playback with a `requestAnimationFrame` loop lives only in `_preview.html` (preview.py's shell);
   the composition itself never auto-plays.
2. **Every sound comes from a cue.** Helpers that make noise push into `window.SFX`;
   `synth_audio.py` must handle every cue `type` the template or `scene-blocks.md` documents. Adding a
   cue type means changing both, plus `brand_kit.CUE_TYPES` (a unit test holds the two in step).
3. **Frame ranges are two arguments.** `render.js frames <html> <out> <from> <to>`. A single quoted
   `"from to"` renders zero frames; `render.js` rejects it — keep that check.
4. **The mix pads to the full duration.** `mix-audio.sh` (shared by `mix-encode.sh` and `render-chunks.sh`) uses `apad` + `atrim`; without it `loudnorm`
   trims the tail and the video comes out short.
5. **The encoder caps bitrate.** Film grain defeats CRF alone; removing `-maxrate` produces 800 MB files.
   The encode also converts RGB frames with the BT.709 matrix and tags the stream BT.709; without both,
   phones shift the brand colours.
6. **Final frames are supersampled PNG.** `render.js` renders at 2x device pixels and saves 1x PNG, so
   edges stay crisp and red text has no JPEG chroma bleed. JPEG frames are for `VV_QUALITY=draft` only,
   and `mix-encode.sh` refuses a frames directory that mixes the two. `render.js stream` writes those
   same frame bytes to stdout only (image2pipe); every diagnostic goes to stderr.
7. **Nothing third-party is committed.** GSAP, fonts, `node_modules`, and Chromium are downloaded by
   `setup.sh`. Never add them to git.
8. **Placeholders are `{{dotted.names}}`** filled by `fill_template.py`. A new placeholder needs a value
   there and, if it comes from the kit, a field `brand_kit.py` validates and `brand.example.json` shows.
9. **Every fetched file is credited.** `find_media.py` records each download in `credits.json` with its
   licence, and marks web and YouTube files as unlicensed so the report can name them. A new source must
   do the same, and must be listed in `LICENSED_SOURCES` only if its results genuinely carry a licence.
10. **Every theme styles every block, in the kit's colours.** A theme CSS defines every class `kinetic.css`
   does plus the `--panel`, `--panel-fg`, `--frame`, `--radius`, `--display` tokens `shared.css` reads. Every
   colour is a `--brand-*` token or a `color-mix()` of one; the only literals are pure black and white and
   the `--fx-*` (effect) and `--host-*` (cartoon host) declarations in `shared.css`, and CI fails on any
   other. A theme declares its canvas (`scheme`: dark or light) in `templates.json`; the kit's display font
   always wins, and a theme's own typeface (`templates.json` → `fonts`) is only its fallback.
11. **Hosts are pure functions of `t`.** `renderHosts(t)` derives every mouth, blink and bob from `t` and
   `speech.js`; a host never keeps state between frames. `speech.js`, `faces.js`, `facezones.js` and
   `excerpts.js` always exist (`fill_template.py` writes an empty one of each), so a recording without
   speakers, face measurements or captured excerpts renders hosts idle, photos unshifted and no document
   cards rather than failing.
12. **Characters are original.** The shipped hosts are original designs. Never add a host that imitates an
   existing cartoon, film or game character.
13. **Scripts fail loud.** Every script prints a one-line result and a `Next:` line, and on failure names
   the missing input and the fix. Match that shape.
14. **Presenter frames are numbered by edit frame and keying resumes.** `key_greenscreen.py` applies
   `take.json`'s cut when it keys, so frame N of the edit is `presenter/fNNNNN.webp` with no runtime offset.
   A re-run keys only frames whose WebP is incomplete, and workers stop when their parent dies, so a killed
   run never leaves a process writing frames a resumed run is also writing. Keep both properties: agents run
   this step for most of an hour, often past their shell's time limit.
15. **No render on a fallback font.** `render.js` loads every kit family by name before `stills`,
   `frames`, `check` and `board`, and exits 1 if one has no face: a lost font otherwise renders silently in
   a lookalike with different spacing, which no one notices until the captions shift. `check` also flags
   single characters no kit face covers, unless the kit's `fonts.fallback` marks them deliberate.
16. **Chunk resume is fingerprinted.** `render-chunks.sh` reuses complete chunks only when the composition,
   local visual assets, renderer and video settings match `render_fingerprint.py`. Any mismatch invalidates
   the chunk set automatically; `--force` remains the manual escape hatch.
17. **Job state is atomic and writers are exclusive.** `jobs.py` holds one lock per work directory and step,
   records reconnectable state, and cancels the whole process group. MCP exposes only these validated
   operations inside explicit filesystem roots, never an arbitrary shell.
18. **Downloaded models are locked and verified.** Named Whisper models resolve to the immutable
   revisions and per-file hashes in `models.lock.json`; DeepFilterNet uses its verified archive and
   extracted files. Valid caches work offline and corruption fails before model activation. Local
   CTranslate2 folders remain user-supplied and are used as-is. `lock_models.py` refreshes the lock
   only for an intentional, reviewed update.

## Conventions

- **Bash:** `set -euo pipefail`, quote every variable, `SCRIPTS_DIR` resolved from `BASH_SOURCE`. Scripts
  are called from zsh too — never rely on word splitting.
- **Python:** 3.10+, standard library plus `numpy` and `faster-whisper` only (`find_media.py` uses `urllib`;
  `speak.py` alone also needs `kokoro-onnx`, installed by `setup.sh --voices`; `key_greenscreen.py`,
  `face_zones.py` and `find_media.py` use `opencv` only when `setup.sh --vision` installed it; `enhance_voice.py` needs
  `deepfilternet`, installed by `setup.sh --enhance`). `argparse`, a `main()`
  returning an exit code, errors to stderr.
- **JavaScript:** `render.js` and `excerpt.js` depend on `playwright-core` only; the template on GSAP
  only. `excerpt.js --pdf` also needs `pdftoppm` (poppler) on PATH, an external binary like ffmpeg.
- **Comments** explain *why*, never *what*. One line.
- **No new dependency** without a reason in the PR description and an entry in `THIRD_PARTY.md`.

## How to verify a change

Run the unit-test suite first (numpy only, no setup needed):

```bash
python3 -m unittest discover -s skills/shenghua/tests -t skills/shenghua
```

The pipeline itself is verified end to end on a **clean copy**, because a cached setup hides broken
installs:

```bash
C=$(mktemp -d) && cp -r skills/shenghua "$C/skill" && S="$C/skill/scripts" && W="$C/work"
K="$C/skill/examples/kits/northwind"                # repeat the run with examples/kits/lumen
bash "$S/setup.sh" "$K"                              # must print "ready"
python3 "$S/brand_kit.py" check "$K"                 # contrast report, exit 0
python3 "$S/fill_template.py" "$W" 6 --format landscape --brand "$K" --template aurora --board
node "$S/render.js" board "$W/board.html" "$W/board.png"     # look at it
python3 "$S/transcribe.py" <any short speech clip> --outdir "$W" --model base
python3 "$S/build_captions.py" "$W"
python3 "$S/fill_template.py" "$W" 9.5 --brand "$K"
node "$S/render.js" stills "$W/index.html" "$W/stills" 1.0,2.4,5.0,7.8
bash "$S/contact-sheet.sh" "$W/stills" "$W/contact.jpg"      # look at it
node "$S/render.js" cues "$W/index.html" "$W/cues.json"
python3 "$S/synth_audio.py" "$W/cues.json" 9.5 "$W"
bash "$S/render-frames.sh" "$W/index.html" "$W/frames" 9.5 8
bash "$S/mix-encode.sh" "$W" <the same clip> 9.5 "$W/out.mp4"
ffmpeg -v error -y -ss 5 -i "$W/out.mp4" -frames:v 1 "$W/verify.jpg"   # look at it
```

A change is verified when: `setup.sh` prints `ready`, every step exits 0, `contact.jpg` and
`verify.jpg` look right, and `mix-encode.sh` reports the expected duration and roughly −14 LUFS.
**Look at the images.** Renders that exit 0 can still be blank, clipped, or in a fallback font.

Do not pipe a step through `tail`/`head` when checking it — the pipe hides the exit code.

## Scope

- Changes to the workflow belong in `SKILL.md`; mode detail lives in `references/` (`presenter.md`,
  `face-bookends.md`, `brand-kits.md`, `explainers.md`); changes to visual vocabulary belong in
  `references/scene-blocks.md` *and* the template helpers.
- Keep `SKILL.md` imperative and short enough for an agent to follow in one pass.
- Do not add per-user or per-brand content to the repo; it lives in the user's own kit folder. The only
  kits in the repo are the fictional ones in `examples/kits/`; never add a real company's brand there.
