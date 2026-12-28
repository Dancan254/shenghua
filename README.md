[![Shenghua. Voice in, picture out. Give your agent one recording and get a finished video, captions and credits.](docs/images/banner.png)](#install)

<div align="center">

**An open source skill that gives your AI coding agent a video editor.**<br>
Record a voice note, or just name a topic. Get an animated video in your brand's colours.

[Install](#install) · [Make a video](#make-a-video) · [Themes](#themes) · [Make it yours](#make-it-yours) · [All features](docs/features.md)

</div>

## See it

<div align="center">

This whole video came from one voice note.

[<img src="docs/demo.gif" width="300" alt="A Kafka vs RabbitMQ explainer: big titles, a message queue diagram, and captions that highlight each word as it is spoken">](https://cdn.jsdelivr.net/gh/Dancan254/shenghua@v2.11.1/docs/demo.mp4)

**[Watch all 42 seconds with sound](https://cdn.jsdelivr.net/gh/Dancan254/shenghua@v2.11.1/docs/demo.mp4)** · [How it was made](skills/shenghua/examples/kafka-vs-rabbitmq/)

</div>

## How it works

![Four steps: record a voice note or just pick a topic, approve your brand look and shot list, render on your own machine, then post with captions and credits.](docs/images/how-it-works.png)

You approve the look and the plan before anything renders. Transcription, rendering and sound all run on your machine, so your recording isn't uploaded to a video editing service.

<h2 id="install"><img src="docs/images/part-1.png" alt="1. Install (one command)" width="100%"></h2>

You need Node 20+, Python 3.10+ and FFmpeg, on macOS or Linux. On Windows, use WSL. [Set up those tools first](docs/workflow.md#1-install-the-tools) if you don't have them.

```bash
curl -fsSL https://raw.githubusercontent.com/Dancan254/shenghua/main/install.sh | bash
```

This finds the agents on your machine and adds the skill to each one: Claude Code, Kimi Code CLI, Codex, Cursor, Gemini CLI and OpenCode. Then start a fresh session. The first video takes a little longer, because the agent downloads what it needs.

Prefer a plugin, a manual install, or another agent? See [all the ways to install](docs/install.md).

<h2 id="make-a-video"><img src="docs/images/part-2.png" alt="2. Make a video (one prompt)" width="100%"></h2>

Tell your agent what you have:

| You have | Say this |
|---|---|
| **A voice note** | make a video out of ~/Downloads/voice-note.m4a |
| **A phone video of you** | make a video out of ~/Movies/take-1.mp4 with my face on the first and last line |
| **A green-screen talk** | edit ~/Videos/talk.mp4 in presenter mode with my brand kit, landscape |
| **Only a topic** | explain Kafka consumer groups with cartoon characters, 90 seconds |
| **A long talk to cut down** | make a 60-second vertical Short from 2:10 to 3:10 of ~/Videos/talk.mp4, presenter mode |

You get the video and caption files in `~/shenghuas/`, plus credits for any images it used. Then ask for changes in plain words:

> make the intro punchier · use my music track ~/Music/bed.mp3 · a square version for the feed

Using only a topic needs the offline voices, a one-time download of about 500 MB. [More about each way to make a video](docs/prompts.md).

First time? The [step-by-step guide](docs/workflow.md) goes from a fresh machine to a finished video. Filming someone? Send them the [recording guide](docs/recording-guide.md).

### Themes

![The eight themes side by side in the same colours: kinetic, aurora, newsroom, blueprint, documentary, minimal, brutalist and retro. Each has its own headline and caption style.](docs/images/themes.png)

These are real renders, all with the same colours and font. Each theme also has its own texture and motion. The agent picks one to fit your topic, or you can [choose](docs/workflow.md#5-choose-a-theme).

<h2 id="make-it-yours"><img src="docs/images/part-3.png" alt="3. Make it yours (one brand kit)" width="100%"></h2>

The first time, the agent asks for your name, colours and fonts, and saves them as a **brand kit**. You can add your logo too. Every video after that uses it. "Just use the defaults" is a fine answer.

Making videos for clients too? Keep a kit for each one and name it in the prompt. [More about brand kits](docs/brand-kits.md).

## What's inside

- **Captions, word by word**, highlighted as you speak
- **Animated scenes:** big type, diagrams, charts, terminals and stamps
- **Sound effects and music** that dip under your voice
- **Real photos and clips** of the people and products you mention, with credits
- **Any shape:** vertical, landscape, square or portrait, up to 4K
- **Long videos too**, built chapter by chapter

[See everything it can do](docs/features.md).

## Good to know

- **Listen before you post.** The agent can measure loudness, but it can't hear the mix.
- **Rendering takes time.** Expect 6 to 9 minutes for a 108-second Short on 10 CPU workers, plus transcription. You can ask for a quick draft first.
- **Your recording sets the limit.** Sharp graphics can't rescue a blurry face or bad sound.
- **Check image licences.** Images and clips found on the web keep their own. The report marks the ones without a clear licence.

## Contributing

Issues and pull requests are welcome. Start with [CONTRIBUTING.md](CONTRIBUTING.md). Working with an AI agent? Point it at [AGENTS.md](AGENTS.md).

## Who made this

I'm **Ian Dancan**, a backend engineer in Nairobi. I teach Java and Spring Boot.

[X](https://x.com/your_javaguy) · [LinkedIn](https://www.linkedin.com/in/ian-dancan/) · [Substack](https://substack.com/@yourjavaguy)

[MIT License](LICENSE). Downloaded tools, fonts and images keep [their own licences](THIRD_PARTY.md).
