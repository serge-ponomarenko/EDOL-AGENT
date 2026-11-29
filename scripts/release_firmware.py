"""Build and package a clean, versioned public LOLIN D32 firmware release."""

import argparse
import hashlib
import json
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import zipfile

from firmware_version import PROJECT, provenance
from sdk_artifact import SDK_SHA256

ENVIRONMENT = "lolin_d32_secure_public"
BOOTLOADER = "bootloader.bin"
PARTITIONS = "partitions.bin"
FIRMWARE = "firmware.bin"
MANIFEST = "manifest.json"
OFFSETS = {BOOTLOADER: 0x1000, PARTITIONS: 0x8000,
           "boot_app0.bin": 0xe000, FIRMWARE: 0x10000}
IMAGES = tuple(OFFSETS)
LAYOUT = {"nvs": (1, 2, 0x9000, 0x5000), "otadata": (1, 0, 0xe000, 0x2000),
          "app0": (0, 0x10, 0x10000, 0x140000),
          "app1": (0, 0x11, 0x150000, 0x140000),
          "spiffs": (1, 0x82, 0x290000, 0x160000),
          "coredump": (1, 3, 0x3f0000, 0x10000)}


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def validate_images(folder):
    table = (folder / PARTITIONS).read_bytes()
    entries = {}
    for offset in range(0, len(table) - 31, 32):
        magic, kind, subtype, address, size, label, flags = struct.unpack(
            "<HBBII16sI", table[offset:offset + 32])
        if magic != 0x50aa:
            break
        entries[label.rstrip(b"\0").decode("ascii")] = (kind, subtype, address, size)
        if flags:
            raise ValueError("Encrypted partition layout is not supported")
    if entries != LAYOUT:
        raise ValueError("Unexpected partition layout; app-only update is unsafe")
    limits = {BOOTLOADER: 0x7000, PARTITIONS: 0x1000,
              "boot_app0.bin": 0x2000, FIRMWARE: LAYOUT["app0"][3]}
    for name, limit in limits.items():
        size = (folder / name).stat().st_size
        if size == 0 or size > limit:
            raise ValueError("Image is empty or exceeds its region: " + name)
    for name in (BOOTLOADER, FIRMWARE):
        header = (folder / name).read_bytes()[:4]
        if header[0] != 0xe9 or header[2:4] != b"\x02\x20":
            raise ValueError("Expected ESP32 DIO / 4 MB / 40 MHz image: " + name)


def instructions(identity, mode):
    images = (FIRMWARE,) if mode == "app-only" else IMAGES
    pairs = " ".join(f"0x{OFFSETS[name]:x} {name}" for name in images)
    return f"""# EDOL Agent {identity['version']} — LOLIN D32 {mode}

Source: {identity['source_commit']}. Environment: {ENVIRONMENT}.
Hardware: original ESP32 LOLIN D32, 4 MB flash, DIO, 40 MHz.

Download this ZIP from the trusted repository's agent-v{identity['version']} release.
Extract into an empty directory. Verify ALL hashes before using the files.
Hashes detect corruption; obtain the release/checksums from a trusted source.

Windows PowerShell (in the extracted directory):
```powershell
Get-Content SHA256SUMS | ForEach-Object {{
  $expected, $name = $_ -split '  ', 2
  if ((Get-FileHash -Algorithm SHA256 -LiteralPath $name).Hash.ToLowerInvariant() -ne $expected) {{ throw "Hash mismatch: $name" }}
}}
py -m venv .flash-venv
.\\.flash-venv\\Scripts\\python.exe -m pip install esptool==4.11.0
$port = 'COM9' # replace with the verified port for YOUR board
.\\.flash-venv\\Scripts\\python.exe -m esptool --chip esp32 --port $port flash_id
.\\.flash-venv\\Scripts\\python.exe -m esptool --chip esp32 --port $port --baud 460800 write_flash --flash_mode dio --flash_freq 40m --flash_size 4MB {pairs}
```

Linux (in the extracted directory, with normal serial-device permissions):
```bash
sha256sum -c SHA256SUMS
python3 -m venv .flash-venv
.flash-venv/bin/python -m pip install esptool==4.11.0
port=/dev/ttyUSB0 # replace with YOUR verified device
.flash-venv/bin/python -m esptool --chip esp32 --port "$port" flash_id
.flash-venv/bin/python -m esptool --chip esp32 --port "$port" --baud 460800 write_flash --flash_mode dio --flash_freq 40m --flash_size 4MB {pairs}
```

Close serial monitors first. Verify actual board, flash size, port and layout.
For an existing Agent, confirm the accepted default partition table and active
app0 slot (0x10000) from its known installation/boot evidence before writing.
Another layout or active OTA slot needs a reviewed update procedure.
app-only writes firmware.bin only and preserves NVS, settings and pairing.
new-board writes bootloader/partitions/OTA metadata too: use ONLY for a blank
board or an explicitly approved reinstall. Never use it as a routine update.
Do not erase flash or factory-reset. Check esptool's successful hash verification.

For first setup, join EDOL-Agent-XXXX Wi-Fi and open its captive portal. Enter
Wi-Fi, EDOL hostname/HTTPS port, printer LAN host/serial/access code and a fresh
Hub pairing code. Stay connected while setup completes. Permit NTP and EDOL
HTTPS/MQTT. Check fresh telemetry/camera in Hub after reboot. An existing paired
Agent needs no setup or re-pairing after a normal app-only update.
Full guide: https://github.com/serge-ponomarenko/EDOL-AGENT/blob/agent-v{identity['version']}/docs/flashing.md
"""


def package(folder, output, identity):
    metadata = json.loads((folder / MANIFEST).read_text(encoding="utf-8"))
    for key, value in {**identity, "environment": ENVIRONMENT, "sdk_sha256": SDK_SHA256}.items():
        if metadata.get(key) != value:
            raise ValueError("Build provenance mismatch: " + key)
    if metadata.get("public_roots_sha256") != digest(PROJECT / "include/public-roots.pem"):
        raise ValueError("Release requires the reviewed public root bundle")
    for name in (*IMAGES, "firmware.elf"):
        if digest(folder / name) != metadata["files"][name]:
            raise ValueError("Build artifact hash mismatch: " + name)
    validate_images(folder)
    if output.exists():
        raise ValueError("Release output already exists; never overwrite a version")
    output.mkdir(parents=True)
    for mode in ("app-only", "new-board"):
        names = (FIRMWARE,) if mode == "app-only" else IMAGES
        contents = {name: (folder / name).read_bytes() for name in names}
        manifest = {**identity, "schema_version": 1, "environment": ENVIRONMENT,
                    "sdk_sha256": SDK_SHA256, "board": "lolin_d32", "mode": mode,
                    "public_roots_sha256": metadata["public_roots_sha256"],
                    "flash": {"size_bytes": 0x400000, "mode": "dio", "frequency_hz": 40000000},
                    "files": {name: {"sha256": digest(folder / name),
                                     "size_bytes": len(contents[name]), "offset": OFFSETS[name]}
                              for name in names}, "partitions": LAYOUT}
        contents[MANIFEST] = (json.dumps(manifest, indent=2) + "\n").encode()
        contents["FLASHING.md"] = instructions(identity, mode).encode()
        contents["SHA256SUMS"] = "".join(
            hashlib.sha256(data).hexdigest() + "  " + name + "\n"
            for name, data in sorted(contents.items())).encode()
        archive = output / f"edol-agent-{identity['version']}-lolin-d32-{mode}.zip"
        with zipfile.ZipFile(archive, "x", compression=zipfile.ZIP_DEFLATED) as bundle:
            for name, data in sorted(contents.items()):
                info = zipfile.ZipInfo(name, date_time=(2020, 1, 1, 0, 0, 0))
                info.create_system = 3
                info.compress_type = zipfile.ZIP_DEFLATED
                info.external_attr = 0o100644 << 16
                bundle.writestr(info, data)
        verify_archive(archive)
    shutil.copy2(folder / MANIFEST, output / "build-manifest.json")
    checksums = "".join(digest(path) + "  " + path.name + "\n" for path in sorted(output.iterdir()))
    (output / "SHA256SUMS").write_text(checksums, encoding="ascii", newline="\n")
    return output


def verify_archive(path):
    with zipfile.ZipFile(path) as bundle:
        for line in bundle.read("SHA256SUMS").decode("ascii").splitlines():
            expected, name = line.split("  ", 1)
            if hashlib.sha256(bundle.read(name)).hexdigest() != expected:
                raise ValueError("Release ZIP hash mismatch: " + name)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tag", help="Must equal agent-v plus VERSION (mandatory in tag CI)")
    parser.add_argument("--check", action="store_true", help="Check clean source/version only")
    parser.add_argument("--source-core", type=Path, help="Optional pinned package cache seed")
    args = parser.parse_args()
    identity = provenance()
    if identity["source_dirty"]:
        raise ValueError("Release requires a clean committed source tree")
    if args.tag is not None and args.tag != "agent-v" + identity["version"]:
        raise ValueError("Release tag does not match VERSION")
    if args.check:
        print(json.dumps(identity))
        return
    output = PROJECT / "artifacts" / ("agent-v" + identity["version"])
    if output.exists():
        raise ValueError("Release output already exists; inspect it, never replace blindly")
    command = [sys.executable, str(PROJECT / "scripts/build_dynamic_tls.py"), "--environment", ENVIRONMENT]
    if args.source_core:
        command.extend(["--source-core", str(args.source_core)])
    subprocess.run(command, cwd=PROJECT, check=True)
    if provenance() != identity:
        raise ValueError("Source changed during release build")
    print("Release:", package(PROJECT / ".pio/artifacts" / ENVIRONMENT, output, identity))


if __name__ == "__main__":
    main()
