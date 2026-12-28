[← Back to the README](../README.md)

# Ways to make a video

**Step by step, from a fresh machine to a finished video, with copy-paste prompts for any agent:**
[the workflow guide](workflow.md).

1. **[Install the skill](install.md)** and start a fresh session.
2. **Set up**: the agent runs `setup.sh` on first use; add `--voices` for script mode and
   `--vision` for face framing. On macOS, put the Python packages in a venv first
   ([per-platform steps](workflow.md#1-install-the-tools)).
3. **Create your brand kit** (once; see [brand kits](brand-kits.md)): the agent asks four questions and writes it to
   `~/.config/shenghua/kits/`. Already have kits? `brand_kit.py list` shows them and
   `brand_kit.py default <name>` sets the one used when a request names none.
4. **Make a video**, in any mode — the prompts below.
5. **Find the result** in `<output dir>/<slug>/` (default `~/shenghuas/<slug>/`): the master mp4
   with `captions.srt`/`.vtt` beside it, plus a `delivery/` folder in the project when the agent runs the
   optional delivery step — the master, a web copy, captions, a cover frame and `credits.txt`.

In Claude Code or Kimi Code CLI:

> make a video out of ~/Downloads/voice-note.m4a

The agent will tell you the transcription estimate, show you the shot list for approval, and hand you the
finished file with image credits and anything it could not verify.

Want to be on camera? Film yourself saying the script on your phone in one take and pass the video:

> make a video out of ~/Movies/take-1.mp4 with my face on the first and last line

Your opening line and sign-off stay on camera, and everything between is animated over the same take.
Record in SDR, not HDR, or the face shots come out washed out.

Recorded against a green screen? Keep the speaker on screen the whole way through:

> edit ~/Videos/talk.mp4 in presenter mode with my brand kit, landscape

The speaker moves between full-frame, split, close-up and corner-bubble layouts while the graphics
build beside them — add a position (`bottom-right`, `left`, …) to park them, or leave it `auto`. From a
long talk, cut a Short:

> make a 60-second vertical Short from 2:10 to 3:10 of ~/Videos/talk.mp4, presenter mode

No recording at all? Describe the explainer and the agent writes the script, voices a character per
role offline, and animates them:

> explain Kafka consumer groups with cartoon characters, 90 seconds

Before recording, send the speaker the [recording guide](recording-guide.md). The full prompts,
approval points and timings are in the [workflow guide](workflow.md).

Useful follow-ups:

> make the intro punchier · use my music track ~/Music/bed.mp3 · render a landscape version · a square version for the feed
