"""Fail closed unless the selected firmware uses the verified dynamic TLS SDK."""

import hashlib
import os
from pathlib import Path
import subprocess
import tarfile

SDK_SHA256 = "8846281ce5d930568b407a28b2eb4981d4a805b22b2eb3dbf8666f4baa39b402"
WRAPPERS = ("handshake_client_step", "handshake_server_step", "read", "write",
            "session_reset", "free", "setup", "send_alert_message", "close_notify")
REQUIRED_SYMBOLS = ("handshake_client_step", "read", "write", "free", "setup")
SDK_FILES = ("sdk/esp32/dio_qspi/include/sdkconfig.h", "sdk/esp32/lib/libmbedtls.a",
             "sdk/esp32/lib/libmbedx509.a", "sdk/esp32/lib/libmbedcrypto.a",
             "platformio-build-esp32.py")


def digest(path):
    with open(path, "rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def check_dio_config(contents):
    for setting in (b"#define CONFIG_ESPTOOLPY_FLASHMODE_DIO 1",
                    b"#define CONFIG_MBEDTLS_HAVE_TIME 1",
                    b"#define CONFIG_MBEDTLS_HAVE_TIME_DATE 1",
                    b"#define CONFIG_MBEDTLS_DYNAMIC_BUFFER 1",
                    b"#define CONFIG_MBEDTLS_SSL_IN_CONTENT_LEN 16384",
                    b"#define CONFIG_MBEDTLS_SSL_OUT_CONTENT_LEN 16384"):
        if setting not in contents.splitlines():
            raise RuntimeError("Dynamic SDK DIO configuration mismatch")


def check_sdk(archive, framework):
    if not archive.is_file() or digest(archive) != SDK_SHA256:
        raise RuntimeError("Dynamic TLS SDK archive missing or SHA-256 mismatch")
    with tarfile.open(archive, "r:gz") as sdk:
        for name in SDK_FILES:
            member = sdk.getmember(name)
            if not member.isfile():
                raise RuntimeError("Invalid SDK archive member: " + name)
            contents = sdk.extractfile(member).read()
            installed = framework / "tools" / name
            if not installed.is_file() or hashlib.sha256(contents).hexdigest() != digest(installed):
                raise RuntimeError("Installed dynamic SDK mismatch: " + name)
            if name.endswith("sdkconfig.h"):
                check_dio_config(contents)


def check_date_symbols(symbols):
    sizes = {}
    for line in symbols.splitlines():
        fields = line.split()
        if len(fields) == 4 and fields[2] in ("T", "t"):
            sizes[fields[3]] = int(fields[1], 16)
    for name in ("mbedtls_x509_time_is_past", "mbedtls_x509_time_is_future"):
        # The broken SDK emits a six-byte unconditional zero-return function.
        # The pinned rebuilt archive and a non-stub final symbol are both required.
        if sizes.get(name, 0) < 16:
            raise RuntimeError("X.509 date verification missing or no-op: " + name)
    if "mbedtls_platform_gmtime_r" not in sizes:
        raise RuntimeError("X.509 date verification has no UTC helper")


def install_guard(environment):
    archive_name = os.environ.get("EDOL_AGENT_DYNAMIC_SDK_ARCHIVE")
    core = os.environ.get("PLATFORMIO_CORE_DIR")
    if not archive_name or not core or not os.environ.get("EDOL_AGENT_DYNAMIC_ISOLATED"):
        raise RuntimeError("Use scripts/build_dynamic_tls.py with an isolated PlatformIO core")
    framework = Path(core) / "packages/framework-arduinoespressif32"
    check_sdk(Path(archive_name), framework)
    board = environment.BoardConfig()
    if board.get("build.flash_mode", "dio") != "dio" or board.get("build.arduino.memory_type", "dio_qspi") != "dio_qspi":
        raise RuntimeError("Dynamic TLS build requires DIO dio_qspi")

    def verify_link(source, target, env):
        flags = env.subst("$LINKFLAGS")
        missing = [name for name in WRAPPERS if "--wrap=mbedtls_ssl_" + name not in flags]
        if missing:
            raise RuntimeError("Missing dynamic TLS linker wrappers: " + ", ".join(missing))
        elf = str(target[0])
        nm = str(Path(core) / "packages/toolchain-xtensa-esp32/bin" /
                 ("xtensa-esp32-elf-nm.exe" if os.name == "nt" else "xtensa-esp32-elf-nm"))
        result = subprocess.run([nm, "-S", "--defined-only", elf], check=True, capture_output=True, text=True)
        missing = [name for name in REQUIRED_SYMBOLS if "__wrap_mbedtls_ssl_" + name not in result.stdout]
        if missing:
            raise RuntimeError("Missing dynamic TLS ELF symbols: " + ", ".join(missing))
        check_date_symbols(result.stdout)
        print("Dynamic TLS: wrappers and compiled X.509 date enforcement verified")

    environment.AddPostAction("$BUILD_DIR/${PROGNAME}.elf", verify_link)


if "Import" in globals():
    Import("env")
    install_guard(env)
