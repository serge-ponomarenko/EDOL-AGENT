# Firmware release maintenance

`VERSION` is the Agent's stable SemVer version, independent of the EDOL server
and the SDK. Firmware tags are `agent-vX.Y.Z`; SDK tags remain `sdk-*`.
Version 1.0.0 is the first prepared public firmware release.

## Source and clean build

Use the maintained `serge-ponomarenko/EDOL-AGENT` publication history, beginning
at `14da63f360d4a288c7207340dc60cd9e78ce7907`. The November 29 reconciliation
imports only tracked, reviewed current files from the original local source
snapshot `4d6c86b54e29c36d0506a9a144dc00cb41b335c4`. Its ancestor Git objects are
not part of this repository. Never push or merge that original history, copy
its `.git`, or force-push to reconcile sources. `docs/publication-files.txt`
records the reviewed source inventory; ignored configuration/output is excluded.

1. Review source, tests, public roots, lock files and the Unreleased changelog.
   Set `VERSION` intentionally; never change a released version's source/tag.
2. Commit reviewed source locally. SDK archives, images, secrets, NVS and local
   configuration remain ignored. Confirm `git status --short` is empty.
3. Install [build requirements](../README.md#build-from-a-fresh-clone), then run:

```bash
python -B -m unittest discover -s test -p 'test_*.py'
python -B scripts/release_firmware.py --tag agent-v1.0.0
```

Use the active venv's Python and substitute the current version. The script
requires clean Git sources and a matching tag string; it does not create a tag
or contact GitHub for publication. It runs the guarded public build, verifies
image hashes, ESP32 flash headers, app size and exact default partition layout,
and packages matching images. SDK hash, final ELF TLS wrappers/date enforcement
and the reviewed public-root bundle remain mandatory. Release generation never
opens a serial port or deploys a server.

Output: `artifacts/agent-vX.Y.Z/`, containing two ZIPs, `build-manifest.json` and
`SHA256SUMS`. ZIPs include their own image manifest, checksums and `FLASHING.md`.
The ELF stays in local build output for inspection; it is not a flashing asset.
ZIP metadata is deterministic for identical input bytes. Full cross-host binary
reproducibility is not claimed: compiler paths and generated build metadata can
vary. Provenance identifies each actual build and its hashes.

An existing output directory is never overwritten. Inspect failed/partial
output and use a separate clean checkout for a new attempt; do not replace a
published version. Package tests use synthetic offline fixtures, not hardware.

## Owner publication

Normal local preparation does not authorize these remote operations. Once the
owner is ready, from the safe publication checkout only:

```bash
git status --short
git push origin main
git tag -a agent-v1.0.0 -m "EDOL Agent 1.0.0"
git push origin agent-v1.0.0
```

Review the exact commit and remote before these commands. Wait for main CI to
pass before creating/pushing the tag. The workflow also runs on pull requests
and manual dispatch. An empty manual release_tag input builds CI artifacts only;
an explicit release_tag checks out and builds that existing tag for publication.
Only an `agent-v*` tag publishes; SDK tags never trigger firmware publication.
Tag/VERSION mismatch fails before building. The firmware contains version and
source commit in its startup message; dirty developer builds include `-dirty`.

CI creates a draft, uploads all packages/checksums/manifest, then publishes it.
Any existing release, including a draft, blocks replacement. A failure can leave
a draft, uploaded subset or an already published release. Inspect Actions logs,
tag target, release visibility and every asset/hash before operator recovery.
Do not move the tag, delete/recreate the release, use `--clobber`, or blindly rerun
publication. A tag with no release can be retried after diagnosing the failure;
a partial draft needs deliberate owner recovery with matching original assets.

## Acceptance boundaries

Local checks and a guarded build establish package/source integrity, not first
physical onboarding or production acceptance. Existing Dev printer-off behavior
has separate bounded owner/runtime evidence. Fresh identity onboarding, actual
certificate renewal/reconnect, independent installation/restoration and Production
public-MQTT migration remain separate acceptance work. Do not erase a working
device/Dev instance to manufacture a fresh-install test.

## Existing-tag recovery before release creation

The first agent-v1.0.0 tag run built valid packages but failed before creating
any release: download-artifact preserved the agent-v1.0.0 directory, while the
publisher looked for SHA256SUMS at the download root. The publisher now enters
the version directory explicitly.

After the owner pushes the corrected workflow to main, open Actions > Public
firmware > Run workflow, select main and enter agent-v1.0.0 in release_tag.
The workflow definition comes from main; checkout/build sources come from the
existing tag, and tag/VERSION agreement remains mandatory. It rebuilds guarded
packages from that source, with actual build hashes in the manifests, then
publishes only if no release or draft exists. A run with empty release_tag
remains build-only. Do not delete, recreate or move agent-v1.0.0. Inspect the
release inventory before dispatch; a partial existing release still requires
separate operator recovery and is never overwritten by this workflow.
