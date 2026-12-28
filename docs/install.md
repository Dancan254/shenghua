[← Back to the README](../README.md)

# Install, update and set up

## Requirements

| | |
|---|---|
| A coding agent: [Claude Code](https://claude.com/claude-code), [Kimi Code CLI](https://www.kimi.com/code), Codex CLI, Cursor, Gemini CLI, [OpenCode](https://opencode.ai), or any agent that runs shell commands | runs the skill |
| Node 20+ | frame rendering |
| Python 3.10+ with `faster-whisper` and `numpy` | transcription and sound synthesis |
| FFmpeg | mixing and encoding |
| `yt-dlp` *(optional)* + `node` or `deno` | YouTube and other video pages; the JS runtime solves YouTube's download challenge |
| `PEXELS_API_KEY` *(optional)* | adds Pexels stock photos and video to media search ([free key](https://www.pexels.com/api/)) |
| `GIPHY_API_KEY` *(optional)* | adds GIPHY to reaction gif search ([free key](https://developers.giphy.com/dashboard/)) |

Runs on macOS and Linux. On Windows, run your agent inside WSL: the scripts are bash.

```bash
pip install -r skills/shenghua/scripts/requirements/core.txt
# macOS: brew install ffmpeg node   ·   Debian/Ubuntu: sudo apt install ffmpeg nodejs npm
# macOS presenter mode needs libwebp, dropped from Homebrew's core ffmpeg:
# brew install ffmpeg-full
```

On macOS, Homebrew's Python refuses a system-wide `pip install`; the
[workflow guide](workflow.md#1-install-the-tools) has the per-platform steps with a virtual environment.

## Add the skill

**As a plugin** (recommended):

Inside Claude Code:

```
/plugin marketplace add Dancan254/shenghua
/plugin install shenghua@shenghua
```

Inside Kimi Code CLI:

```
/plugins install https://github.com/Dancan254/shenghua
```

Then start a fresh session (`/new` in Kimi Code, or `/restart` in Claude Code).

**Or one command**, which finds every agent on your machine and installs the skill where each one reads
it — Claude Code, Kimi Code CLI, Codex, Cursor, Gemini CLI, OpenCode, all at once:

```bash
git clone https://github.com/Dancan254/shenghua && bash shenghua/install.sh
# or without cloning first:
curl -fsSL https://raw.githubusercontent.com/Dancan254/shenghua/main/install.sh | bash
```

`install.sh --list` shows what it detects, `--dir <skills dir>` installs for any other harness, and
`--uninstall` takes it back out. Re-running the same command **updates** the skill in place — the
downloaded Chromium, fonts and voice models are kept, so an update re-downloads nothing. Start a fresh
session afterwards: agents read skill metadata at session start.

<details>
<summary>Installing by hand instead</summary>

The skill follows the [Agent Skills](https://agentskills.io) standard, so the same folder works in every
agent that reads `SKILL.md`:

```bash
git clone https://github.com/Dancan254/shenghua
# Claude Code
cp -r shenghua/skills/shenghua ~/.claude/skills/
# Kimi Code CLI
cp -r shenghua/skills/shenghua ~/.kimi-code/skills/
# Codex CLI (also read by OpenCode and Gemini CLI)
cp -r shenghua/skills/shenghua ~/.agents/skills/
# Cursor (2.4+)
cp -r shenghua/skills/shenghua ~/.cursor/skills/
# Gemini CLI
cp -r shenghua/skills/shenghua ~/.gemini/skills/
# OpenCode
cp -r shenghua/skills/shenghua ~/.config/opencode/skills/
```

One copy can serve several agents: OpenCode also reads `~/.claude/skills/` and `~/.agents/skills/`, so a
skill installed for Claude Code or Codex shows up in OpenCode too.
</details>

## Updating

```bash
bash shenghua/install.sh --check    # which installs are behind the latest main? (read-only)
bash shenghua/install.sh --update   # update in place — downloaded fonts, Chromium and assets are kept
```

(Use the path to your clone; the curl one-liner works too. Plugin installs update through the plugin
manager instead.) `bash …/shenghua/scripts/doctor.sh` checks an install's health any time and names
the fix for anything missing.

## One-time setup

Nothing to run by hand: the agent runs `setup.sh` the first time you use the skill. It installs
`playwright-core` and its Chromium build, and downloads GSAP and the fonts. It prints `ready` or names
exactly what is missing. Two optional extras, once each: `setup.sh --voices` adds the offline character
voices for script mode (~500 MB); `setup.sh --vision` adds face detection (opencv plus a small model),
which keeps the speaker framed in presenter layouts and faces in frame in sourced photos — everything
works without it.

If you copied the skill instead of installing the plugin, you can run it yourself first:

```bash
bash ~/.claude/skills/shenghua/scripts/setup.sh
# or, for Kimi Code CLI:
bash ~/.kimi-code/skills/shenghua/scripts/setup.sh
```


## Use it with another agent

Nothing here is tied to one model. `skills/shenghua/SKILL.md` is a plain workflow document, and
the scripts are Python, Node and bash that call no model at all. Any agent that can run shell commands
and write files can follow it:

```bash
git clone https://github.com/Dancan254/shenghua
bash shenghua/skills/shenghua/scripts/setup.sh
```

Then point your agent at `SKILL.md` and give it the recording; the [workflow guide](workflow.md)
has copy-paste prompts written that way. Claude Code users get the same thing through `/plugin install`,
and Kimi Code CLI users through `/plugins install`, which only saves the cloning.

**What the agent needs:** a shell, file writing, and the ability to read text output. Vision is
optional and helps wherever there's an image to judge: the brand board, the key preview, sourced photos
and the contact sheet. An agent that cannot see images hands those to you to confirm, and runs
`brand_kit.py check` and `render.js check`, which report contrast and layout problems as text. No step needs audio, so every agent has to ask
you to listen to the mix before posting.
