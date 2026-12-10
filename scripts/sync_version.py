#!/usr/bin/env python3
"""Sync Cargo.toml package.version from setuptools_scm (git tags).

Maturin embeds the version from Cargo.toml when pyproject.toml uses
dynamic = ["version"]. Run this before maturin build/publish in CI.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

from setuptools_scm import get_version

ROOT = Path(__file__).resolve().parents[1]
CARGO_TOML = ROOT / "Cargo.toml"
VERSION_RE = re.compile(
    r'^version\s*=\s*"[^"]*"',
    re.MULTILINE,
)
# PEP 440 public version with optional pre/dev segment, no local (+...).
_PEP440_PUBLIC = re.compile(
    r"^(\d+(?:\.\d+){1,2})"
    r"(?:(a|b|rc)(\d+)|(?:\.dev)(\d+))?$"
)


def pep440_to_cargo(version: str) -> str:
    """Map a PEP 440 version to a Cargo SemVer string.

    Examples: 1.0.3 -> 1.0.3, 1.0.3rc1 -> 1.0.3-rc1, 1.0.3.dev2 -> 1.0.3-dev2
    """
    public = version.split("+", 1)[0]
    match = _PEP440_PUBLIC.fullmatch(public)
    if not match:
        raise ValueError(
            f"Cannot convert setuptools_scm version {version!r} to Cargo SemVer"
        )
    base, pre_letter, pre_num, dev_num = match.groups()
    if pre_letter is not None:
        return f"{base}-{pre_letter}{pre_num}"
    if dev_num is not None:
        return f"{base}-dev{dev_num}"
    return base


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--expect",
        help="Fail unless setuptools_scm version equals this value "
        "(e.g. release tag with leading 'v' stripped).",
    )
    args = parser.parse_args()

    version = get_version(root=ROOT)
    if args.expect is not None and version != args.expect:
        print(
            f"Version mismatch: setuptools_scm={version!r} expected={args.expect!r}",
            file=sys.stderr,
        )
        return 1

    try:
        cargo_version = pep440_to_cargo(version)
    except ValueError as exc:
        print(exc, file=sys.stderr)
        return 1

    text = CARGO_TOML.read_text(encoding="utf-8")
    if not VERSION_RE.search(text):
        print(f"No package version field found in {CARGO_TOML}", file=sys.stderr)
        return 1

    updated = VERSION_RE.sub(f'version = "{cargo_version}"', text, count=1)
    CARGO_TOML.write_text(updated, encoding="utf-8")
    if cargo_version != version:
        print(f"Synced Cargo.toml version to {cargo_version} (from PEP 440 {version})")
    else:
        print(f"Synced Cargo.toml version to {cargo_version}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
