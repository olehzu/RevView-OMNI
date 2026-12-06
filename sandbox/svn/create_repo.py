"""Create the local SVN sandbox repository with Synthetic Data (CO-sandbox-development).

The layout follows what Sumalee has shown (for example
``tools/shared/branches/TKT-…``): each ``<category>/<platform>`` has a ``trunk`` and
a ``branches`` folder, and a ticket's branch is a real SVN copy of the trunk followed
by real commits, so Revisions, logs, and diffs are genuine SVN output.

Fake tickets:
    TKT-1001  the main path: shared tools, alpha code, alpha tests
    TKT-1002  one Platform only (beta code)
    TKT-1003  no branch at all
    TKT-1004  two branches match, so assembly reports the gap
    TKT-10010 a decoy that must not match TKT-1001

Usage (needs ``svnadmin`` and ``svnmucc`` on PATH, for example Slik Subversion):
    python sandbox/svn/create_repo.py                      # ~/revview-sandbox/svn/repo
    python sandbox/svn/create_repo.py --path D:/svn/repo --force

Nothing here is production content. Standard library only.
"""

import argparse
import os
import shutil
import stat
import subprocess
import tempfile
from pathlib import Path

DEFAULT_PATH = Path.home() / "revview-sandbox" / "svn" / "repo"

# Trunk files per <category>/<platform>.
TRUNKS: dict[str, dict[str, str]] = {
    "tools/shared": {"src/timer.py": "SYNTHETIC_TIMEOUT = 10\n"},
    "code/shared": {"src/config.c": "int synthetic_retries = 3;\n"},
    "code/alpha": {
        "src/scheduler.c": "int synthetic_period_ms = 10;\n",
        "src/scheduler.h": "#define SYNTHETIC_SLOTS 4\n",
    },
    "code/beta": {
        "src/display.c": "int synthetic_brightness = 50;\n",
        "src/unused.c": "/* synthetic unused module */\n",
    },
    "tests/alpha": {"test_scheduler.c": "/* synthetic: expects period 10 */\n"},
}

# Each branch: the roots it is copied into, then one commit per change set.
BRANCHES: list[tuple[str, list[str], list[tuple[str, dict[str, str]]]]] = [
    (
        "TKT-1001-timer-fix",
        ["tools/shared", "code/alpha", "tests/alpha"],
        [
            (
                "TKT-1001 raise the synthetic timeout",
                {"tools/shared:src/timer.py": "SYNTHETIC_TIMEOUT = 20\n"},
            ),
            (
                "TKT-1001 align the alpha scheduler",
                {
                    "code/alpha:src/scheduler.c": "int synthetic_period_ms = 20;\n",
                    "code/alpha:src/scheduler.h": "#define SYNTHETIC_SLOTS 8\n",
                },
            ),
            (
                "TKT-1001 update the scheduler test",
                {
                    "tests/alpha:test_scheduler.c": "/* synthetic: expects period 20 */\n"
                },
            ),
        ],
    ),
    (
        "TKT-1002-beta-cleanup",
        ["code/beta"],
        [
            (
                "TKT-1002 dim the synthetic display",
                {"code/beta:src/display.c": "int synthetic_brightness = 40;\n"},
            )
        ],
    ),
    (
        "TKT-1004-attempt-1",
        ["code/shared"],
        [
            (
                "TKT-1004 first attempt",
                {"code/shared:src/config.c": "int synthetic_retries = 4;\n"},
            )
        ],
    ),
    (
        "TKT-1004-attempt-2",
        ["code/shared"],
        [
            (
                "TKT-1004 second attempt",
                {"code/shared:src/config.c": "int synthetic_retries = 5;\n"},
            )
        ],
    ),
    (
        "TKT-10010-docs",
        ["code/beta"],
        [
            (
                "TKT-10010 comment the unused module",
                {
                    "code/beta:src/unused.c": "/* synthetic unused module, documented */\n"
                },
            )
        ],
    ),
]


def run(*args: str) -> None:
    """Run a sandbox setup command and raise if the command fails."""
    subprocess.run(args, check=True, capture_output=True, text=True)


def file_url(path: Path) -> str:
    """Convert a local repository path to the SVN file URL used by the setup script."""
    return "file:///" + path.resolve().as_posix().lstrip("/")


# Made-up SVN authors, so commits never carry the local account name.
SETUP_AUTHOR = "svn.admin"
AUTHORS = {
    "TKT-1001-timer-fix": "j.rivera",
    "TKT-1002-beta-cleanup": "m.chen",
    "TKT-1004-attempt-1": "a.okafor",
    "TKT-1004-attempt-2": "a.okafor",
    "TKT-10010-docs": "s.novak",
}


def mucc(root_url: str, author: str, message: str, actions: list[str]) -> None:
    """Apply a batch of sandbox SVN actions as one commit by the synthetic author."""
    run(
        "svnmucc", "-U", root_url, "--username", author, "--no-auth-cache",
        "-m", message, *actions,
    )


def create(path: Path) -> str:
    """Create a local SVN repository, populate synthetic branches, and return its URL.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    run("svnadmin", "create", str(path))
    root_url = file_url(path)

    with tempfile.TemporaryDirectory() as scratch:
        counter = 0

        def put(content: str, target: str) -> list[str]:
            """Stage a synthetic file and return the SVN actions that upload it."""
            nonlocal counter
            counter += 1
            local = Path(scratch) / f"f{counter}"
            local.write_text(content, encoding="utf-8", newline="\n")
            return ["put", str(local), target]

        actions: list[str] = []
        made: set[str] = set()
        for root, files in TRUNKS.items():
            parts = root.split("/")
            for i in range(1, len(parts) + 1):
                folder = "/".join(parts[:i])
                if folder not in made:
                    actions += ["mkdir", folder]
                    made.add(folder)
            actions += ["mkdir", f"{root}/trunk", "mkdir", f"{root}/branches"]
            for name, content in files.items():
                for folder in _parents(f"{root}/trunk", name):
                    if folder not in made:
                        actions += ["mkdir", folder]
                        made.add(folder)
                actions += put(content, f"{root}/trunk/{name}")
        mucc(root_url, SETUP_AUTHOR, "Create the synthetic trunks", actions)

        for branch, roots, commits in BRANCHES:
            copies: list[str] = []
            for root in roots:
                copies += ["cp", "HEAD", f"{root}/trunk", f"{root}/branches/{branch}"]
            mucc(root_url, SETUP_AUTHOR, f"Create branch {branch}", copies)
            for message, changes in commits:
                edits: list[str] = []
                for key, content in changes.items():
                    root, name = key.split(":")
                    edits += put(content, f"{root}/branches/{branch}/{name}")
                mucc(root_url, AUTHORS[branch], message, edits)
    return root_url


def _parents(base: str, name: str) -> list[str]:
    """The folders between ``base`` and the file ``name``, outermost first."""
    parts = name.split("/")[:-1]
    return [f"{base}/{'/'.join(parts[: i + 1])}" for i in range(len(parts))]


def _clear_read_only(function, path, _error) -> None:  # type: ignore[no-untyped-def]
    """SVN marks stored revisions read-only; Windows then refuses to delete them."""
    os.chmod(path, stat.S_IWRITE)
    function(path)


def main() -> None:
    """Parse the sandbox destination and create or explicitly recreate its repository.
    """
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--path", type=Path, default=DEFAULT_PATH)
    parser.add_argument(
        "--force",
        action="store_true",
        help="delete and recreate an existing repository",
    )
    args = parser.parse_args()

    for tool in ("svnadmin", "svnmucc"):
        if shutil.which(tool) is None:
            raise SystemExit(f"{tool} is not on PATH; install Subversion first.")
    if args.path.exists():
        if not args.force:
            raise SystemExit(f"{args.path} exists; pass --force to recreate it.")
        if not (args.path / "format").exists() or not (args.path / "db").exists():
            raise SystemExit(f"{args.path} is not an SVN repository; not deleting it.")
        shutil.rmtree(args.path, onexc=_clear_read_only)

    url = create(args.path)
    print(f"Created the SVN sandbox at {url}")
    print(f"Set REVVIEW_SVN_URL={url}")


if __name__ == "__main__":
    main()
