"""Require a nonempty module docstring in every repository Python file."""

import ast
import os
import subprocess
import sys
from pathlib import Path


def main() -> int:
    """Report Python files that cannot be parsed or lack a module docstring."""
    root = Path(__file__).resolve().parents[2]
    # Include new files before staging them, and respect Git's ignore rules.
    listed = subprocess.check_output(
        ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard", "*.py"],
        cwd=root,
    )
    checked = 0
    failed = False
    for raw_path in sorted(set(listed.split(b"\0")) - {b""}):
        relative_path = os.fsdecode(raw_path)
        path = root / relative_path
        try:
            source = path.read_bytes()
            module = ast.parse(source, filename=relative_path)
        except FileNotFoundError:
            # A tracked file can be deleted in the working tree before staging.
            continue
        except (OSError, SyntaxError) as exc:
            print(
                f"{relative_path}: cannot check module docstring ({exc})",
                file=sys.stderr,
            )
            failed = True
            continue
        checked += 1
        if not (ast.get_docstring(module) or "").strip():
            print(f"{relative_path}: add a nonempty module docstring", file=sys.stderr)
            failed = True

    if not failed:
        print(f"Module docstrings checked in {checked} Python files.")
    return int(failed)


if __name__ == "__main__":
    sys.exit(main())
