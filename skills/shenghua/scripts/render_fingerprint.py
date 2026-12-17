#!/usr/bin/env python3
"""Hash every visual input that can affect a chunked render."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import sys

GENERATED_DIRS = {"chunks", "frames", "stills", "delivery", "__pycache__"}
AUDIO_SUFFIXES = {".aac", ".flac", ".m4a", ".mp3", ".ogg", ".wav"}
GENERATED_FILES = {"contact.jpg", "verify.jpg", "cues.json", "mix.json"}


def files_under(root, excluded):
    if root.is_file():
        if root not in excluded:
            yield root
        return
    seen = set()
    for directory, dirnames, filenames in os.walk(root, followlinks=True):
        current = Path(directory)
        try:
            resolved = current.resolve()
        except OSError:
            continue
        if resolved in seen:
            dirnames[:] = []
            continue
        seen.add(resolved)
        relative = current.relative_to(root)
        dirnames[:] = sorted(
            name for name in dirnames
            if name not in GENERATED_DIRS and name != ".cache" and not (not relative.parts and name == ".git")
        )
        for name in sorted(filenames):
            path = current / name
            if path in excluded or path.suffix.lower() in AUDIO_SUFFIXES:
                continue
            if not relative.parts and (name in GENERATED_FILES or name.endswith((".log", ".part"))):
                continue
            if path.is_file():
                yield path


def fingerprint(html, work, out, scripts, settings):
    html, work, out, scripts = html.resolve(), work.resolve(), out.resolve(), scripts.resolve()
    excluded = {out, (work / "out.mp4").resolve(), (work / "chunked.mp4").resolve()}
    files = {html.resolve()}
    files.update(files_under(work, excluded))
    for name in ("render.js", "render-frames.sh"):
        files.update(files_under(scripts / name, excluded))
    value = hashlib.sha256()
    value.update(json.dumps(settings, sort_keys=True, separators=(",", ":")).encode())
    value.update(b"\0")
    for path in sorted(files, key=lambda item: str(item)):
        try:
            relative = str(path.relative_to(work.resolve())) if path.is_relative_to(work.resolve()) else str(path)
            stat = path.stat()
            value.update(relative.encode())
            value.update(b"\0")
            value.update(str(stat.st_size).encode())
            value.update(b"\0")
            with path.open("rb") as handle:
                for block in iter(lambda: handle.read(1024 * 1024), b""):
                    value.update(block)
            value.update(b"\0")
        except OSError as error:
            raise RuntimeError(f"cannot fingerprint {path}: {error}") from error
    return value.hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("html", type=Path)
    parser.add_argument("work", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("scripts", type=Path)
    parser.add_argument("settings", type=json.loads)
    args = parser.parse_args()
    try:
        print(fingerprint(args.html, args.work, args.out, args.scripts, args.settings))
    except (RuntimeError, ValueError) as error:
        print(f"render fingerprint failed: {error}", file=sys.stderr)
        print("Next: restore the missing visual input, then re-run render-chunks.sh", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
