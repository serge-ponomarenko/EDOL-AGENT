"""Offline cache/download negative controls; no real network or SDK mutation."""

import hashlib
import importlib.util
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
import sdk_artifact as sdk


class Response(io.BytesIO):
    def geturl(self):
        return "https://release-assets.githubusercontent.com/sdk"


class SdkArtifactTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.cache = Path(temporary.name)
        self.payload = b"reviewed SDK fixture"
        self.sha = hashlib.sha256(self.payload).hexdigest()
        manifest = dict(sdk.MANIFEST, filename="sdk.tar.gz", size=len(self.payload))
        for replacement in (patch.object(sdk, "MANIFEST", manifest), patch.object(sdk, "SDK_SHA256", self.sha)):
            replacement.start()
            self.addCleanup(replacement.stop)

    def test_download_verified_before_cache_and_cached_build_is_offline(self):
        with patch("urllib.request.urlopen", return_value=Response(self.payload)) as network:
            result = sdk.ensure_sdk(cache=self.cache)
        network.assert_called_once()
        self.assertEqual(result.read_bytes(), self.payload)
        with patch("urllib.request.urlopen") as network:
            self.assertEqual(sdk.ensure_sdk(cache=self.cache, offline=True), result)
        network.assert_not_called()

    def test_corrupt_truncated_and_oversized_downloads_never_replace_existing_cache(self):
        target = self.cache / "sdk.tar.gz"
        target.write_bytes(b"old invalid file")
        for data in (b"x" * len(self.payload), self.payload[:-1], self.payload + b"x"):
            with patch("urllib.request.urlopen", return_value=Response(data)):
                with self.assertRaises(RuntimeError):
                    sdk.ensure_sdk(cache=self.cache)
            self.assertEqual(target.read_bytes(), b"old invalid file")
            self.assertFalse(list(self.cache.glob("*.download")))

    def test_local_override_is_verified_and_never_falls_back_to_network(self):
        target = self.cache / "explicit.tar.gz"
        target.write_bytes(self.payload)
        with patch("urllib.request.urlopen") as network:
            self.assertEqual(sdk.ensure_sdk(target), target)
            target.write_bytes(b"bad")
            with self.assertRaisesRegex(RuntimeError, "SHA-256"):
                sdk.ensure_sdk(target)
        network.assert_not_called()

    def test_missing_offline_cache_fails(self):
        with patch("urllib.request.urlopen") as network, self.assertRaisesRegex(RuntimeError, "not cached"):
            sdk.ensure_sdk(cache=self.cache, offline=True)
        network.assert_not_called()

    def test_manifest_agrees_with_link_guard(self):
        spec = importlib.util.spec_from_file_location("guard", SCRIPTS / "dynamic_tls_guard.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        manifest = json.loads((SCRIPTS.parent / "sdk.lock.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["sha256"], module.SDK_SHA256)


if __name__ == "__main__":
    unittest.main()
