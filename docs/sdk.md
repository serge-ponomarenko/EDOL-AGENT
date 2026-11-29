# Custom SDK: automatic build and provenance

## Normal build

Follow [README quick start](../README.md#build-from-a-fresh-clone). With Python
and requirements installed, one command performs the build:

```powershell
.\.venv\Scripts\python.exe scripts/build_dynamic_tls.py
```

On Linux/macOS use `.venv/bin/python scripts/build_dynamic_tls.py`.
No `--sdk`, `--source-core`, `--pio` or operator-specific path is required.
The script downloads the pinned SDK, installs dependencies in a new isolated
PlatformIO core, overlays the SDK, builds and checks the final ELF.
Shared PlatformIO installations are not modified. The first run needs Internet
access to GitHub releases and PlatformIO package registries. Both the Python
requirements and PlatformIO framework/platform versions are checked/pinned.

## SDK release and verification

[SDK release: sdk-esp32-arduino2.0.17-dynamic-date-v1](https://github.com/serge-ponomarenko/EDOL-AGENT/releases/tag/sdk-esp32-arduino2.0.17-dynamic-date-v1)

| File | Purpose |
| --- | --- |
| `edol-esp32-arduino2.0.17-dynamic-date-v1.tar.gz` | Corrected dynamic-buffer/date-enforcing SDK overlay |
| `SHA256SUMS` | Published asset checksums |
| `sdk-provenance.json` | Component versions and source revisions |
| `sdk-notices-and-repair.zip` | Upstream license texts, source links and the guarded correction sources/tools |

The trusted digest is in the reviewed Git file `sdk.lock.json`, not obtained
from a replaceable checksum downloaded alongside the archive. The current
accepted SDK SHA-256 is
`8846281ce5d930568b407a28b2eb4981d4a805b22b2eb3dbf8666f4baa39b402`
and its size is 52,813,081 bytes. The final ELF guard independently requires the
same hash and compiled date-verification symbols/wrappers. No use of `latest`.

The downloader uses HTTPS, checks the final redirect is HTTPS, bounds size,
checks SHA-256, and atomically promotes a complete valid file. A failed transfer
or checksum never replaces an existing cached SDK. Cache:
`.pio/sdk/edol-esp32-arduino2.0.17-dynamic-date-v1.tar.gz`, created automatically.
Every cache hit is verified again; cache presence alone is not trusted.

To fetch just the SDK, without installing toolchains or building:

```powershell
.\.venv\Scripts\python.exe scripts/sdk_artifact.py
```

To verify an existing cache without network:

```powershell
.\.venv\Scripts\python.exe scripts/sdk_artifact.py --offline
```

This offline option concerns the SDK cache only. A complete firmware build also
needs PlatformIO packages/libraries. A local SDK override remains available:
`build_dynamic_tls.py --sdk /your/downloaded/sdk.tar.gz`; it must match the same
size/hash. `--source-core` can seed package caches and `--pio` can select a
PlatformIO executable, but normal clone builds do not need either option.

For official versioned packages, use the [release procedure](releases.md).
Ordinary developer builds may be dirty and are explicitly marked in provenance.
Build from a Git checkout so its source commit is available.

## Firmware output

Successful builds place `firmware.bin`, `firmware.elf`, `bootloader.bin`,
`partitions.bin`, `boot_app0.bin` and a SHA-256 `manifest.json` at
`.pio/artifacts/lolin_d32_secure_public/`. The manifest records the selected
environment, firmware version, source commit/dirty state, public-root and SDK
hashes. Official release packaging rejects dirty sources and custom root bundles. These generated files remain ignored by Git. Use
[the flashing guide](flashing.md) for app-only versus new-board procedures.
The builder never opens a serial port or runs an upload target.

## What makes this SDK nonstandard?

The base is Espressif32 6.13.0 / Arduino-ESP32 2.0.17, framework package
`3.20017.241212+sha.dcc1105b`, ESP-IDF 4.4.7 and mbedTLS 2.28.7. It includes dynamic
TLS buffers, nine linker wrappers, the LOLIN D32 DIO variant and compiled X.509
date enforcement. Record buffers remain 16 KiB. A stock secure build is not an
equivalent replacement; a sketch macro cannot fix a precompiled library.

The old historical SDK, SHA-256
`0128f8b5c65d07d2c6ff95fc926ee1b9d439959ca1522a75eabb141d3e79a594`,
had date-verification no-op functions. It is not downloaded or accepted by the
public build. Do not change the lock/guard to make that old artifact pass.

## Building the custom SDK itself

The repository already contains two parts of the SDK build procedure:

1. [Original dynamic-buffer SDK configuration and build provenance](dynamic-tls-experiment.md#revisions-and-configuration):
   pinned ESP-IDF, Arduino/lib-builder revisions and Docker image digest;
   dynamic-buffer settings; QIO `idf_libs` plus LOLIN D32 DIO `mem_variant`;
   required linker wrappers. This is the original engineering record, not an
   executable complete toolchain installer.
2. [Certificate-date correction](dynamic-tls-experiment.md#certificate-date-correction---2026-11-12)
   and [prepare_date_sdk.py](../scripts/prepare_date_sdk.py): the guarded repair
   step that rebuilds only `x509.c.obj`, `platform_util.c.obj` and the DIO date
   configuration from the pinned baseline SDK and audited mbedTLS sources.

The companion release archive includes the two modified vendor source files
and the repair tool. To run the repair tool, provide these genuine inputs:

| Argument | Required input |
| --- | --- |
| `--sdk` | Exact historical baseline SDK, with the old hash above |
| `--source` | Espressif mbedTLS checkout at `2b8e772fc1cb0732cda3bae7d1e9d6f4cfaf63d9`, containing `library/` |
| `--source-core` | Separate PlatformIO core whose SDK files match the baseline overlay |
| `--output` | A new archive path that does not already exist |

```bash
python3 scripts/prepare_date_sdk.py --help
```

The helper checks the baseline archive, installed SDK files and source hashes,
compiles the two objects and writes a separate corrected archive. It never
patches a shared core or overwrites an existing output. Output can differ
byte-for-byte because debug paths and gzip metadata vary; this is not a claim
of a fully reproducible SDK build. A new SDK publication requires reviewed
provenance, a new immutable version/asset, new lock/guard hashes and meaningful
TLS/date checks. Do not replace the current asset in place.

## Repository and distribution boundary

Git stores source and the lock; GitHub Releases store SDK binaries. Upstream
components retain their own licenses, not a blanket project license. The
release companion provides the pinned upstream notices and source locations.
The optional smoke environment is selected explicitly with
`--environment lolin_d32_secure_dynamic_smoke`; the public release has no smoke
USB console. No firmware/server/physical-device acceptance follows from merely
downloading or compiling the SDK.
