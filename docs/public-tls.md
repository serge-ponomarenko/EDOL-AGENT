# Universal public-TLS firmware

The supported environment is `lolin_d32_secure_public`. It embeds the two
release-owned ISRG public roots in `include/public-roots.pem`; no server key,
instance CA, credential or endpoint is compiled into the image. The roots were
obtained from https://letsencrypt.org/certs/isrgrootx1.pem and
https://letsencrypt.org/certs/isrg-root-x2.pem on 2026-11-17.

Build using the [README quick start](../README.md#build-from-a-fresh-clone).
The builder automatically downloads the release-pinned SDK with SHA-256 checks
and prepares dependencies in isolation. No manually located SDK/CA input is
required. [SDK provenance and reconstruction](sdk.md#building-the-custom-sdk-itself)
links the original build record and date-correction tool.

In the secure setup portal, enter Wi-Fi, EDOL hostname/HTTPS port, printer
settings and the one-time pairing code. MQTT settings are discovered over
verified HTTPS before the code is sent. The setup portal expects a hostname,
without a URL scheme. It rejects missing/invalid discovery metadata instead of
falling back to unverified TLS or an arbitrary MQTT destination.

See [SDK/build instructions](sdk.md) and [flashing/setup](flashing.md) for the
current operator commands.

An ordinary server redeploy retains identities and needs no firmware update or
pairing. A server reinstall using restored config/database/broker state also
retains pairing. Reinstalling with empty identity data requires a new pairing
code in the existing setup portal; no rebuild or flash is needed. Certificate
renewal under the supported public roots does not require either operation.
Old firmware with private-only trust cannot be upgraded merely by changing the
server certificate; audit existing embedded public roots before server migration.

Public trust roots must be maintained in future firmware releases. This release
supports the configured Let's Encrypt chains, not every public CA in the world.
Network-only TLS/authentication failures do not clear identity or open setup.

## Printer powered off

Agent and printer availability are separate. A successful MQTT connection to
Bambu does not mark its telemetry healthy until a nonempty report arrives on
that printer's report topic. Reports expire after 60 seconds. Core also requires
successfully processed printer telemetry; heartbeat alone never means ONLINE.
Bambu TCP, TLS handshake and MQTT response/read timeouts are 2, 3 and 2 seconds
respectively. Reconnect cooldown is 30 seconds after the previous attempt
finishes. The main loop services EDOL MQTT and heartbeat before the attempt and
EDOL MQTT again afterwards. Attempts remain synchronous and bounded by their
network-phase timeouts; this is not a background MQTT client or a hard total
wall-clock deadline for DNS and all phases together. Credentials and NVS are
preserved, and this change does not alter server TLS verification.

Normal serial output logs Bambu availability transitions once per outage/recovery.
Retry timing/details are debug-level. A task-scoped Arduino log adapter filters
only expected TCP refusal, timeout and unreachable-route messages during Bambu
connect, plus their redundant generic `start_ssl_client: -1` summary. Detailed
TLS/handshake, authentication, resource and unexpected socket errors remain
visible. EDOL calls outside that scope and concurrent HTTPS tasks bypass the
filter. Debug-level builds retain all diagnostics. The SDK and verification
policy are unchanged; PlatformIO chains the SDK's existing `--wrap=log_printf` diagnostics hook
through `--wrap=log_printfv` for the adapter; the original formatter/sink remains.
