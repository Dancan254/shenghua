# Declarative shot plans

Use `shots.json` when a composition can be built from standard scene blocks. It is an optional plan, not another renderer: the compiler writes the same markup and paused GSAP timeline as hand authoring, and the composition still exposes `window.renderAt(t)`.

## Fill

```bash
python3 scripts/fill_template.py work 6 --brand examples/kits/northwind --shots examples/declarative/shots.json
node scripts/render.js check work/index.html
```

`--shots` copies an external plan to `<work>/shots.json`. Once that file exists, later fills compile it automatically. Remove it or move it aside to return to hand-authored marker regions. `--force` still replaces a hand-authored composition when no plan is present.

Validate without changing a composition:

```bash
python3 scripts/shots.py validate work/shots.json --work work --duration 6
```

Every shot has a stable `id`, numeric `in`/`out`, and a `block`. Optional fields are `text`, `enter`, `layout`, `captions` (`on`/`off`), `params`, `assets`, and `sound`. `sound` entries use the normal cue objects, for example `{"type":"hit","t":0.4,"power":0.8}`. Times must be ordered, non-overlapping, inside the composition, and cues must belong to their shot.

The version-1 catalogue is `slam`, `highlight-box`, `counter`, `terminal`, `quote`, `photo`, `clip`, `broll`, `face`, `lower-third`, `outro`, `host`, `doc-card`, `pill`, and `lane`. See `scripts/shots.schema.json` and the worked `examples/declarative/shots.json`.

- `slam`/`outro`: `params.at`, `power`, `style`.
- `highlight-box`: `params.at`, `style`.
- `counter`: `params.from`, `to`, `separator`, `style`.
- `terminal`: `params.lines` (`t`, `e`, `html`) and `style`.
- `quote`: `params.cite`, `style`; `lower-third`: `params.role`, `style`.
- `photo`: `params.src`, `direction`, `style`. The source is relative to the work directory.
- `clip`/`broll`: `params.name`; frames must cover the shot exactly. `face` checks the same edit-frame contract.
- `host`: `params.kind`, `who`, `style`; `doc-card`: `params.name`, `style`.
- `pill`/`lane`: `params.items`, `gap`, `style`; without `items`, comma-separated `text` supplies them.

Validation reports the shot and field. Photo paths, declared assets, excerpts, presenter layouts, and clip/face frame ranges are checked before a render.

## Custom scenes

Set `block` to `raw` and provide `markup` and `timeline` strings. Raw scenes have complete HTML/GSAP control; call `shot(id, in, out, enter)` in the timeline so checks know the shot window. Keep all normal deterministic-render, brand-colour, media-range, and sound-cue invariants.
