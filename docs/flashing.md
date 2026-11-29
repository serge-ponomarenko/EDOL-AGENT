# Flashing and onboarding — ESP32 LOLIN D32

These commands are operator actions. Do not run them merely to test a build.
Use them only for the board you intend to update. No flashing was performed
while writing this guide. A working Agent does not need an update just because
the EDOL server was redeployed or its supported public certificate renewed.

## 1. Choose a firmware and identify the port

For a public EDOL server use a firmware `agent-vX.Y.Z` release from
[GitHub Releases](https://github.com/serge-ponomarenko/EDOL-AGENT/releases).
Download the `app-only.zip` for an existing compatible Agent or `new-board.zip`
for a blank board, plus release `SHA256SUMS`. The `sdk-*` release is not firmware.
Use only ESP32 LOLIN D32 with 4 MB flash, DIO / 40 MHz.

Compare the ZIP hash against SHA256SUMS (`Get-FileHash -Algorithm SHA256` on
Windows; `sha256sum -c SHA256SUMS` on Linux when both ZIPs are downloaded).
Extract the chosen ZIP into an empty directory and follow its `FLASHING.md`.
It includes Windows/Linux commands, internal checksum verification and the
manifest's exact build identity/offsets. Obtain checksums from the trusted
release source: a checksum alone is not an authenticity signature.

No SDK, PlatformIO or C++ compiler is needed to flash a released image. On
Windows, in the repository or another working directory, prepare esptool only:

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install esptool==4.11.0
$port = 'COM9' # replace with YOUR board's verified port
$build = (Resolve-Path './extracted-release').Path # replace with your extracted ZIP
.\.venv\Scripts\python.exe -m esptool --chip esp32 --port $port flash_id
```

Disconnect/reconnect the intended device to distinguish its port; check Windows
Device Manager or Linux serial devices. Confirm actual board and 4 MB flash.
Close serial monitors. Verify all extracted files before writing:

```powershell
Push-Location $build
try {
  Get-Content SHA256SUMS | ForEach-Object {
    $expected, $name = $_ -split '  ', 2
    if ((Get-FileHash -Algorithm SHA256 -LiteralPath $name).Hash.ToLowerInvariant() -ne $expected) { throw "Hash mismatch: $name" }
  }
} finally { Pop-Location }
```

Developers can instead follow the [pinned SDK build](sdk.md) and set `$build` to
`.pio/artifacts/lolin_d32_secure_public`; compare its images with `manifest.json`.
Never flash smoke firmware or an arbitrary old `.pio/build` image.

## 2. Existing Agent: write only the application

For an existing LOLIN D32 using the accepted partition layout, the application
is at `0x10000`. Updating only that region preserves bootloader, partition table,
NVS, pairing, Wi-Fi and printer settings. If this device uses a different
partition layout or boots a different OTA slot, stop and establish the correct
application slot first; do not guess an address.

```powershell
.\.venv\Scripts\python.exe -m esptool --chip esp32 --port $port --baud 460800 `
  --before default_reset --after hard_reset write_flash `
  --flash_mode dio --flash_freq 40m --flash_size 4MB `
  0x10000 "$build/firmware.bin"
```

Expected: esptool writes successfully, reports hash verification and resets the
board. Do not add `erase_flash`, partition/bootloader images, or boot_app0 to an
ordinary update. Do not factory-reset or re-pair an already working Agent.
If the boot log reports another layout/flash size, stop and use its reviewed
procedure instead. These commands are for ESP32 LOLIN D32, not ESP32-S3/C3.

## 3. New/blank board: initialize bootloader and partitions

Use this section only for a genuinely new board, or an explicitly approved full
reinstallation. All images must come from the same build/environment. Never
use this as a routine update: boot_app0 resets OTA selection metadata.

The standard Arduino ESP32 4 MB layout uses these files/offsets:

| Offset | Image |
| --- | --- |
| `0x1000` | build `bootloader.bin` |
| `0x8000` | build `partitions.bin` |
| `0xe000` | build `boot_app0.bin` (copied from the matching framework) |
| `0x10000` | build `firmware.bin` |

The builder copies the matching boot_app0.bin into the same output folder.
Set its path and flash:

```powershell
$bootApp = "$build/boot_app0.bin"
if (-not (Test-Path -LiteralPath $bootApp)) { throw 'Matching boot_app0.bin missing' }
.\.venv\Scripts\python.exe -m esptool --chip esp32 --port $port --baud 460800 `
  --before default_reset --after hard_reset write_flash `
  --flash_mode dio --flash_freq 40m --flash_size 4MB `
  0x1000 "$build/bootloader.bin" 0x8000 "$build/partitions.bin" `
  0xe000 "$bootApp" 0x10000 "$build/firmware.bin"
```

No blanket erase is part of this procedure. If supplied a ready-made release
package, follow its manifest's file names/offsets rather than mixing artifacts.
Esptool reference: [ESP32 flashing, v4](https://docs.espressif.com/projects/esptool/en/release-v4/esp32/esptool/flashing-firmware.html).

On Linux use `.venv/bin/python -m esptool` and the actual `/dev/ttyUSB*` or
`/dev/ttyACM*` device, with the same reviewed files/offsets. Obtain serial access
through the host's normal device permissions; do not run random board tools as
root to work around an unidentified port.

## 4. First secure pairing

1. In EDOL Hub, create/enable your printer in AGENT connection mode. Open its
   Agent management page and issue a new pairing code as the printer's OWNER.
2. Join `EDOL-Agent-XXXX` Wi-Fi on the phone/computer. Open the captive page;
   if it does not open, browse to the gateway address shown by that Wi-Fi network.
3. Enter local Wi-Fi credentials, EDOL hostname without a scheme and HTTPS port
   (normally 443), printer LAN host, serial and access code. Enter the pairing code.
4. Save & Reboot. Stay on the setup Wi-Fi while progress runs; it may temporarily
   pause during Wi-Fi/NTP/TLS operations. Public firmware fetches MQTT settings
   from verified HTTPS and obtains separate device credentials automatically.
5. After completion/reboot, open the printer in Hub: confirm Online and current
   telemetry/camera. No print or printer-control command is required to observe it.

Allow NTP (UDP 123) for time synchronization and outbound EDOL HTTPS/MQTT. The
printer must be reachable on the Agent's local network. The setup AP is open:
perform initial onboarding in a controlled local environment.

## 5. Updating settings and recovery

An existing identity can be retained by leaving the pairing-code field blank
when using the existing setup portal. Do not deliberately reset settings just
to open it: factory reset clears the secure identity. Normal network/TLS failures
do not auto-open setup or erase credentials. Reuse an approved existing setup
entry method only if one is actually available. The current public release has
no general non-destructive setup-entry command after provisioning and no smoke
USB console. Do not assume a reset button opens setup while preserving identity.
Network changes require a separately planned recovery path, such as maintainer-
reviewed diagnostic firmware that retains NVS.

If a code expires, issue a fresh one. If a one-time request may have reached the
server but its response was lost, use the owner replacement flow in Hub before
pairing again. If server identities were truly lost during a reinstall, a new
pairing is necessary, but the same firmware remains usable. App-only firmware
updates and routine server certificate renewals do not inherently require pairing.

If esptool cannot connect, first close serial monitors and check port/cable.
Try a data-capable USB cable and a lower baud rate (115200). If this board needs
manual bootloader entry, hold BOOT while beginning the connection, then release
when writing starts. Do not respond to a connection failure by erasing flash.
