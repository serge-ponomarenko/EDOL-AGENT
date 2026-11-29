# Changelog

## Unreleased

### Added

- Versioned public LOLIN D32 firmware builds and GitHub tag releases, with separate
  app-only/new-board ZIPs, source/SDK/trust provenance, checksums and flashing steps.
- Universal public-TLS onboarding with verified HTTPS MQTT discovery and pairing.

### Changed

- Automatically download and verify the pinned custom dynamic-buffer SDK, retain
  final ELF certificate-date/TLS guards, and pin secure-build dependencies.
- Run bounded streaming camera/model transfers in the background while the main
  loop retains MQTT ownership and connectivity.
- Document ready-made installation separately from developer and release builds.

### Fixed

- Publish firmware from the version directory preserved by CI artifact transfer;
  allow explicit manual publication from an existing tag without moving it.

- Preserve Agent connectivity while the printer is unavailable and report Bambu
  state transitions without repeated expected connection diagnostics.
