#!/usr/bin/env python3
"""Refresh models.lock.json from reviewed upstream model revisions."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import urllib.parse
import urllib.request
import zipfile

from model_assets import DEEPFILTER_NAME, WHISPER_ALIASES

USER_AGENT = "shenghua-model-lock/1"
DEEPFILTER_URL = "https://raw.githubusercontent.com/Rikorose/DeepFilterNet/v0.5.6/models/DeepFilterNet3.zip"


def fetch(url):
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=120) as response:
        return response.read()


def fetch_json(url):
    return json.loads(fetch(url))


def whisper_repository(repo):
    encoded_repo = urllib.parse.quote(repo, safe="/")
    metadata = fetch_json(f"https://huggingface.co/api/models/{encoded_repo}")
    revision = metadata["sha"]
    encoded_revision = urllib.parse.quote(revision, safe="")
    entries = fetch_json(f"https://huggingface.co/api/models/{encoded_repo}/tree/{encoded_revision}?recursive=true&expand=true")
    selected = {}
    for entry in entries:
        name = entry["path"]
        if entry["type"] != "file" or not (
            name in {"config.json", "preprocessor_config.json", "model.bin", "tokenizer.json"}
            or name.startswith("vocabulary.")
        ):
            continue
        if entry.get("lfs"):
            sha256 = entry["lfs"]["oid"]
        else:
            if entry["size"] > 10 * 1024 * 1024:
                raise RuntimeError(f"large non-LFS file needs an explicit digest: {repo}/{name}")
            url = f"https://huggingface.co/{encoded_repo}/resolve/{encoded_revision}/{urllib.parse.quote(name)}"
            sha256 = hashlib.sha256(fetch(url)).hexdigest()
        selected[name] = {"sha256": sha256, "size": entry["size"]}
    if "model.bin" not in selected or "config.json" not in selected:
        raise RuntimeError(f"incomplete Whisper repository: {repo}")
    return repo, {"revision": revision, "files": dict(sorted(selected.items()))}


def deepfilter():
    data = fetch(DEEPFILTER_URL)
    files = {}
    with zipfile.ZipFile(io.BytesIO(data)) as bundle:
        for member in bundle.infolist():
            path = PurePosixPath(member.filename)
            if member.is_dir():
                continue
            if path.is_absolute() or ".." in path.parts or not path.parts or path.parts[0] != DEEPFILTER_NAME:
                raise RuntimeError(f"unsafe DeepFilterNet archive path: {member.filename}")
            relative = str(PurePosixPath(*path.parts[1:]))
            files[relative] = {"sha256": hashlib.sha256(bundle.read(member)).hexdigest(), "size": member.file_size}
    return {
        "version": "0.5.6",
        "url": DEEPFILTER_URL,
        "archive": f"{DEEPFILTER_NAME}.zip",
        "sha256": hashlib.sha256(data).hexdigest(),
        "files": dict(sorted(files.items())),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path(__file__).with_name("models.lock.json"))
    args = parser.parse_args()
    repositories = sorted(set(WHISPER_ALIASES.values()))
    with ThreadPoolExecutor(max_workers=6) as pool:
        whisper = dict(pool.map(whisper_repository, repositories))
    lock = {"version": 1, "whisper": whisper, "deepfilter": deepfilter()}
    args.output.write_text(json.dumps(lock, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"locked {len(whisper)} Whisper repositories and DeepFilterNet3 → {args.output}")
    print("Next: review the immutable revisions and digests, run the tests, then commit the intentional lock update")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
