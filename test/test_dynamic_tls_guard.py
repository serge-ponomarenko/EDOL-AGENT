"""Offline negative controls for the dynamic TLS build guard."""

import importlib.util
from pathlib import Path
import tempfile
import unittest

SPEC = importlib.util.spec_from_file_location(
    "dynamic_tls_guard", Path(__file__).resolve().parents[1] / "scripts/dynamic_tls_guard.py"
)
GUARD = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(GUARD)


class DynamicTlsGuardTest(unittest.TestCase):
    def test_missing_or_wrong_sdk_is_rejected(self):
        with tempfile.TemporaryDirectory() as temporary:
            framework = Path(temporary)
            archive = framework / "sdk.tar.gz"
            with self.assertRaisesRegex(RuntimeError, "SHA-256 mismatch"):
                GUARD.check_sdk(archive, framework)
            archive.write_bytes(b"wrong SDK")
            with self.assertRaisesRegex(RuntimeError, "SHA-256 mismatch"):
                GUARD.check_sdk(archive, framework)

    def test_dio_config_requires_all_exact_settings(self):
        config = b"\n".join((b"#define CONFIG_ESPTOOLPY_FLASHMODE_DIO 1",
                             b"#define CONFIG_MBEDTLS_HAVE_TIME 1",
                             b"#define CONFIG_MBEDTLS_HAVE_TIME_DATE 1",
                             b"#define CONFIG_MBEDTLS_DYNAMIC_BUFFER 1",
                             b"#define CONFIG_MBEDTLS_SSL_IN_CONTENT_LEN 16384",
                             b"#define CONFIG_MBEDTLS_SSL_OUT_CONTENT_LEN 16384"))
        GUARD.check_dio_config(config)
        wrong_mode = config.replace(b"FLASHMODE_DIO 1", b"FLASHMODE_DIO 0")
        with self.assertRaisesRegex(RuntimeError, "DIO configuration mismatch"):
            GUARD.check_dio_config(wrong_mode)
        wrong_length = config.replace(b"OUT_CONTENT_LEN 16384", b"OUT_CONTENT_LEN 4096")
        with self.assertRaisesRegex(RuntimeError, "DIO configuration mismatch"):
            GUARD.check_dio_config(wrong_length)

        for setting in (b"#define CONFIG_MBEDTLS_HAVE_TIME 1",
                        b"#define CONFIG_MBEDTLS_HAVE_TIME_DATE 1"):
            missing_setting = config.replace(setting, b"")
            with self.assertRaisesRegex(RuntimeError, "DIO configuration mismatch"):
                GUARD.check_dio_config(missing_setting)

    def test_compiled_date_stubs_and_missing_helper_are_rejected(self):
        good = "\n".join((
            "40001000 00000028 T mbedtls_x509_time_is_past",
            "40001100 00000028 T mbedtls_x509_time_is_future",
            "40001200 00000018 T mbedtls_platform_gmtime_r"))
        GUARD.check_date_symbols(good)
        for name in ("mbedtls_x509_time_is_past", "mbedtls_x509_time_is_future"):
            stubbed = good.replace("00000028 T " + name, "00000006 T " + name)
            with self.assertRaisesRegex(RuntimeError, "missing or no-op"):
                GUARD.check_date_symbols(stubbed)
        no_helper = "\n".join(good.splitlines()[:2])
        with self.assertRaisesRegex(RuntimeError, "no UTC helper"):
            GUARD.check_date_symbols(no_helper)


if __name__ == "__main__":
    unittest.main()
