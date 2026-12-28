[← Back to the README](../README.md)

# What Shenghua can do

- **Word-level captions** with a highlight box that follows the word being spoken — word-by-word pop,
  rise or fade motion depending on the theme, with keyword words landing in the accent colour
- **A new shot every 1–4 seconds**, cut on the word, not the sentence
- **Spring-physics motion**: `slam`/`pop`/`rise` take a `"spring"` ease, `bounce`/`flip`/`roll`
  add three more shot entries, and `punchIn()`/`punchPulse()` add push-ins and snap-zooms on emphasis
  beats — all deterministic, all pure functions of the timeline
- **Long-form YouTube videos too**: record and build a 30-minute explainer chapter by chapter, each one
  its own small project, then `assemble.py` joins them with one loudness pass, merged captions and
  ready-to-paste YouTube chapter timestamps. Diagrams hold and evolve instead of cutting every few
  seconds: slots, tiles that move between them, and scheduling timelines that fill in as you speak
- **Kinetic typography**: slams, highlight boxes, strike-throughs, stacked slogans, counters
- **Scene blocks**: terminals typing, stamps, VHS and CRT era looks, diagrams with flowing packets,
  charts, photo tape-ins, logo walls, montages
- **Eight themes that move differently**: kinetic, documentary, newsroom, blueprint, brutalist, aurora,
  minimal, retro. Each brings its own texture, captions *and* motion (default transition, shake, flash),
  rendered in your brand's colours; the agent picks one to fit the topic
- **Brand kits for any brand**: colours, the brand's own fonts and logos in one folder; a **brand board**
  shows the kit in a theme, with a contrast check, before anything renders. Keep as many kits as you work
  with — yours plus clients' — in the kits folder with a default; `brand_kit.py list` shows them and
  naming one in the prompt picks it for that video
- **Real people, real footage**: mention a founder and the agent finds their photos and talks (Wikimedia
  Commons, Openverse, Internet Archive, web image search, YouTube, optional Pexels), shows them with a
  lower third, a picture-in-picture clip or a portrait quote, and hands you the credits for the description
- **Quote the source**: name a paper or article passage and `excerpt.js` captures it from the URL or PDF
  into a *document card* — the excerpt on screen in a framed card, a highlight box sweeping the exact
  quoted lines as they're spoken, the source credited in the description
- **Logo chips**: drop a small brand chip on screen when the video names a company or product
- **Clip audio**: a speaking clip can carry its own sound, ducked under your narration
- **Camera moves**: whips, punch-in zooms, micro-shake on hits
- **Sound design**: 10 cue types (hits, whooshes, typing, ticks, risers…) placed by the timeline
  itself, synthesized by default; a brand kit can swap in a CC0 sound pack, a CC0 lo-fi music track or its own files, mute or
  re-level any of them, and bring its own music track
- **A music bed** that ducks automatically under the voice, drops out before the final line, and can act
  out the script: a tape stop when something hangs, a muffled stretch that opens on the reveal, a stuck loop
- **Film finish**: grain, vignette, loudness normalised to −14 LUFS
- **High-quality output**: frames rendered at 2x and saved lossless, encoded at CRF 16 with correct
  BT.709 colour, so edges stay crisp and brand colours stay true after the platform re-encodes it.
  `VV_QUALITY=draft` gives a fast preview cut; `--resolution 4k` renders a 4K master — or
  `--resolution source` matches whatever the recording was, with the bitrate cap scaling to the canvas
  (16 Mbps at 1080p, up to 68 Mbps at 4K) and `check_quality.py` grading the master against the source
  with a VMAF score
- **A voice that stays clean**: `setup.sh --enhance` adds optional DeepFilterNet cleanup for noisy phone
  recordings, and the music bed now breathes — it swells back up in the voice's pauses instead of staying
  flat-ducked
- **Ready to post**: `captions.srt`/`.vtt` subtitle files with every video, and an optional delivery
  step (`deliver.sh`) that assembles a `delivery/` folder — the master, a web-sized copy, the captions,
  a cover frame and a `credits.txt`
- **No recording? Script mode**: give it a topic ("explain Kafka with cartoon characters") and the agent
  writes an analogy-driven explainer, voices each character offline (a warm teacher, a squeaky
  sidekick), and animates original cartoon hosts who talk when their lines play, with speech bubbles,
  term labels and tokens flying into queues. `setup.sh --voices` installs twelve rotating Kokoro voices
  once; an optional loopback VoiceStudio app adds consented local voice profiles without uploading the script
- **Optional face-cam bookends**: film the script on your phone in one take; your opening line and
  sign-off stay on camera and everything between is animated
- **Presenter mode for green-screen talks**: the speaker is keyed out and stays on screen in your brand's
  background, moving between full-frame, left or right splits, close-ups and picture-in-picture corner
  bubbles — or parked in one position you choose — while panels, checklists and diagrams build beside
  them. Dead air is trimmed, 4K takes are scaled and any frame rate converted automatically; keying
  measures the screen itself and resumes if interrupted
- **Validated shot plans and automation**: optional `shots.json` compiles catalogue blocks into the same
  deterministic engine; `jobs.py` controls long local steps, and `mcp_server.py` offers an optional
  root-scoped MCP stdio adapter ([guide](../skills/shenghua/references/mcp.md))
- **Safe resume and reproducible setup**: changed visual inputs automatically invalidate stale render
  chunks; pinned Python/Node dependencies, sha256-locked assets, and immutable digest-verified
  Whisper/DeepFilterNet models make clean installs repeatable
- **QA gates**: the agent reviews a contact sheet of every shot before the full render, and checks the
  encoded file, not just the preview

## How it works under the hood

```
brand kit ── init_kit.py, setup.sh ──► brand board ── you approve it

voice.mp4                                    ┌ or, with no recording (script mode):
  │                                          │ topic → the agent writes script.txt → you approve it
  │                                          │ speak.py  offline voices per character → voice.wav
  │                                          └ + speech.json (who speaks when) + aligned word times
  │  transcribe.py        faster-whisper, local, word timestamps
  │  trim_take.py         dead air cut from both ends (or an excerpt), word times shifted to 0
  │  key_greenscreen.py   presenter mode: the speaker keyed out of a green screen, frame by frame
  ▼
transcript.txt ── you proofread ──► build_captions.py
  │
  ▼  the agent writes a shot list  ──► you approve it
  │
  ▼  find_media.py        photos + clip sections from licensed sources, the web and YouTube, credits.json
  ▼  extract_clip.sh      clips → frames numbered by edit frame (+ clip audio)
  ▼  fill_template.py + validated shots.json or hand-authored scenes (HTML + GSAP)
  │
  ▼  render.js stills → contact-sheet.sh → the agent reviews, fixes, repeats
  │
  ├─► render.js cues → synth_audio.py      sfx.wav + music.wav
  └─► render-frames.sh                     headless Chromium, frame-exact
          │
          ▼  mix-encode.sh                  voice + ducked clip audio + ducked music + SFX → mp4
          ▼  deliver.sh (optional)          delivery/: master + web copy + captions + cover + credits.txt
```

Every frame is rendered by seeking a paused timeline to an exact timestamp, so the same composition
always produces the same video, however slow the machine.

## Quality, render time and disk space

- **The recording sets the ceiling.** Sharp graphics can't rescue a soft, heavily compressed face. Before a
  shoot, send the speaker the [recording guide](recording-guide.md): 1080p at 20 Mbps or more
  (4K recommended), the phone's own camera app rather than a browser or Zoom, an external mic.
- **The agent cannot hear the result.** Loudness is measured, taste is not. Listen before you post.
- **Render time.** High-quality frames take roughly 6–9 minutes for a 108-second Short on 10 CPU
  workers, plus transcription at 2–3x realtime. Presenter mode adds keying, about 4 frames a second on
  6 cores (~45 minutes for a 6-minute talk). `VV_QUALITY=draft` renders a fast preview first.
- **Long steps run in the background.** Transcribing, keying, rendering and encoding a long take can
  outlast an agent's command time limit, so `SKILL.md` has the agent run them detached and poll the log;
  keying and frame rendering resume where they stopped — re-run the same command.
- **Disk.** Lossless frames are ~1.2 MB each, about 4 GB for a 108-second Short, deleted with `work/`.
  Short on disk? `render-chunks.sh` renders and encodes in chunks, so peak use is one chunk at a time.
- **File size.** Film grain resists compression; the encoder caps the bitrate so a 108-second vertical
  lands around 200 MB. That headroom is what keeps it sharp after the platform re-compresses it.
- **Images and logos** found during an edit keep their own licences. See [THIRD_PARTY.md](../THIRD_PARTY.md).
