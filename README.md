# EDOL Agent

Firmware for an ESP32 LOLIN D32 connected to one Bambu Lab printer. It forwards
printer telemetry and commands, uploads camera images, and streams model files
from the printer to EDOL without storing them in flash.

## Start here

- **Install/update a device:** [flashing and setup](docs/flashing.md).
- **Build secure firmware:** [custom SDK and build instructions](docs/sdk.md).
- **Understand public TLS:** [trust and server redeployment](docs/public-tls.md).
- **Configure the device:** [mode-specific examples](docs/configuration.example.md).
- **Review evidence/limits:** [verification record](docs/verification.md).

The supported public-server build is `lolin_d32_secure_public`. It uses a
custom date-enforcing SDK, verified EDOL TLS and the versioned public ISRG roots
in `include/public-roots.pem`. Do not substitute an ordinary stock secure
PlatformIO build: matching sketch flags do not repair a precompiled TLS library.

## Install ready-made firmware

Open [GitHub Releases](https://github.com/serge-ponomarenko/EDOL-AGENT/releases)
and select a firmware tag `agent-vX.Y.Z` (the `sdk-*` release is for developers).
Download `SHA256SUMS` and the matching ZIP:

| Package | Use |
| --- | --- |
| `edol-agent-X.Y.Z-lolin-d32-app-only.zip` | Existing compatible Agent: application only; preserves settings and pairing |
| `edol-agent-X.Y.Z-lolin-d32-new-board.zip` | Blank LOLIN D32: matching bootloader, partition table, OTA metadata and application |

Check the ZIP against the release SHA256SUMS, extract it and verify its internal
SHA256SUMS. Read its `FLASHING.md` before writing. Each ZIP includes a manifest
with firmware version, exact clean source commit, SDK/public-root hashes,
image sizes, hashes and offsets. No compiler or SDK is needed; only Python and
esptool 4.11.0. [Download, flash and setup instructions](docs/flashing.md).

Supported hardware is the original ESP32 LOLIN D32, 4 MB flash, DIO / 40 MHz.
App-only assumes the accepted default layout and active app0 at 0x10000; verify
these on the actual device. Keep bootloader/partitions/OTA metadata out of a
normal update. ESP32-S3/C3 and other layouts are not supported by these packages.

## Build from a fresh clone

Install Git and Python 3.11+, clone this repository, then run from its root.
No local SDK archive or pre-existing PlatformIO cache is required.

Windows PowerShell:

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-build.txt
.\.venv\Scripts\python.exe scripts/build_dynamic_tls.py
```

Linux/macOS:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-build.txt
.venv/bin/python scripts/build_dynamic_tls.py
```

The builder downloads the versioned [SDK release](https://github.com/serge-ponomarenko/EDOL-AGENT/releases/tag/sdk-esp32-arduino2.0.17-dynamic-date-v1),
checks the SHA-256/size pinned in `sdk.lock.json`, prepares PlatformIO packages
in an isolated core, overlays the SDK and verifies the final ELF's TLS/date
checks. A bad download fails the build. Output is always under
`.pio/artifacts/lolin_d32_secure_public/`, with images and `manifest.json`.
It does not upload firmware. Follow [flashing/setup](docs/flashing.md) next.

**How the custom SDK itself was built:** the
[SDK maintainer procedure](docs/sdk.md#building-the-custom-sdk-itself)
links the original dynamic-buffer configuration/build record and the guarded
X.509 date-correction tool. Firmware builders use the released SDK; they do not
need to reproduce the SDK toolchain first.

## Choose a mode

| Environment | Use | Build path |
| --- | --- | --- |
| `lolin_d32_secure_public` | Public HTTPS/MQTT EDOL; normal pairing and automatic MQTT discovery | Isolated builder with the pinned corrected SDK |
| `lolin_d32` | Home on a trusted private LAN | Standard PlatformIO; no secure pairing |
| `lolin_d32_secure`, `lolin_d32_secure_smoke` | Legacy/manual endpoints and lab work | Not the supported public release procedure; stock SDK is not equivalent |
| `lolin_d32_secure_dynamic_smoke` | Explicit lab diagnostics with the corrected custom SDK | Isolated builder; smoke console enabled |

Home remains PlatformIO's default for backward compatibility. Use the explicit
public environment for a secure server. Building alone never flashes a device.
The public build has no lab USB console.

## How normal secure setup works

1. Flash the appropriate ready-made image or build using the pinned SDK.
2. Join the device's `EDOL-Agent-XXXX` setup Wi-Fi and open its captive portal.
3. Enter Wi-Fi credentials, the EDOL hostname/HTTPS port, and printer LAN
   host/serial/access code. Enter a fresh pairing code from Hub's printer Agent page.
4. Save. Agent synchronizes time, verifies HTTPS, discovers MQTT settings,
   enrolls, obtains separate MQTT credentials and connects. It then reboots
   into normal operation. Stay on the setup network while progress is shown.

Host fields accept names without `https://`. Default HTTPS port is 443;
previously saved ports remain explicit. Pairing codes expire after five minutes
and are held only in RAM. A lost/uncertain enrollment or MQTT issuance response
requires the owner's replacement/pairing flow, not repeated one-time requests.
With an existing usable identity, leave the code blank to retain it.

Settings and identity live in ESP32 NVS, not in source headers. App-only updates
preserve them. Server redeploy and certificate renewal need no firmware update
when the required public root is already trusted. A server reinstall with
restored config/database/broker authority preserves pairing; a new empty
identity database requires a new pairing code, not a new firmware build.

## Custom SDK policy

Source, build/repair tools, version pins, public roots and `sdk.lock.json` are
versioned in Git. The compiled SDK is a versioned release asset, accompanied by
SHA256SUMS, provenance, upstream license texts and the date-correction sources.
The builder downloads and verifies it automatically, then rechecks cached bytes
on later runs. [SDK details and offline options](docs/sdk.md).

No credentials, instance CA, firmware image or generated SDK archive is added to
Git history. The old root archive is a defective historical baseline and is
never used by the automatic build. Its hash is different from the accepted SDK.

## Runtime behavior and limits

The main loop owns both MQTT clients. One low-priority worker performs camera,
FTPS and HTTPS transfers with bounded queues and 1 KiB streaming buffers; it
never intentionally disconnects MQTT to make room. Model transfers have a
15-minute overall deadline, a separate 10-second idle timeout and a 60-second
HTTP acknowledgement budget. Bulk HTTPS handshakes have a bounded 30-second
budget. Models are limited to 32 MiB and snapshots to 256 KiB.

EDOL HTTPS/MQTT require chain, hostname, certificate-date verification and a
synchronized clock. Printer-side MQTT/FTPS/camera still use the separate trusted
LAN boundary with certificate verification disabled. An open setup AP also
requires a controlled local onboarding environment. ESP32 heap limits can reject
a transfer; verification must never be disabled to hide an allocation failure.

## Development and repository contents

`src/` contains firmware; `scripts/` contains build/SDK and host-test helpers;
`test/` contains native/offline regression fixtures; `include/public-roots.pem`
contains reviewed public roots. `.pio/`, `stage9-restoration/`, local secret
headers and generated SDK/image artifacts are local-only and are not loaded
as production configuration. Never commit printer access codes or Wi-Fi secrets.

Firmware version comes from `VERSION`, independently of the EDOL server. Public
builds print the version and source commit at startup. [Release maintainer
procedure](docs/releases.md) covers clean builds, tags and partial failures.

Selected checks can be run without hardware:

```powershell
.\.venv\Scripts\platformio.exe pkg install -e lolin_d32
py -B -m unittest discover -s test -p 'test_*.py'
py -B scripts/run_host_tests.py
```

The package command prepares `.pio/libdeps/lolin_d32`, the ArduinoJson cache
expected by the native runner; it does not compile or flash firmware. The native
runner also needs a C++ compiler; on Windows it uses the Visual Studio C++ tools.
Before a later secure build, repeat the pinned secure dependency preparation in
the SDK guide rather than relying on whichever platform another environment used.
The native runner does not contact a
printer or flash a board. Full vendor-certificate checks and dated hardware
results are in [verification.md](docs/verification.md); a local build is not
physical acceptance. The [original POC](docs/edol-agent-poc.md) and
[dynamic SDK experiment](docs/dynamic-tls-experiment.md) are historical engineering
records. Follow the current build/flashing guides for operator actions.
