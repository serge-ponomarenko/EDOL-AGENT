"""Download the pinned public SDK into a local cache; never accept unchecked bytes."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import tempfile
import urllib.error
import urllib.request
from urllib.parse import urlsplit

PROJECT = Path(__file__).resolve().parents[1]
MANIFEST = json.loads((PROJECT / "sdk.lock.json").read_text(encoding="utf-8"))
SDK_SHA256 = MANIFEST["sha256"]


def digest(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def verified(path):
    return path.is_file() and not path.is_symlink() and path.stat().st_size == MANIFEST["size"] and digest(path) == SDK_SHA256


def ensure_sdk(override=None, cache=None, offline=False):
    if override is not None:
        candidate = Path(override).resolve()
        if not verified(candidate):
            raise RuntimeError("Explicit SDK file has the wrong size or SHA-256")
        return candidate
    directory = Path(cache) if cache is not None else PROJECT / ".pio" / "sdk"
    directory = directory.absolute()
    if directory.resolve() != directory:
        raise RuntimeError("SDK cache must not traverse symlinks")
    directory.mkdir(parents=True, exist_ok=True)
    target = directory / MANIFEST["filename"]
    if verified(target):
        return target
    if target.is_symlink():
        raise RuntimeError("SDK cache entry must not be a symlink")
    if offline:
        raise RuntimeError("Verified SDK is not cached; run once online or provide --sdk")
    url = MANIFEST["url"]
    if urlsplit(url).scheme != "https":
        raise RuntimeError("SDK download requires HTTPS")
    descriptor, name = tempfile.mkstemp(prefix=".sdk-", suffix=".download", dir=directory)
    temporary = Path(name)
    try:
        request = urllib.request.Request(url, headers={"User-Agent": "EDOL-Agent-SDK/1"})
        try:
            with os.fdopen(descriptor, "wb") as output, urllib.request.urlopen(request, timeout=30) as response:
                if urlsplit(response.geturl()).scheme != "https":
                    raise RuntimeError("SDK redirect downgraded HTTPS")
                received = 0
                while chunk := response.read(1024 * 1024):
                    received += len(chunk)
                    if received > MANIFEST["size"]:
                        raise RuntimeError("SDK download exceeds the pinned size")
                    output.write(chunk)
                output.flush()
                os.fsync(output.fileno())
        except (urllib.error.URLError, TimeoutError) as error:
            raise RuntimeError("SDK download failed; check access to the versioned GitHub release") from error
        if not verified(temporary):
            raise RuntimeError("Downloaded SDK size/SHA-256 mismatch; cached SDK was not replaced")
        os.replace(temporary, target)
    finally:
        temporary.unlink(missing_ok=True)
    return target


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sdk", type=Path, help="Optional already downloaded SDK; still verified")
    parser.add_argument("--offline", action="store_true")
    args = parser.parse_args()
    print(ensure_sdk(args.sdk, offline=args.offline))


if __name__ == "__main__":
    try:
        main()
    except (OSError, RuntimeError) as error:
        raise SystemExit(str(error)) from None
