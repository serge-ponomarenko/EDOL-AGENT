"""Generate a build-local public CA header only for the explicit secure environment."""

import json
import hashlib
import os
from pathlib import Path
import ssl
import time


def write_trust_header(environment):
    if environment.subst("$PIOENV") not in ("lolin_d32_secure", "lolin_d32_secure_smoke", "lolin_d32_secure_dynamic_smoke", "lolin_d32_secure_public"):
        return
    configured = os.environ.get("EDOL_AGENT_ROOT_CA_FILE")
    source = Path(configured) if configured else Path(__file__).resolve().parents[1] / "include/public-roots.pem"
    if source.stat().st_size > 32768:
        raise RuntimeError("Agent CA bundle exceeds the build limit")
    certificate = source.read_text(encoding="ascii")
    if configured and environment.subst("$PIOENV") in ("lolin_d32_secure_dynamic_smoke", "lolin_d32_secure_public"):
        expected = os.environ.get("EDOL_AGENT_ROOT_CA_SHA256", "").lower()
        actual = hashlib.sha256(certificate.encode("ascii")).hexdigest()
        if len(expected) != 64 or actual != expected:
            raise RuntimeError("Dynamic build requires matching EDOL_AGENT_ROOT_CA_SHA256")
    if "PRIVATE KEY" in certificate:
        raise RuntimeError("Agent trust bundle must contain certificates only")
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    context.load_verify_locations(cadata=certificate)
    output = Path(environment.subst("$BUILD_DIR")) / "generated"
    output.mkdir(parents=True, exist_ok=True)
    (output / "edol_agent_trust.h").write_text(
        "#pragma once\nstatic const char EDOL_AGENT_ROOT_CA[] = "
        + json.dumps(certificate, ensure_ascii=True)
        + ";\nstatic const char EDOL_AGENT_ROOT_CA_SHA256[] = \""
        + hashlib.sha256(certificate.encode("ascii")).hexdigest()
        + "\";\nstatic constexpr long EDOL_AGENT_BUILD_EPOCH = " + str(int(time.time())) + ";\n",
        encoding="ascii",
    )
    environment.Append(CPPPATH=[str(output)])


if "Import" in globals():
    Import("env")
    write_trust_header(env)
