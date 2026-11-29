# Stage 9 dynamic TLS experiment

This is a hardware-tested experiment, not the default PlatformIO SDK. Agent
source `f5581272313db8248687f26c296dca5e9a28465f` was built with a separately
rebuilt Arduino-ESP32/ESP-IDF SDK. A stock `lolin_d32_secure_smoke` build does
not reproduce the binary or its memory behavior merely by defining a build flag.
Do not replace a shared PlatformIO package or commit generated SDKs, CA files,
credentials, binaries, or device backups.

## Revisions and configuration

- ESP-IDF 4.4.7: `38eeba213aa695aabfd6d89aa9f5078dbe5a94c3`.
- Arduino-ESP32 package: `3.20017.241212+sha.dcc1105b`; SDK builder component
  Arduino revision `d75795f5e27eac7afea33b27a22d826cb4556c99`.
- Espressif lib-builder `release/v4.4`:
  `3eb9cb06afb534d37f47e98bca9f45e99126f81a`.
- Other SDK revisions recorded in the baseline package: esp-dl `0632d24`,
  esp-rainmaker `d8e9345`, esp32-camera `f0bb429`, esp_littlefs `41873c2`,
  esp-dsp `9b4a8b4`, and TinyUSB `a0e5626bc`. Recheck full hashes and all
  transitive dependencies for a future reproducible build.
- `CONFIG_MBEDTLS_DYNAMIC_BUFFER=y`; DTLS and variable buffers disabled;
  TLS input and output lengths each 16384. Dynamic peer-certificate and config
  data freeing were disabled. Certificate verification was not disabled.
- Build `idf_libs` for ESP32 QIO 80 MHz and `mem_variant` for DIO 40 MHz with
  the same dynamic TLS fragment. The DIO variant is required by `lolin_d32`.
- Carry the nine `--wrap=mbedtls_ssl_*` linker flags emitted in
  `out/tools/platformio-build-esp32.py` into the isolated build. Verify the
  actual link and final ELF, not just the library archive or sdkconfig header.

The experiment used `espressif/idf:v4.4.7`, image digest
`sha256:52bc81e7f212b6cc63b31ea57b8270badb3236e44df8567a57e2d1a6c74c5000`.
The SDK archive transferred to Windows had SHA-256
`0128f8b5c65d07d2c6ff95fc926ee1b9d439959ca1522a75eabb141d3e79a594`.
The experiment copied the installed framework and PlatformIO packages to an
isolated temporary core, overlaid that archive, set an isolated build directory,
and supplied the existing public trust anchor with `EDOL_AGENT_ROOT_CA_FILE`.
The resulting smoke BIN SHA-256 was
`57bf36447f193e711262a7f5196fb0b9f2d55486340404441b71d78d15fc99c3`.
Build epochs and dependency drift can change future hashes. This describes the original experiment. Current guarded build/repair tools are
tracked under scripts/; the corrected overlay remains an external artifact.

## Observations and open gates

On 2026-10-27 the operator observed repeated camera uploads with HTTPS 200 and
one Unicode model transfer of 37,672 bytes with FTP 226, exact byte count and
HTTPS 200. The observed EDOL TLS certificate flags were zero. Agent and direct
telemetry were observed during the print. These facts do not prove continuous
servicing of both MQTT connections or all trust-negative cases.

One camera handshake returned `-28928` (`MBEDTLS_ERR_SSL_BAD_INPUT_DATA`) in
the dynamic RX fetch path; later camera attempts succeeded. Its cause remains
unknown. Peak memory, larger models, long-run reliability, negative TLS,
connectivity recovery and command acceptance require separate investigation and
hardware authorization. Keep the existing CA, NVS, identity, printer state and
restoration artifacts. Do not weaken EDOL certificate verification or erase
device data to obtain a pass.

## Certificate-date correction - 2026-11-12

The preserved hardware SDK disabled CONFIG_MBEDTLS_HAVE_TIME_DATE; its
libmbedx509.a date functions returned zero. Physical A-H3 accepted an expired
leaf despite correct NTP time. The old artifact remains preserved as defective
evidence; it is no longer an acceptable security recovery target.

scripts/prepare_date_sdk.py builds a separate SDK overlay from the pinned old
archive and audited vendor source. It changes only the DIO date option,
x509.c.obj in libmbedx509.a and platform_util.c.obj in libmbedcrypto.a. The
UTC helper uses the platform gmtime_r implementation. Existing dynamic TLS
wrappers, buffer sizes and all other archive members are preserved. The shared
PlatformIO package is never patched. Inputs are checked before compilation;
existing output archives are never overwritten.

Corrected SDK SHA-256:
8846281ce5d930568b407a28b2eb4981d4a805b22b2eb3dbf8666f4baa39b402.
The build guard pins this archive, requires HAVE_TIME and HAVE_TIME_DATE,
compares installed X.509/crypto archives, and rejects missing/six-byte no-op
date functions or a missing UTC helper in the final ELF. A header-only sketch
macro cannot make the broken old archive pass.

Offline verification: seven Python guard/trust cases, 16 real-vendor certificate
cases including expired/future, memory-pressure/recovery regression, isolated
ESP32 build and final ELF date-symbol checks passed. Read-only Sonar reported
no findings for the three changed/new Python files after follow-up fixes.
No hardware acceptance is inferred from these checks.

Preserved corrected artifacts are under ignored
stage9-restoration/date-enforcement-20261112/:

- firmware.bin: 1032032 bytes; SHA-256
  db0eca1b2be02d1e0151cd2ce4030c499a609600d527cd8c325192f1f99a3768.
- firmware.elf: SHA-256
  efa7ee7a4cb2dfc1e5bc6cb76c7f46fde198493fcc9acb15122c28ba54309ef6.
- partitions.bin: SHA-256
  148b959cbff1c38aa8e1d5c0ba9d612c54997b945e56a63f41223eef650653a1;
  identical to the historical table. sdk.tar.gz holds the corrected overlay.

The generated BIN embeds the matching ELF hash and the existing public CA;
no identity, NVS, endpoint or partition change is introduced. Operator confirmed
COM9 for the separately authorized app-only flash. Hardware flash and narrow
A-H3 retest remain pending until the operator supplies their observations.

### Physical correction acceptance - 2026-11-12

The operator successfully flashed the pinned corrected app-only image on COM9.
A-H3 retest used the same expired leaf that the old image had accepted:
error=-9984, flags=0x00000001, expired=1, other fault flags zero. Fixture final
counters: tls_failed=3, tls_completed=0, plaintext_attempts=0, other_errors=0.
Core port was restored to 18443; explicit trusted TLS probes before and after
passed with zero flags. Device epochs were 1794495194 (trusted), 1794495319
(expired rejection), 1794495405 (trusted recovery), with build epoch 1794494634.
The fixture exited. A-H3 corrected-image retest is PASS; the old FAIL remains
historical evidence. This corrected BIN is now the secure recovery target for
this stand. MQTT negatives, terminal, future-certificate physical rejection,
identity lifecycle and full Stage 9 acceptance are not implied. No NFC/Notify
retest or additional physical case was started.

## Secure Dev trust bundle and isolated rebuild

The secure firmware uses the same public CA bundle for Core HTTPS and EDOL
MQTT. A bundle containing only a retired test CA cannot validate a new public
HTTPS chain. Retain the current Dev MQTT CA and any still-required previous
anchors, then add the HTTPS issuer's official roots. For the present Let's
Encrypt chain these are ISRG Root X1 and ISRG Root X2. Obtain public roots from
https://letsencrypt.org/certificates/ over authenticated HTTPS. Copy only the
public MQTT CA from the instance; never copy its CA key or server private key.
Do not disable peer, hostname or certificate-date verification.

Keep the bundle and build artifacts in an ignored local directory such as
`stage9-restoration/dev-trust-YYYYMMDD/`. Reject private-key material and verify
CA identity/fingerprints before trusting inputs. Test HTTPS with the configured
DNS name and MQTT with the configured DNS name or exact IP SAN; a successful
host test does not establish ESP32 acceptance.

For a current build, follow [the SDK guide](sdk.md). The builder now downloads
the pinned corrected SDK automatically. A lab build is explicit:

```powershell
.\.venv\Scripts\python.exe scripts/build_dynamic_tls.py --environment lolin_d32_secure_dynamic_smoke
```

Optional lab CA overrides still require the matching hash. These are laboratory
inputs, not a prerequisite for the normal public build. The SDK is overlaid only
inside an isolated core, with final ELF date/wrapper guards.

Copy the resulting BIN/ELF to the chosen ignored artifact directory without
overwriting earlier artifacts. Record hashes, source HEAD and worktree status,
SDK hash, trust-bundle hash and host-side checks in a local manifest and the
project's authorized engineering notes. Verify the exact bundle/hash are
embedded in the BIN and the partition table matches the approved baseline.

Flashing remains a separate operator action. Confirm the target board/port
freshly and use the approved app-only procedure; do not erase or overwrite NVS,
identity, filesystem or partition data. Afterward verify the new smoke
`ca_pem_sha256`, synchronized clock, trusted HTTPS, owner-issued fresh pairing
and MQTT readiness. Existing identity from a deleted backend database may
require the normal owner replacement/pairing flow, not device erasure. Keep
on-device, enrollment and printing acceptance pending until actually observed.

## Bulk TLS handshake budget and diagnostics

Secure model/snapshot uploads prepare verified Core HTTPS in the asynchronous
bulk worker before adding printer FTPS/camera TLS state. The bulk handshake
budget is 30 seconds; socket/read/HTTP-response timeouts remain unchanged.
Enrollment, MQTT and setup probes retain their existing 10-second handshake
budget. This does not stop either MQTT client, retry an uncertain request or
weaken CA, DNS/IP identity or certificate-date checks. The longer budget is a
bounded allowance, not proof that a delayed handshake or upload will succeed.

In the audited Arduino-ESP32 2.0.17 implementation, a handshake which remains
WANT_READ/WANT_WRITE beyond its deadline returns -1. Certificate callbacks with
zero flags do not prove that the handshake completed. Smoke logs therefore
include connected, elapsed_ms and error after connect returns. elapsed_ms
covers DNS/TCP/TLS connection work, not just cryptographic verification.

A rejected snapshot while model work is active reflects mailbox scheduling;
it is not independent evidence of snapshot TLS/HTTP failure. Diagnose model
preparation, FTPS acquisition, HTTP streaming and response status separately.
Preserve the earlier 10-second observation as evidence. Host fakes can verify
timeout policy and fail-closed headers/identity behavior, but only an operator
capture can establish on-device success or the cause of a remaining delay.

## Selected Secure Dev firmware and operator evidence — 2026-11-14

Current operator-associated artifact directory (ignored):
`stage9-restoration/dev-bulk-tls-20261114/`.

- BIN: 1036352 bytes; SHA256
  `0accc7329c23432ec396aa92bba6b289fe2a138dc47c4f5371b4432b8a375be2`.
- ELF: SHA256
  `426c07430e92a440732de92da575a140908579804bb0582620c128804994b7e2`.
- Preserved CA bundle: SHA256
  `3dea33e3beca58c2871686ba1f52c1f5792b97d96b19f8a9188999c7a650a821`.
- Corrected dynamic SDK remains pinned to
  `8846281ce5d930568b407a28b2eb4981d4a805b22b2eb3dbf8666f4baa39b402`.

The owner supplied two snapshot sequences after manually flashing this
candidate: 68338 and 68958 bytes received/uploaded, HTTP 200 and bulk SUCCESS,
with a camera frame visible in Hub. Snapshot upload is **PASS in this observed
scope**. Successful connection elapsed values were 12626 and 12625 ms; this
includes DNS/TCP/TLS and is not a standalone crypto timing measurement.
Busy/cooldown snapshot rejections are separate scheduling outcomes.

**Model upload remains NOT RUN on this candidate**: the owner deliberately did
not request it in the middle of the current print and will check it during the
next print. No model/FTPS/full-print or continuous-dual-MQTT acceptance follows
from the snapshot result. No byte-for-byte device flash readback was collected;
the hashes identify the preserved local files associated with the operator
report. `build-manifest.json` retains the original build-time state, and
`operator-evidence-20261114.json` records this later observation. Earlier images
and existing NVS/identity were preserved; the assistant performed no device action.
