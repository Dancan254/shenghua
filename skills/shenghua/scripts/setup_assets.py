#!/usr/bin/env python3
"""Install and verify the exact assets recorded in assets.lock.json."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import sys
import tempfile
import urllib.error
import urllib.request

USER_AGENT = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/120 Safari/537.36"


class AssetError(RuntimeError):
    pass


def digest(path):
    value = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            value.update(block)
    return value.hexdigest()


def verify(path, expected):
    if not path.is_file() or path.stat().st_size == 0:
        return False
    if digest(path) != expected:
        raise AssetError(
            f"sha256 mismatch for {path}\n"
            f"Next: remove the corrupt file with `rm {path}` and re-run setup.sh"
        )
    return True


def require(path, expected):
    if not verify(path, expected):
        raise AssetError(f"missing {path}\nNext: re-run setup.sh to install the locked asset")


def fetch(url, path, expected):
    if verify(path, expected):
        return False
    path.parent.mkdir(parents=True, exist_ok=True)
    part = path.with_name(path.name + ".part")
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(request, timeout=120) as response, part.open("wb") as output:
            while block := response.read(1024 * 1024):
                output.write(block)
        if digest(part) != expected:
            part.unlink(missing_ok=True)
            raise AssetError(
                f"downloaded sha256 mismatch for {url}\n"
                "Next: check the network and assets.lock.json, then re-run setup.sh"
            )
        os.replace(part, path)
        return True
    except AssetError:
        raise
    except (OSError, urllib.error.URLError) as error:
        part.unlink(missing_ok=True)
        raise AssetError(f"could not download {url}: {error}\nNext: check the connection, then re-run setup.sh") from error


def load_lock(path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise AssetError(f"cannot read asset lock {path}: {error}\nNext: restore assets.lock.json from git") from error


def install_group(lock, name, destination, check=False):
    group = lock[name]
    for filename, source in group["files"].items():
        path = destination / filename
        if check:
            require(path, source["sha256"])
        else:
            fetch(source["url"], path, source["sha256"])


def install_fonts(lock, destination, request_url, check=False):
    fonts = lock["fonts"]
    if request_url != fonts["request"]:
        raise AssetError(
            "theme font request differs from assets.lock.json\n"
            "Next: review and update assets.lock.json with hashes for the new catalogue fonts"
        )
    destination.mkdir(parents=True, exist_ok=True)
    css_path = destination / "fonts.css"
    url_path = destination / "fonts.url"
    if check:
        for filename, source in fonts["files"].items():
            require(destination / filename, source["sha256"])
        require(css_path, fonts["local_css_sha256"])
        return
    if css_path.is_file() and url_path.is_file() and url_path.read_text(encoding="utf-8").strip() == request_url:
        for filename, source in fonts["files"].items():
            require(destination / filename, source["sha256"])
        require(css_path, fonts["local_css_sha256"])
        return
    request = urllib.request.Request(request_url, headers={"User-Agent": USER_AGENT})
    try:
        css_bytes = urllib.request.urlopen(request, timeout=60).read()
    except (OSError, urllib.error.URLError) as error:
        if css_path.is_file():
            css_bytes = css_path.read_bytes()
            for filename, source in fonts["files"].items():
                css_bytes = css_bytes.replace(source["url"].encode(), filename.encode())
        else:
            raise AssetError(f"could not download theme font CSS: {error}\nNext: check the connection, then re-run setup.sh") from error
    if digest_bytes(css_bytes) != fonts["css_sha256"] and b"https://fonts.gstatic.com" in css_bytes:
        raise AssetError(
            "theme font CSS differs from assets.lock.json\n"
            "Next: review and update assets.lock.json with the new font URLs and hashes"
        )
    css = css_bytes.decode("utf-8")
    urls = sorted(set(re.findall(r"https://fonts\.gstatic\.com[^)]*", css)))
    locked_urls = {source["url"] for source in fonts["files"].values()}
    if set(urls) != locked_urls:
        raise AssetError("theme font URLs differ from assets.lock.json\nNext: review and update assets.lock.json")
    for filename, source in fonts["files"].items():
        fetch(source["url"], destination / filename, source["sha256"])
        css = css.replace(source["url"], filename)
    for path in destination.glob("*.woff2"):
        if path.name not in fonts["files"]:
            path.unlink()
    write_atomic(css_path, css.encode("utf-8"))
    write_atomic(destination / "fonts.url", (request_url + "\n").encode("utf-8"))


def digest_bytes(data):
    return hashlib.sha256(data).hexdigest()


def write_atomic(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, prefix=path.name + ".", delete=False) as handle:
        temporary = Path(handle.name)
        handle.write(data)
    os.replace(temporary, path)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("group", choices=("gsap", "fonts", "kokoro", "yunet"))
    parser.add_argument("destination", type=Path)
    parser.add_argument("request", nargs="?", help="the locked Google Fonts request")
    parser.add_argument("--lock", type=Path, default=Path(__file__).with_name("assets.lock.json"))
    parser.add_argument("--check", action="store_true", help="verify existing files without downloading")
    args = parser.parse_args()
    try:
        lock = load_lock(args.lock)
        if args.group == "gsap":
            source = lock["gsap"]
            path = args.destination / "gsap.min.js"
            if args.check:
                require(path, source["sha256"])
            else:
                fetch(source["url"], path, source["sha256"])
        elif args.group == "fonts":
            if not args.request:
                parser.error("fonts requires the catalogue request URL")
            install_fonts(lock, args.destination, args.request, args.check)
        else:
            install_group(lock, args.group, args.destination, args.check)
    except AssetError as error:
        print(error, file=sys.stderr)
        return 1
    print(f"assets verified · {args.group} · {args.destination}")
    print("Next: continue setup.sh")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
