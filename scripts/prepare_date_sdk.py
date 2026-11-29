"""Rebuild only the pinned SDK X.509 date objects in a separate archive."""

import argparse
import hashlib
import io
import json
from pathlib import Path
import shutil
import subprocess
import tarfile
import tempfile

BASE_SHA256 = "0128f8b5c65d07d2c6ff95fc926ee1b9d439959ca1522a75eabb141d3e79a594"
DIO_CONFIG = "dio_qspi/include/sdkconfig.h"
SOURCE_HASHES = {
    "x509.c": "6621c6933be9448391c2935e1a868c96dcdb05841a0c22a59eb25302b2de7aaf",
    "platform_util.c": "1cdcfdf0f75331aabe0770af6722f1a84180677ea20b08f58e58b11e1700fc6e",
}


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def run(arguments):
    subprocess.run(list(map(str, arguments)), check=True)


def check_source_core(archive, sdk):
    with tarfile.open(archive, "r:gz") as baseline:
        for name in (DIO_CONFIG, "lib/libmbedx509.a", "lib/libmbedcrypto.a"):
            expected = baseline.extractfile("sdk/esp32/" + name).read()
            if (sdk / name).read_bytes() != expected:
                raise RuntimeError("Source core differs from pinned SDK: " + name)


def prepare(archive, source, core, output):
    if digest(archive) != BASE_SHA256:
        raise RuntimeError("Unexpected baseline SDK archive")
    for name, expected in SOURCE_HASHES.items():
        if digest(source / "library" / name) != expected:
            raise RuntimeError("Unexpected pinned vendor source: " + name)
    if output.exists():
        raise RuntimeError("Output already exists; never overwrite an SDK")
    sdk = core / "packages/framework-arduinoespressif32/tools/sdk/esp32"
    check_source_core(archive, sdk)
    tools = core / "packages/toolchain-xtensa-esp32/bin"
    suffix = ".exe" if (tools / "xtensa-esp32-elf-gcc.exe").exists() else ""
    compiler = tools / ("xtensa-esp32-elf-gcc" + suffix)
    ar = tools / ("xtensa-esp32-elf-ar" + suffix)
    prefix = "sdk/esp32/"
    with tempfile.TemporaryDirectory(prefix="edol-date-") as temporary:
        work = Path(temporary)
        config = (sdk / DIO_CONFIG).read_bytes()
        config += b"\n#define CONFIG_MBEDTLS_HAVE_TIME_DATE 1\n"
        (work / "sdkconfig.h").write_bytes(config)
        includes = [work, source / "library", sdk / "include/mbedtls/port/include",
                    sdk / "include/mbedtls/mbedtls/include"]
        includes += sorted(p for p in (sdk / "include").rglob("include") if p.is_dir())
        flags = ["-mlongcalls", "-mtext-section-literals", "-ffunction-sections",
                 "-fdata-sections", "-fstrict-volatile-bitfields", "-Os", "-g",
                 "-std=gnu99", "-DESP_PLATFORM", "-D_POSIX_THREAD_SAFE_FUNCTIONS=200809L",
                 '-DMBEDTLS_CONFIG_FILE="mbedtls/esp_config.h"']
        flags += ["-I" + str(p) for p in includes]
        replacements = {prefix + DIO_CONFIG: config}
        for filename, library in [("x509.c", "libmbedx509.a"),
                                  ("platform_util.c", "libmbedcrypto.a")]:
            obj = work / (filename + ".obj")
            run([compiler] + flags + ["-c", source / "library" / filename, "-o", obj])
            target = work / library
            shutil.copyfile(sdk / "lib" / library, target)
            run([ar, "r", target, obj])
            replacements[prefix + "lib/" + library] = target.read_bytes()
        output.parent.mkdir(parents=True, exist_ok=True)
        with (output.open("xb") as destination,
              tarfile.open(archive, "r:gz") as original,
              tarfile.open(fileobj=destination, mode="w:gz") as fixed):
            for member in original:
                if member.name in replacements:
                    continue
                fixed.addfile(member, original.extractfile(member) if member.isfile() else None)
            for name, data in replacements.items():
                member = tarfile.TarInfo(name)
                member.mode = 0o644
                member.size = len(data)
                fixed.addfile(member, io.BytesIO(data))
    print(json.dumps({"archive": str(output), "sha256": digest(output),
                      "rebuilt_sources": SOURCE_HASHES, "date_enforcement": True}, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for option in ("sdk", "source", "source-core", "output"):
        parser.add_argument("--" + option, required=True, type=Path)
    args = parser.parse_args()
    prepare(args.sdk.resolve(), args.source.resolve(), args.source_core.resolve(), args.output.resolve())
