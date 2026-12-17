#!/usr/bin/env python3
"""Validate a versioned shots.json plan and compile it into the standard composition."""

import argparse
import html
import json
import math
from pathlib import Path
import re
import sys

from brand_kit import CUE_TYPES

ENTRIES = {"whip", "whipUp", "zoom", "fade", "soft", "slide", "wipe", "iris", "flash", "glitch", "bounce", "flip", "roll", "cut"}
LAYOUTS = {"auto", "full", "split-left", "split", "split-right", "close", "pip-br", "pip-bl", "pip-tr", "pip-tl", "cut"}
TEXT_BLOCKS = {"slam", "highlight-box", "counter", "terminal", "quote", "photo", "clip", "broll", "face", "lower-third", "outro", "host", "doc-card", "pill", "lane", "raw"}
MEDIA_BLOCKS = {"clip", "broll"}
ID = re.compile(r"^[A-Za-z][A-Za-z0-9_-]*$")
NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]*$")


class ShotError(ValueError):
    pass


def problem(index, shot, field, message):
    label = f"shot {index + 1}"
    if isinstance(shot, dict) and shot.get("id"):
        label += f" ({shot['id']})"
    raise ShotError(f"{label} field '{field}': {message}")


def number(value, index, shot, field):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        problem(index, shot, field, "must be a finite number")
    return float(value)


def local_path(work, value, index, shot, field="media"):
    if not isinstance(value, str) or not value or Path(value).is_absolute() or ".." in Path(value).parts:
        problem(index, shot, field, "must be a relative path inside the work directory")
    path = work / value
    if not path.is_file():
        problem(index, shot, field, f"required asset is missing: {value}; Next: add the file or fetch it with find_media.py")
    return path


def check_frames(work, folder, start, end, extension, index, shot, fix):
    directory = work / folder
    first, last = math.floor(start * 30), math.ceil(end * 30)
    missing = [frame for frame in range(first, last) if not (directory / f"f{frame:05d}.{extension}").is_file()]
    if missing:
        problem(index, shot, "media", f"{folder} lacks edit frame {missing[0]}; Next: {fix}")


def validate(plan, work=None, duration=None):
    if not isinstance(plan, dict) or plan.get("version") != 1:
        raise ShotError("plan field 'version': must be 1; Next: use the shots.schema.json version-1 format")
    shots = plan.get("shots")
    if not isinstance(shots, list) or not shots:
        raise ShotError("plan field 'shots': must be a non-empty array; Next: add at least one shot")
    seen, previous_end = set(), 0.0
    for index, shot in enumerate(shots):
        if not isinstance(shot, dict):
            problem(index, shot, "shot", "must be an object")
        identifier = shot.get("id")
        if not isinstance(identifier, str) or not ID.fullmatch(identifier):
            problem(index, shot, "id", "must match [A-Za-z][A-Za-z0-9_-]*")
        if identifier in seen:
            problem(index, shot, "id", "must be unique")
        seen.add(identifier)
        block = shot.get("block")
        if block not in TEXT_BLOCKS:
            problem(index, shot, "block", f"must be one of {', '.join(sorted(TEXT_BLOCKS))}; use raw for a custom scene")
        start = number(shot.get("in"), index, shot, "in")
        end = number(shot.get("out"), index, shot, "out")
        if start < 0 or end <= start:
            problem(index, shot, "out", "must be greater than in, and in must be at least 0")
        if start < previous_end:
            problem(index, shot, "in", f"overlaps the previous shot ending at {previous_end:g}")
        if duration is not None and end > duration + 0.0001:
            problem(index, shot, "out", f"exceeds the composition duration {duration:g}; Next: shorten it or change the fill duration")
        previous_end = end
        if shot.get("enter") is not None and shot["enter"] not in ENTRIES:
            problem(index, shot, "enter", f"must be one of {', '.join(sorted(ENTRIES))}")
        if shot.get("layout") is not None and shot["layout"] not in LAYOUTS:
            problem(index, shot, "layout", f"must be one of {', '.join(sorted(LAYOUTS))}")
        if shot.get("captions", "on") not in {"on", "off"}:
            problem(index, shot, "captions", "must be 'on' or 'off'")
        params = shot.get("params", {})
        if not isinstance(params, dict):
            problem(index, shot, "params", "must be an object")
        if "at" in params:
            at = number(params["at"], index, shot, "params.at")
            if at < start or at >= end:
                problem(index, shot, "params.at", "must be inside the shot range")
        if block == "counter":
            number(params.get("from", 0), index, shot, "params.from")
            number(params.get("to"), index, shot, "params.to")
        if block == "terminal":
            terminal_lines = params.get("lines", [{"t": start, "e": end, "html": shot.get("text", "")}])
            if not isinstance(terminal_lines, list) or not terminal_lines:
                problem(index, shot, "params.lines", "must be a non-empty array")
            for terminal_line in terminal_lines:
                if not isinstance(terminal_line, dict) or not isinstance(terminal_line.get("html"), str):
                    problem(index, shot, "params.lines", "each line needs an html string")
                line_start = number(terminal_line.get("t"), index, shot, "params.lines.t")
                line_end = number(terminal_line.get("e"), index, shot, "params.lines.e")
                if line_start < start or line_end < line_start or line_end > end:
                    problem(index, shot, "params.lines", "line times must be ordered inside the shot range")
        if block != "raw" and not isinstance(shot.get("text", ""), str):
            problem(index, shot, "text", "must be a string")
        if block in {"slam", "highlight-box", "quote", "lower-third", "outro", "pill", "lane"} and not shot.get("text"):
            problem(index, shot, "text", "is required for this block")
        if block == "raw" and (not isinstance(shot.get("markup"), str) or not isinstance(shot.get("timeline"), str)):
            problem(index, shot, "raw", "requires string markup and timeline fields; call shot() in the timeline")
        if block in MEDIA_BLOCKS and not NAME.fullmatch(str(params.get("name", ""))):
            problem(index, shot, "params.name", "must name an extracted clips/<name> directory")
        if block == "doc-card" and not NAME.fullmatch(str(params.get("name", ""))):
            problem(index, shot, "params.name", "must name a captured excerpt")
        for cue in shot.get("sound", []):
            if not isinstance(cue, dict) or cue.get("type") not in CUE_TYPES:
                problem(index, shot, "sound", f"cue type must be one of {', '.join(CUE_TYPES)}")
            cue_time = number(cue.get("t"), index, shot, "sound.t")
            if cue_time < start or cue_time >= end:
                problem(index, shot, "sound.t", "must be inside the shot range")
        if work is not None:
            work = Path(work)
            for asset in shot.get("assets", []):
                local_path(work, asset, index, shot, "assets")
            if block == "photo":
                local_path(work, params.get("src"), index, shot, "params.src")
            if block in MEDIA_BLOCKS:
                check_frames(work, f"clips/{params['name']}", start, end, "jpg", index, shot,
                             f"run extract_clip.sh for {params['name']} at {start:g} {end:g}")
            if block == "face":
                check_frames(work, "face", start, end, "jpg", index, shot, "run extract_face.sh for this edit range")
            if block == "doc-card":
                local_path(work, f"excerpts/{params['name']}.png", index, shot, "params.name")
            if shot.get("layout") and shot["layout"] != "cut":
                check_frames(work, "presenter", start, end, "webp", index, shot, "run key_greenscreen.py first")
    return plan


def js(value):
    return json.dumps(value, ensure_ascii=False).replace("<", "\\u003c")


def compile_plan(plan):
    markup, timeline, nocap = [], [], []
    for shot_index, shot in enumerate(plan["shots"]):
        identifier, block = shot["id"], shot["block"]
        sid = "s_" + identifier
        start, end, params = shot["in"], shot["out"], shot.get("params", {})
        enter = shot.get("enter")
        enter_arg = "" if enter is None else ", " + js(enter)
        if shot.get("captions") == "off":
            nocap.append([start, end])
        for cue in shot.get("sound", []):
            timeline.append(f"SFX.push({js(cue)});")
        if shot.get("layout") == "cut":
            timeline.append(f"presenterOff({start:g});")
        elif shot.get("layout"):
            timeline.append(f"presenter({js(shot['layout'])},{start:g},{end:g});")
        if block == "raw":
            markup.append(shot["markup"])
            timeline.append(shot["timeline"])
            continue
        element = sid + "_text"
        text = html.escape(shot.get("text", ""))
        style = html.escape(str(params.get("style", "")), quote=True)
        lines = [f'shot("{sid}",{start:g},{end:g}{enter_arg});']
        if block == "face":
            markup.append(f'<section class="shot face" id="{sid}"><img alt=""></section>')
            timeline.append(f'faceCam("{sid}",{start:g},{end:g}{enter_arg});')
            continue
        if block in {"clip", "broll"}:
            markup.append(f'<section class="shot face" id="{sid}"><img alt=""></section>')
            timeline.extend([f'shot("{sid}",{start:g},{end:g}{enter_arg});',
                             f'{block}("#{sid}>img",{js(params["name"])},{start:g},{end:g});'])
            continue
        markup.append(f'<section class="shot" id="{sid}">')
        if block in {"slam", "outro"}:
            markup.append(f'<div class="cx xl" id="{element}" style="{style}">{text}</div>')
            lines.append(f'slam("#{element}",{number(params.get("at", start), shot_index, shot, "params.at"):g},{number(params.get("power", 1), shot_index, shot, "params.power"):g});')
        elif block == "highlight-box":
            markup.append(f'<div class="cx xl" id="{element}" style="{style}"><span class="hl"><i id="{element}_hl"></i>{text}</span></div>')
            at = number(params.get("at", start), shot_index, shot, "params.at")
            lines.extend([f'rise("#{element}",{start:g});',
                          f'tl.fromTo("#{element}_hl",{{scaleX:0}},{{scaleX:1,duration:.3,ease:EX}},{at:g}); hit({at:g},.6);'])
        elif block == "counter":
            start_number = number(params.get("from", 0), shot_index, shot, "params.from")
            end_number = number(params.get("to"), shot_index, shot, "params.to")
            markup.append(f'<div class="cx xl" id="{element}" style="{style}">{start_number:g}</div>')
            lines.append(f'counter("#{element}",{start_number:g},{end_number:g},{start:g},{end:g},{js(params.get("separator", False))});')
        elif block == "terminal":
            markup.append(f'<div class="term" style="{style}"><div class="bar"><i></i><i></i><i></i>&nbsp;terminal</div><pre id="{element}"></pre></div>')
            terminal_lines = params.get("lines", [{"t": start, "e": end, "html": text}])
            lines.append(f'terminal("#{element}",{js(terminal_lines)});')
        elif block == "quote":
            markup.append(f'<div class="quote" id="{element}" style="{style}"><q>{text}</q><cite>{html.escape(str(params.get("cite", "")))}</cite></div>')
            lines.append(f'rise("#{element}",{start:g},.5);')
        elif block == "photo":
            src = html.escape(params["src"], quote=True)
            markup.append(f'<div class="photo" style="inset:0"><img id="{element}" src="{src}" alt=""></div>')
            lines.append(f'kenBurns("#{element}",{start:g},{end:g},{js(params.get("direction", "in"))});')
        elif block == "lower-third":
            markup.append(f'<div class="lower" id="{element}" style="{style}"><div class="lower-name">{text}</div><div class="lower-role">{html.escape(str(params.get("role", "")))}</div></div>')
            lines.append(f'lowerThird("#{element}",{start:g},{end:g});')
        elif block == "host":
            markup.append(f'<div class="pip" id="{element}" style="{style}"></div><div class="say" id="{element}_bubble" style="visibility:hidden">{text}</div>')
            lines.append(f'host("#{element}",{js(params.get("kind", "drone"))},{js(params.get("who", "host"))});')
            if text:
                lines.append(f'bubble("#{element}_bubble",{start:g},{end:g});')
        elif block == "doc-card":
            markup.append(f'<div id="{element}" style="{style}"></div>')
            lines.append(f'docCard("#{element}",{js(params["name"])},{start:g},{end:g});')
        elif block in {"pill", "lane"}:
            items = params.get("items", [part.strip() for part in shot["text"].split(",")])
            pills = "".join(f'<span class="pill {block}-item">{html.escape(str(item))}</span>' for item in items)
            markup.append(f'<div class="cx" id="{element}" style="{style}">{pills}</div>')
            lines.append(f'stagger("#{element} .{block}-item",{start:g},{number(params.get("gap", .09), shot_index, shot, "params.gap"):g});')
        markup.append('</section>')
        timeline.extend(lines)
    return {"markup": "\n".join(markup), "timeline": "\n".join(timeline), "nocap": nocap}


def splice(index, compiled):
    result = index
    for pattern, body in (
        (r"<!-- BEGIN SHOTS -->.*?<!-- END SHOTS -->", "<!-- BEGIN SHOTS -->\n" + compiled["markup"] + "\n<!-- END SHOTS -->"),
        (r"// BEGIN TIMELINE.*?// END TIMELINE", "// BEGIN TIMELINE\n" + compiled["timeline"] + "\n// END TIMELINE"),
    ):
        result, count = re.subn(pattern, lambda _: body, result, count=1, flags=re.S)
        if count != 1:
            raise ShotError("composition lacks the BEGIN/END SHOTS or TIMELINE markers; Next: restore a fill_template.py composition")
    result, count = re.subn(r"^const NOCAP = .*$", "const NOCAP = " + js(compiled["nocap"]) + ";", result, count=1, flags=re.M)
    if count != 1:
        raise ShotError("composition lacks const NOCAP; Next: restore a fill_template.py composition")
    return result


def load(path):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise ShotError(f"cannot read shot plan {path}: {error}; Next: fix the JSON or restore shots.json") from error


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("validate", "compile"))
    parser.add_argument("plan", type=Path)
    parser.add_argument("index", type=Path, nargs="?")
    parser.add_argument("--work", type=Path)
    parser.add_argument("--duration", type=float)
    args = parser.parse_args()
    try:
        plan = validate(load(args.plan), args.work, args.duration)
        if args.command == "compile":
            if not args.index:
                parser.error("compile requires the composition index.html")
            args.index.write_text(splice(args.index.read_text(encoding="utf-8"), compile_plan(plan)), encoding="utf-8")
    except ShotError as error:
        print(error, file=sys.stderr)
        if "Next:" not in str(error):
            print("Next: fix the named shot field against shots.schema.json", file=sys.stderr)
        return 1
    print(f"shot plan {args.command}d · {len(plan['shots'])} shots")
    print("Next: render.js check the composition, then review its contact sheet")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
