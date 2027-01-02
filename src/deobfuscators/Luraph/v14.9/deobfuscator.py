#!/usr/bin/env python3
"""Standalone command-line entrypoint for the Luraph v14.9 deobfuscator.

The implementation and its shared support code are vendored under ``_engine/``
so this folder does not depend on a sibling checkout of the bot repository.
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path


ENGINE_ROOT = Path(__file__).resolve().parent / "_engine"
ENGINE_CLI = ENGINE_ROOT / "cli.py"


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if not ENGINE_CLI.is_file():
        print(
            f"Bundled Luraph engine is incomplete: missing {ENGINE_CLI}",
            file=sys.stderr,
        )
        return 2

    # Keep this version-specific entrypoint pinned to v14.9 even if a caller
    # passes a conflicting --engine option.
    command = [sys.executable, str(ENGINE_CLI), *args, "--engine", "14.9"]
    return subprocess.run(command, check=False).returncode


if __name__ == "__main__":
    raise SystemExit(main())
