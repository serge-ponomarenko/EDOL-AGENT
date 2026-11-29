"""Offline release safety checks; no device or network access."""

import hashlib
import json
from pathlib import Path
import struct
import sys
import tempfile
import unittest
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import release_firmware as release
from firmware_version import version


class ReleaseTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.build = self.root / "build"
        self.build.mkdir()
        self.identity = {"version": "1.0.0", "source_commit": "a" * 40, "source_dirty": False}
        for name in (*release.IMAGES, "firmware.elf"):
            (self.build / name).write_bytes(b"\xe9\x04\x02\x20" + b"fixture" * 16)
        table = b"".join(struct.pack("<HBBII16sI", 0x50aa, kind, subtype, address,
                                      size, label.encode(), 0)
                         for label, (kind, subtype, address, size) in release.LAYOUT.items())
        (self.build / "partitions.bin").write_bytes(table + b"\xff" * 32)
        self.metadata = {**self.identity, "environment": release.ENVIRONMENT,
                         "sdk_sha256": release.SDK_SHA256,
                         "public_roots_sha256": release.digest(release.PROJECT / "include/public-roots.pem"),
                         "files": {name: release.digest(self.build / name)
                                   for name in (*release.IMAGES, "firmware.elf")}}
        self.save_manifest()

    def save_manifest(self):
        (self.build / "manifest.json").write_text(json.dumps(self.metadata), encoding="utf-8")

    def test_packages_have_only_intended_images_and_verified_hashes(self):
        output = release.package(self.build, self.root / "out", self.identity)
        for mode in ("app-only", "new-board"):
            archive = next(output.glob("*" + mode + ".zip"))
            release.verify_archive(archive)
            with zipfile.ZipFile(archive) as bundle:
                images = {name for name in bundle.namelist() if name.endswith(".bin")}
                self.assertEqual(images, {"firmware.bin"} if mode == "app-only" else set(release.IMAGES))
                manifest = json.loads(bundle.read("manifest.json"))
                self.assertEqual(manifest["source_commit"], self.identity["source_commit"])
                self.assertEqual(manifest["files"]["firmware.bin"]["offset"], 0x10000)
                self.assertNotIn("firmware.elf", bundle.namelist())
        for line in (output / "SHA256SUMS").read_text().splitlines():
            expected, name = line.split("  ", 1)
            self.assertEqual(release.digest(output / name), expected)

    def test_provenance_and_public_trust_must_match(self):
        for key in ("version", "source_commit", "source_dirty", "environment", "sdk_sha256", "public_roots_sha256"):
            with self.subTest(key=key):
                previous = self.metadata[key]
                self.metadata[key] = "wrong"
                self.save_manifest()
                with self.assertRaises(ValueError):
                    release.package(self.build, self.root / "out", self.identity)
                self.metadata[key] = previous

    def test_modified_images_and_elf_are_rejected(self):
        for name in (*release.IMAGES, "firmware.elf"):
            with self.subTest(name=name):
                path = self.build / name
                previous = path.read_bytes()
                path.write_bytes(previous + b"tampered")
                with self.assertRaisesRegex(ValueError, "hash mismatch"):
                    release.package(self.build, self.root / "out", self.identity)
                path.write_bytes(previous)

    def test_other_layout_and_oversized_application_are_rejected(self):
        path = self.build / "partitions.bin"
        table = path.read_bytes()
        path.write_bytes(table.replace(b"app0", b"app2"))
        with self.assertRaisesRegex(ValueError, "partition layout"):
            release.validate_images(self.build)
        path.write_bytes(table)
        (self.build / "firmware.bin").write_bytes(b"x" * (0x140000 + 1))
        with self.assertRaisesRegex(ValueError, "exceeds"):
            release.validate_images(self.build)

    def test_wrong_flash_header_and_replacing_output_are_rejected(self):
        path = self.build / "bootloader.bin"
        previous = path.read_bytes()
        path.write_bytes(previous[:2] + b"\x00\x20" + previous[4:])
        with self.assertRaisesRegex(ValueError, "DIO"):
            release.validate_images(self.build)
        path.write_bytes(previous)
        output = self.root / "out"
        output.mkdir()
        with self.assertRaisesRegex(ValueError, "never overwrite"):
            release.package(self.build, output, self.identity)

    def test_zip_contents_are_deterministic_for_identical_build(self):
        first = release.package(self.build, self.root / "first", self.identity)
        second = release.package(self.build, self.root / "second", self.identity)
        self.assertEqual((first / "SHA256SUMS").read_bytes(), (second / "SHA256SUMS").read_bytes())

    def test_version_rejects_invalid_and_shell_like_values(self):
        for value in ("v1.0.0", "01.0.0", "1.0", "1.0.0;echo bad", "1.0.0-rc1"):
            (self.root / "VERSION").write_text(value)
            with self.assertRaises(ValueError):
                version(self.root)


if __name__ == "__main__":
    unittest.main()
