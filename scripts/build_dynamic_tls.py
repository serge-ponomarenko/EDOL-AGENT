"""Build public Agent firmware with an automatically verified SDK in an isolated core."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import tempfile

from sdk_artifact import MANIFEST, SDK_SHA256, ensure_sdk
from firmware_version import provenance

PROJECT = Path(__file__).resolve().parents[1]
ENVIRONMENT = "lolin_d32_secure_dynamic_smoke"
DEPENDENCY_ENVIRONMENT = "lolin_d32_secure_smoke"


def overlay_sdk(archive, target):
    with tarfile.open(archive, "r:gz") as sdk:
        for member in sdk:
            path = Path(member.name)
            if path.is_absolute() or ".." in path.parts or not (member.isfile() or member.isdir()):
                raise RuntimeError("Unsafe SDK archive member")
            destination = target / path
            if member.isdir():
                destination.mkdir(parents=True, exist_ok=True)
            else:
                destination.parent.mkdir(parents=True, exist_ok=True)
                with sdk.extractfile(member) as src, destination.open("wb") as dst:
                    shutil.copyfileobj(src, dst)


def prepare_core(source, core):
    if source is None:
        return
    for name in ("platforms", "packages"):
        shutil.copytree(source.resolve() / name, core / name)


def check_framework(core):
    platform = json.loads((core / "platforms/espressif32/platform.json").read_text(encoding="utf-8"))
    framework = json.loads((core / "packages/framework-arduinoespressif32/package.json").read_text(encoding="utf-8"))
    if platform["version"] != MANIFEST["platform"].split("@", 1)[1] or framework["version"] != MANIFEST["framework"]:
        raise RuntimeError("PlatformIO platform or framework version mismatch")


def collect_artifacts(run, environment, identity, trust_sha256):
    output = PROJECT / ".pio/artifacts" / environment
    output.mkdir(parents=True, exist_ok=True)
    build = run / "build" / environment
    metadata = {**identity, "environment": environment, "sdk_sha256": SDK_SHA256,
                "public_roots_sha256": trust_sha256, "files": {}}
    images = {name: build / name for name in ("firmware.bin", "firmware.elf", "bootloader.bin", "partitions.bin")}
    images["boot_app0.bin"] = run / "core/packages/framework-arduinoespressif32/tools/partitions/boot_app0.bin"
    for name, source in images.items():
        shutil.copy2(source, output / name)
        metadata["files"][name] = hashlib.sha256(source.read_bytes()).hexdigest()
    (output / "manifest.json").write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")
    print("Firmware artifacts:", output, flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sdk", type=Path, help="Optional local SDK override; checksum remains mandatory")
    parser.add_argument("--source-core", type=Path, help="Optional existing core to seed the isolated package cache")
    parser.add_argument("--pio", type=Path, help="Optional PlatformIO executable; defaults to this Python's module")
    parser.add_argument("--environment", choices=("lolin_d32_secure_public", ENVIRONMENT), default="lolin_d32_secure_public")
    args = parser.parse_args()
    identity = provenance()
    archive = ensure_sdk(args.sdk)
    ca = Path(os.environ.get("EDOL_AGENT_ROOT_CA_FILE", PROJECT / "include/public-roots.pem")).resolve()
    actual_ca = hashlib.sha256(ca.read_text(encoding="ascii").encode("ascii")).hexdigest()
    expected_ca = os.environ.get("EDOL_AGENT_ROOT_CA_SHA256", actual_ca if "EDOL_AGENT_ROOT_CA_FILE" not in os.environ else "").lower()
    if len(expected_ca) != 64 or expected_ca != actual_ca:
        raise RuntimeError("Custom trust requires matching EDOL_AGENT_ROOT_CA_SHA256")
    # Keep the toolchain path short enough for the Windows Xtensa compiler.
    base = Path(tempfile.gettempdir()) / "edol-dynamic-tls"
    base.mkdir(parents=True, exist_ok=True)
    run = Path(tempfile.mkdtemp(prefix="build-", dir=base))
    core = run / "core"
    prepare_core(args.source_core, core)
    environment = os.environ.copy()
    environment.update(PLATFORMIO_CORE_DIR=str(core), PLATFORMIO_BUILD_DIR=str(run / "build"),
                       PLATFORMIO_LIBDEPS_DIR=str(run / "libdeps"),
                       EDOL_AGENT_DYNAMIC_SDK_ARCHIVE=str(archive), EDOL_AGENT_DYNAMIC_ISOLATED="1",
                       EDOL_AGENT_ROOT_CA_FILE=str(ca), EDOL_AGENT_ROOT_CA_SHA256=expected_ca)
    pio = [str(args.pio.resolve())] if args.pio else [sys.executable, "-m", "platformio"]
    print("SDK:", archive, "SHA256:", SDK_SHA256, flush=True)
    print("Isolated build directory:", run, flush=True)
    subprocess.run(pio + ["pkg", "install", "-e", DEPENDENCY_ENVIRONMENT], cwd=PROJECT, env=environment, check=True)
    check_framework(core)
    shutil.copytree(run / "libdeps" / DEPENDENCY_ENVIRONMENT, run / "libdeps" / args.environment)
    overlay_sdk(archive, core / "packages/framework-arduinoespressif32/tools")
    subprocess.run(pio + ["run", "-e", args.environment], cwd=PROJECT, env=environment, check=True)
    if provenance() != identity:
        raise RuntimeError("Source changed during firmware build")
    collect_artifacts(run, args.environment, identity, actual_ca)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, RuntimeError, tarfile.TarError, subprocess.CalledProcessError) as error:
        print("Dynamic TLS build failed:", error, file=sys.stderr)
        sys.exit(1)
