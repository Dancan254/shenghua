# Explainers — script mode

Load this when there is no recording: the user gives a topic ("explain Kafka with cartoon
characters") or a script. You write the script, `speak.py` voices it, and the rest of the workflow
runs on `<work>/voice.wav` as if it were a recording.

---

## Shape of an explainer (90–120 s)

| Beat | Length | What happens |
|---|---|---|
| Hook | 5–10 s | the pain, shown: tangled services, a crash, a queue out of control. End on the question |
| Enter the world | 10–15 s | the analogy that carries the whole video (a sorting depot, a restaurant kitchen, a matatu stage) |
| Concepts | 15–25 s each | one concept per scene, never two. Name it once, on screen, as a `.pill` |
| Failure | 10–20 s | break something (a crash, an outage) and show the concept saving the day |
| Recap | 6–10 s | the terms in one breath, ticked off a list |
| Sign-off | 3 s | the handle and a line from the host |

About 150 words a minute: a 2-minute video is ~280 words. A line is one breath, 20 words at most.

## The analogy

Pick one real-world system whose parts map one-to-one onto the concept's parts, and write the mapping
before the script:

| Concept | Analogy |
|---|---|
| producer | a sender dropping letters at the depot |
| topic | a labelled aisle |
| partition | a pigeonhole; letters only go on the end |
| offset | the number stamped on each letter |
| consumer group | a delivery crew; one member per pigeonhole |

Every scene stays inside the analogy and labels the real term on screen. If a part has no match, the
analogy is wrong; pick another. Local analogies land hardest with a local audience.

## The cast

Two hosts carry most explainers:

- **The teacher** narrates and explains. Calm, warm, a little funny. Speaks ~80% of the lines.
- **The sidekick** asks the question the viewer is thinking ("They both get every letter?"), panics
  when things break, celebrates when they're fixed. One short line per scene at most.

The template ships two original designs: `keeper` (glasses, silver bun, clipboard, a teacher) and
`drone` (a one-eyed delivery drone, a sidekick). Give them names that suit the analogy; the name in
the script is how `speak.py` and `host()` connect a voice to a body.

**Original characters only.** Never draw, name or imitate an existing cartoon, film or game character,
however it's rephrased ("a blue hedgehog", "that yellow sponge"). They are protected, and a video with
them gets claimed or taken down. Offer an original host instead.

## Script format

```
Keeper: Meet Pip. Pip carries messages between five services.
Pip: Which wire goes where?!
Keeper: Every service is wired straight to every other one.
---
Keeper: I'm Mama Log. I run a sorting depot, and my depot is Apache Kafka.
(pause 0.8)
```

`Name:` starts a line, `---` is a scene break (a longer pause), `(pause S)` is silence, `#` is a
comment. A line with no name goes to the narrator. If the teacher also introduces themselves, write
it in the first person; a narrator saying "Meet Mama Log" in Mama Log's voice sounds wrong.

Show the script to the user before voicing it. It is the cheapest thing to change.

## Voices

`speak.py` gives the first speaker `af_heart` (warm, clear) and the second `am_puck` pitched up 1.32
(small and squeaky). Override with a cast file:

```json
{ "keeper": {"voice": "af_heart"}, "pip": {"voice": "am_puck", "pitch": 1.32, "speed": 1.05} }
```

The default rotation now covers twelve voices: the original six plus `af_bella`, `bf_isabella`,
`bm_george`, `bm_daniel`, `af_sarah`, and `am_eric`. Other installed Kokoro voices can be named in
the cast file. Useful voices: `af_heart`, `af_bella`, `af_nova`, `af_sarah` (American female);
`am_michael`, `am_fenrir`, `am_puck`, `am_eric` (American male); `bf_emma`, `bf_isabella`,
`bm_george`, `bm_daniel` (British). `pitch` above 1
makes a smaller character; keep it at or below 1.4 or words smear. `speed` 0.9–1.1.

### Your own voice with VoiceStudio

An optional running [VoiceStudio](https://github.com/debpalash/VoiceStudio) app can voice selected
characters from a saved local profile. Other characters stay on Kokoro; if every character uses
VoiceStudio, Kokoro is not loaded.

```json
{
  "keeper": {"engine": "voicestudio", "voice": "demo0001", "url": "http://localhost:3900"},
  "pip": {"voice": "am_puck", "pitch": 1.32}
}
```

`voice` is the profile's `voice_id` from `GET /v1/audio/voices`; `model` defaults to `tts-1`, and
`speed`/`pitch` still apply. Set `VOICESTUDIO_API_KEY` in the environment if the local server requires
one. Only loopback HTTP URLs are accepted, preserving script mode's local-only privacy guarantee.
The app is AGPL-3.0; model weights and generated output have separate licences. Its default OmniVoice
weights are non-commercial, so check the selected model in VoiceStudio's Model Manager before client
work. The OpenAI-style speech path exists in other servers, but health and voice-list behavior differ;
this engine is intentionally tested and named for VoiceStudio rather than claiming generic support.

Clone only your own voice or one whose owner explicitly permitted this use. Never clone a voice to
impersonate, deceive, defraud, or imply endorsement. Tell the viewer that the narration is synthesized
and identify VoiceStudio in the delivery report.

You cannot hear the voices. After `speak.py`, tell the user which voice and engine each character got
and ask them to listen to `voice.wav` before you build the shots. Swapping a voice then costs one re-run.

## Cutting to speech

Every line has exact times in `speech.json`, and the template reads them: `line("pip", 0)` is Pip's
first line, `{s, e, text}`. Cut shots and time bubbles from those instead of typing numbers, so a
re-voiced script re-times itself. `words.json` from `speak.py` holds the script's words aligned to
the voiced audio; a line it could not align keeps estimated times and is named in its output.
