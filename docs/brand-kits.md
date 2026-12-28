[← Back to the README](../README.md)

# Brand kits

Every video wears a **brand kit**: a folder with a `brand.json` and the fonts and logos it names. The
first time you use the skill, the agent asks for your name and handle, your colours (a named look or your
own), your fonts and where videos should go, then writes your kit to
`~/.config/shenghua/kits/<name>/`. Every question has a default, so "just use the defaults" is a
valid answer. Keep as many kits as you work with: `brand_kit.py list` shows them all with the default
marked, `brand_kit.py default <name>` sets it, and naming one in the prompt ("in the Acme kit") picks it
for that video — with several kits and none named, the agent asks before rendering.

```
acme-kit/
  brand.json
  fonts/       AcmeSans.woff2            (or Google Fonts names in brand.json)
  logos/       mark.svg, wordmark-white.svg, wordmark.svg
```

```json
{
  "version": 2,
  "name": "Acme",
  "handle": "acme.com",
  "colors": { "primary": "#e50914", "secondary": "#ff8a00", "bg": "#0a0a0a", "text": "#f2f2f2" },
  "fonts": { "display": { "file": "fonts/AcmeSans.woff2" }, "mono": { "google": "JetBrains Mono" } },
  "logos": { "mark": "logos/mark.svg", "wordmark": { "onDark": "logos/wordmark-white.svg", "onLight": "logos/wordmark.svg" } },
  "background": { "style": "glow" }
}
```

Only `primary`, `bg` and a display font are required. Everything else is derived and checked: panel and
border shades, a readable text shade of the brand colour, caption contrast against WCAG AA, and a light
(or dark) canvas for themes designed for the other one. Before the first render the agent shows a
**brand board**, one image of the kit inside the chosen theme, so a wrong colour costs seconds, not a
render. Fonts can be any Google Font or the brand's own files; logos come from the brand, never from a
web search. [`examples/kits/`](../skills/shenghua/examples/kits/) has two fictional kits to copy.

Create one yourself:

```bash
# Adjust the path if you installed the skill as a plugin or copied it elsewhere
python3 ~/.claude/skills/shenghua/scripts/init_kit.py --name "Your Name" --handle @yourhandle --preset carbon-cyan
```

**Upgrading from 2.0:** brand files changed format in 2.1. Convert yours once; the original is kept as
`brand.v1.json`:

```bash
python3 ~/.claude/skills/shenghua/scripts/init_kit.py --from ~/.config/shenghua/brand.json
```

## Editing for a company

Each client gets their own kit folder, and kits install side by side, so their fonts never mix. A
prompt that gets the best result:

```text
Use the shenghua skill to edit this video.

Video:        ~/Projects/acme/keynote-take3.mp4
Brand kit:    acme   (a kit name from brand_kit.py list, or a folder: ~/Projects/acme/brand-kit/)
Script:       ~/Projects/acme/script.md    (spelling reference for names and terms)
Company:      Acme. We are the client; these brand assets are approved for this video
Audience:     developers on YouTube; landscape
Tone:         confident and calm, not hype
Must show:    the 3 product names, the 40% latency stat, our logo on the end card
Avoid:        competitor logos, red except for errors
Deliver:      brand board first, then the shot list, then a draft, then the final
```

For a green-screen talk, a talk without one, or a voice note, the [workflow guide](workflow.md#6-edit-the-video)
has a prompt for each.

The default type is **Archivo** (expanded black for headlines, condensed for captions) with
**Geist Mono** for code.

