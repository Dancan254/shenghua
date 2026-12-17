#!/usr/bin/env python3
"""Download or reuse immutable, digest-verified Whisper and DeepFilterNet models."""

import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import shutil
import sys
import tempfile
import urllib.error
import urllib.request
import zipfile

LOCK_PATH = Path(__file__).with_name("models.lock.json")
WHISPER_ALIASES = {
    "tiny.en": "Systran/faster-whisper-tiny.en",
    "tiny": "Systran/faster-whisper-tiny",
    "base.en": "Systran/faster-whisper-base.en",
    "base": "Systran/faster-whisper-base",
    "small.en": "Systran/faster-whisper-small.en",
    "small": "Systran/faster-whisper-small",
    "medium.en": "Systran/faster-whisper-medium.en",
    "medium": "Systran/faster-whisper-medium",
    "large-v1": "Systran/faster-whisper-large-v1",
    "large-v2": "Systran/faster-whisper-large-v2",
    "large-v3": "Systran/faster-whisper-large-v3",
    "large": "Systran/faster-whisper-large-v3",
    "distil-large-v2": "Systran/faster-distil-whisper-large-v2",
    "distil-medium.en": "Systran/faster-distil-whisper-medium.en",
    "distil-small.en": "Systran/faster-distil-whisper-small.en",
    "distil-large-v3": "Systran/faster-distil-whisper-large-v3",
    "distil-large-v3.5": "distil-whisper/distil-large-v3.5-ct2",
    "large-v3-turbo": "mobiuslabsgmbh/faster-whisper-large-v3-turbo",
    "turbo": "mobiuslabsgmbh/faster-whisper-large-v3-turbo",
}
DEEPFILTER_NAME = "DeepFilterNet3"


class ModelError(RuntimeError):
    pass


def digest(path):
    value = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            value.update(block)
    return value.hexdigest()


def load_lock(path=LOCK_PATH):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise ModelError(f"cannot read model lock {path}: {error}\nNext: restore models.lock.json from git") from error


def verify_files(root, files, allow_missing=False):
    missing = []
    for name, expected in files.items():
        path = root / name
        if not path.is_file() or path.stat().st_size == 0:
            missing.append(name)
            continue
        actual = digest(path)
        if actual != expected["sha256"]:
            raise ModelError(
                f"sha256 mismatch for cached model file {path}\n"
                f"Next: remove the corrupt file with `rm {path}` and re-run setup.sh"
            )
    if missing and not allow_missing:
        raise ModelError(
            f"model is incomplete in {root}: missing {', '.join(missing)}\n"
            "Next: re-run setup.sh to download the locked files"
        )
    return missing


def prepare_whisper(name, lock_path=LOCK_PATH):
    local = Path(name).expanduser()
    if local.is_dir():
        return str(local)
    lock = load_lock(lock_path)
    repo = WHISPER_ALIASES.get(name, name if name in lock["whisper"] else None)
    if repo not in lock["whisper"]:
        raise ModelError(
            f"Whisper model '{name}' has no committed digest lock\n"
            "Next: choose a model listed in models.lock.json, or pass a local CTranslate2 folder"
        )
    spec = lock["whisper"][repo]
    try:
        from faster_whisper import download_model
    except ImportError as error:
        raise ModelError("faster-whisper is not installed\nNext: run setup.sh") from error
    try:
        cached = Path(download_model(repo, revision=spec["revision"], local_files_only=True))
    except Exception:
        cached = None
    if cached is not None and not verify_files(cached, spec["files"], allow_missing=True):
        return str(cached)
    try:
        downloaded = Path(download_model(repo, revision=spec["revision"]))
    except Exception as error:
        raise ModelError(
            f"could not fetch locked Whisper model {repo}@{spec['revision']}: {error}\n"
            "Next: check the connection, then re-run setup.sh"
        ) from error
    verify_files(downloaded, spec["files"])
    return str(downloaded)


def download_archive(url, destination, expected):
    if destination.is_file():
        if digest(destination) == expected:
            return
        raise ModelError(
            f"sha256 mismatch for cached model archive {destination}\n"
            f"Next: remove the corrupt file with `rm {destination}` and re-run setup.sh --enhance"
        )
    destination.parent.mkdir(parents=True, exist_ok=True)
    part = destination.with_name(destination.name + ".part")
    try:
        with urllib.request.urlopen(url, timeout=120) as response, part.open("wb") as output:
            shutil.copyfileobj(response, output)
        if digest(part) != expected:
            raise ModelError(
                f"downloaded sha256 mismatch for {url}\n"
                "Next: check the network and models.lock.json, then re-run setup.sh --enhance"
            )
        os.replace(part, destination)
    except (OSError, urllib.error.URLError) as error:
        raise ModelError(f"could not download {url}: {error}\nNext: check the connection, then re-run setup.sh --enhance") from error
    finally:
        part.unlink(missing_ok=True)


def deepfilter_path(cache, lock_path=LOCK_PATH, download=True):
    lock = load_lock(lock_path)["deepfilter"]
    root = Path(cache).expanduser()
    model_dir = root / DEEPFILTER_NAME
    if not verify_files(model_dir, lock["files"], allow_missing=True):
        return str(model_dir)
    if not download:
        raise ModelError(
            f"DeepFilterNet model is incomplete in {model_dir}\n"
            "Next: run setup.sh --enhance to install the locked model"
        )
    archive = root / lock["archive"]
    download_archive(lock["url"], archive, lock["sha256"])
    with tempfile.TemporaryDirectory(dir=root, prefix=".deepfilter.") as temporary:
        try:
            with zipfile.ZipFile(archive) as bundle:
                for member in bundle.infolist():
                    path = PurePosixPath(member.filename)
                    if path.is_absolute() or ".." in path.parts or not path.parts or path.parts[0] != DEEPFILTER_NAME:
                        raise ModelError(f"unsafe path in DeepFilterNet archive: {member.filename}")
                    if member.is_dir():
                        continue
                    target = Path(temporary) / Path(*path.parts)
                    target.parent.mkdir(parents=True, exist_ok=True)
                    with bundle.open(member) as source, target.open("wb") as output:
                        shutil.copyfileobj(source, output)
        except (OSError, zipfile.BadZipFile) as error:
            raise ModelError(f"cannot extract {archive}: {error}\nNext: remove the archive and re-run setup.sh --enhance") from error
        extracted = Path(temporary) / DEEPFILTER_NAME
        verify_files(extracted, lock["files"])
        if model_dir.exists():
            shutil.rmtree(model_dir)
        os.replace(extracted, model_dir)
    return str(model_dir)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="group", required=True)
    whisper = subparsers.add_parser("whisper")
    whisper.add_argument("model")
    deepfilter = subparsers.add_parser("deepfilter")
    deepfilter.add_argument("cache", type=Path)
    parser.add_argument("--lock", type=Path, default=LOCK_PATH)
    args = parser.parse_args()
    try:
        if args.group == "whisper":
            path = prepare_whisper(args.model, args.lock)
            if Path(args.model).expanduser().is_dir():
                print(f"local model · {path} · used as-is, no download")
                print("Next: continue the local pipeline")
                return 0
        else:
            path = deepfilter_path(args.cache, args.lock)
    except ModelError as error:
        print(error, file=sys.stderr)
        return 1
    print(f"model verified · {args.group} · {path}")
    print("Next: continue the local pipeline")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
