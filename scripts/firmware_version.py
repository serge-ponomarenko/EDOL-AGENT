"""Shared firmware version and Git provenance for builds and releases."""

from pathlib import Path
import re
import subprocess

if "Import" in globals():
    Import("env")
    PROJECT = Path(env.subst("$PROJECT_DIR"))
else:
    PROJECT = Path(__file__).resolve().parents[1]


def version(project=PROJECT):
    value = (project / "VERSION").read_text(encoding="ascii").strip()
    if not re.fullmatch(r"(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)", value, flags=re.ASCII):
        raise ValueError("VERSION must contain a stable major.minor.patch version")
    return value


def provenance(project=PROJECT):
    def git(*args):
        return subprocess.check_output(
            ["git", "-c", "safe.directory=" + project.as_posix(), "-C", str(project), *args],
            text=True).strip()
    return {"version": version(project), "source_commit": git("rev-parse", "HEAD"),
            "source_dirty": bool(git("status", "--porcelain", "--untracked-files=all"))}


def install(environment):
    identity = provenance()
    commit = identity["source_commit"] + ("-dirty" if identity["source_dirty"] else "")
    environment.Append(CPPDEFINES=[
        ("EDOL_AGENT_VERSION", '\\"' + identity["version"] + '\\"'),
        ("EDOL_AGENT_SOURCE_COMMIT", '\\"' + commit + '\\"')])


if "Import" in globals():
    install(env)
