#!/usr/bin/env python3
"""
Lease git clones from a pool, so each agent task gets its own clone.

Usage:
    ws new [name] [--project P]   # lease a clone, print its path (last line)
    ws done [path] [--force]      # release a clone back to the pool
    ws ls                         # show the pool
    ws sweep [--dry-run]          # release clones whose PRs all merged/closed

Clones live in ~/workspaces/pool/<project>-<n>. A lease is a small JSON file
inside the clone's .git folder, so it never shows up in diffs.

`ws new` takes a free clone and resets it to the latest trunk. When none is
free, it clones a fresh one, copies .env from ~/projects/<project> and runs
the project's setup (the same steps as new_workspace). Setup output goes to
stderr, so stdout's last line is always the path.

`--hook` reads Claude Code's WorktreeCreate / WorktreeRemove JSON from stdin.
That makes `claude -w`, EnterWorktree and subagent worktree isolation use pool
clones instead of git worktrees.

Stdlib only and Python 3.9 compatible, because agents run it with whatever
python3 is first on PATH.
"""

from __future__ import annotations

import argparse
import datetime
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Dict, List, Optional

PROJECTS_DIR = Path.home() / "projects"
POOL_DIR = Path.home() / "workspaces" / "pool"
LEASE = "ws-lease.json"
COPY_ALLOWLIST = [".env"]
# A source checkout we can copy .env from and read origin of, when it isn't in
# ~/projects.
EXTRA_SOURCES = {"dotfiles": Path.home() / "dotfiles", "notes": Path.home() / "notes"}


def log(message: str) -> None:
    print(message, file=sys.stderr)


def git(args: List[str], cwd: Path, check: bool = True) -> str:
    result = subprocess.run(
        ["git", *args], cwd=cwd, capture_output=True, text=True
    )
    if check and result.returncode != 0:
        raise SystemExit(
            f"error: git {' '.join(args)} failed in {cwd}:\n{result.stderr.strip()}"
        )
    return result.stdout.strip()


def run_setup(cmd: List[str], cwd: Path) -> None:
    log(f"$ {' '.join(cmd)}  (cwd={cwd})")
    # Setup tools print to stdout. Send it to stderr, so our stdout stays
    # just the path.
    subprocess.run(cmd, cwd=cwd, check=True, stdout=sys.stderr)


# ---------------------------------------------------------------------------
# Pool bookkeeping
# ---------------------------------------------------------------------------


def lease_path(clone: Path) -> Path:
    return clone / ".git" / LEASE


def read_lease(clone: Path) -> Optional[Dict[str, str]]:
    try:
        return json.loads(lease_path(clone).read_text())
    except (OSError, ValueError):
        return None


def clones(project: Optional[str] = None) -> List[Path]:
    if not POOL_DIR.is_dir():
        return []
    found = []
    for path in sorted(POOL_DIR.iterdir(), key=_clone_sort_key):
        name, _, index = path.name.rpartition("-")
        if (path / ".git").is_dir() and index.isdigit():
            if project is None or name == project:
                found.append(path)
    return found


def _clone_sort_key(path: Path):
    name, _, index = path.name.rpartition("-")
    return (name, int(index) if index.isdigit() else 0)


def project_of(clone: Path) -> str:
    return clone.name.rpartition("-")[0]


def source_repo(project: str) -> Optional[Path]:
    path = EXTRA_SOURCES.get(project, PROJECTS_DIR / project)
    return path if path.is_dir() else None


def repo_root(path: Path) -> Optional[Path]:
    result = subprocess.run(
        ["git", "rev-parse", "--show-toplevel"],
        cwd=path,
        capture_output=True,
        text=True,
    )
    return Path(result.stdout.strip()) if result.returncode == 0 else None


def infer_project(cwd: Path) -> str:
    """The project of the repo at cwd, named after its origin repo."""
    root = repo_root(cwd)
    if root is None:
        raise SystemExit(f"error: {cwd} is not in a git repo, pass --project")
    if root.parent == POOL_DIR:
        return project_of(root)
    url = git(["remote", "get-url", "origin"], root, check=False)
    if not url:
        raise SystemExit(f"error: {root} has no origin remote, pass --project")
    return re.sub(r"\.git$", "", url.rstrip("/")).rsplit("/", 1)[-1].split(":")[-1]


def trunk(clone: Path) -> str:
    ref = git(["symbolic-ref", "--short", "refs/remotes/origin/HEAD"], clone, check=False)
    if ref.startswith("origin/"):
        return ref[len("origin/") :]
    git(["remote", "set-head", "origin", "--auto"], clone, check=False)
    ref = git(["symbolic-ref", "--short", "refs/remotes/origin/HEAD"], clone, check=False)
    return ref[len("origin/") :] if ref.startswith("origin/") else "main"


def dirty(clone: Path) -> bool:
    return bool(git(["status", "--porcelain"], clone))


def unpushed(clone: Path) -> List[str]:
    """Local commits that no remote branch has."""
    out = git(["log", "--branches", "--not", "--remotes", "--format=%h %s"], clone)
    return [line for line in out.splitlines() if line]


def local_branches(clone: Path) -> List[str]:
    out = git(["for-each-ref", "--format=%(refname:short)", "refs/heads"], clone)
    return [line for line in out.splitlines() if line]


def reset_to_trunk(clone: Path) -> None:
    branch = trunk(clone)
    git(["fetch", "--quiet", "--prune", "origin"], clone)
    git(["switch", "--quiet", "--detach", f"origin/{branch}"], clone)
    for name in local_branches(clone):
        git(["branch", "--quiet", "-D", name], clone)
    # Untracked files only. Ignored ones (.env, .venv, node_modules, build
    # caches) stay, because they make the next lease fast.
    git(["clean", "--quiet", "-fd"], clone)


# ---------------------------------------------------------------------------
# Commands
# ---------------------------------------------------------------------------


def new_clone(project: str) -> Path:
    source = source_repo(project)
    if source is None:
        raise SystemExit(
            f"error: no source checkout for {project!r} in {PROJECTS_DIR},"
            " so we can't find its origin or .env"
        )
    url = git(["remote", "get-url", "origin"], source)
    taken = {int(c.name.rpartition("-")[2]) for c in clones(project)}
    index = next(i for i in range(1, len(taken) + 2) if i not in taken)
    dest = POOL_DIR / f"{project}-{index}"
    POOL_DIR.mkdir(parents=True, exist_ok=True)
    log(f"pool has no free {project} clone, cloning {dest}")
    subprocess.run(["git", "clone", "--quiet", url, str(dest)], check=True, stdout=sys.stderr)
    for item in COPY_ALLOWLIST:
        src = source / item
        if src.is_file():
            shutil.copy2(src, dest / item)
            log(f"copied {item}")
    setup(project, dest)
    return dest


def setup(project: str, dest: Path) -> None:
    # Same bootstrap steps as new_workspace (see its comments for why each
    # one is needed). Imported lazily so `ws` works without the package.
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    try:
        from pybayov.cato import new_workspace
    except ImportError:
        log("warning: pybayov not importable, skipping setup")
        return
    steps = {"haka": new_workspace.setup_haka, "frontend": new_workspace.setup_frontend}
    if project in steps:
        # new_workspace.run prints commands to stdout.
        stdout = sys.stdout
        sys.stdout = sys.stderr
        try:
            steps[project](dest)
        finally:
            sys.stdout = stdout


def cmd_new(name: Optional[str], project: Optional[str], cwd: Path) -> Path:
    project = project or infer_project(cwd)
    clone = None
    for candidate in clones(project):
        if read_lease(candidate) is not None:
            continue
        if dirty(candidate) or unpushed(candidate):
            log(f"skipping {candidate}: free but has local changes, check it by hand")
            continue
        clone = candidate
        break
    if clone is None:
        clone = new_clone(project)
    reset_to_trunk(clone)
    now = datetime.datetime.now().isoformat(timespec="seconds")
    lease = {"name": name or clone.name, "leased_at": now, "pid": str(os.getppid())}
    lease_path(clone).write_text(json.dumps(lease) + "\n")
    log(f"leased {clone} as {lease['name']!r} at origin/{trunk(clone)}")
    return clone


def cmd_done(path: Path, force: bool) -> None:
    clone = repo_root(path)
    if clone is None or clone.parent != POOL_DIR:
        raise SystemExit(f"error: {path} is not a pool clone in {POOL_DIR}")
    if not force:
        problems = []
        if dirty(clone):
            problems.append("uncommitted changes:\n" + git(["status", "--short"], clone))
        commits = unpushed(clone)
        if commits:
            problems.append("commits no remote has:\n" + "\n".join(commits))
        if problems:
            raise SystemExit(
                f"error: not releasing {clone}, it has\n" + "\n".join(problems)
                + "\nPush or drop them first, or pass --force to discard them."
            )
    reset_to_trunk(clone)
    lease_path(clone).unlink(missing_ok=True)
    log(f"released {clone}")


def pr_states(clone: Path, branches: List[str]) -> Dict[str, str]:
    """Each branch's PR state: open, merged, closed or none."""
    url = git(["remote", "get-url", "origin"], clone)
    slug = re.sub(r"\.git$", "", url.rstrip("/"))
    owner, repo = re.split(r"[:/]", slug)[-2:]
    states = {}
    for branch in branches:
        out = subprocess.run(
            [
                "gh", "api",
                f"repos/{owner}/{repo}/pulls?head={owner}:{branch}&state=all",
                "--jq", "[.[] | if .merged_at then \"merged\" else .state end] | first // \"none\"",
            ],
            capture_output=True,
            text=True,
        )
        states[branch] = out.stdout.strip() or "unknown"
    return states


def cmd_ls() -> None:
    rows = []
    for clone in clones():
        lease = read_lease(clone)
        head = git(["rev-parse", "--abbrev-ref", "HEAD"], clone, check=False)
        rows.append(
            (
                clone.name,
                lease["name"] if lease else "-",
                lease["leased_at"] if lease else "free",
                head if head != "HEAD" else "(trunk)",
                "dirty" if dirty(clone) else "",
            )
        )
    if not rows:
        print(f"pool is empty ({POOL_DIR})")
        return
    widths = [max(len(r[i]) for r in rows) for i in range(5)]
    for row in rows:
        print("  ".join(cell.ljust(width) for cell, width in zip(row, widths)).rstrip())


def cmd_sweep(dry_run: bool) -> None:
    for clone in clones():
        lease = read_lease(clone)
        if lease is None:
            continue
        if dirty(clone) or unpushed(clone):
            log(f"keep {clone.name}: local changes")
            continue
        branches = local_branches(clone)
        states = pr_states(clone, branches)
        if any(state not in {"merged", "closed"} for state in states.values()):
            log(f"keep {clone.name}: {states}")
            continue
        if not branches:
            leased = datetime.datetime.fromisoformat(lease["leased_at"])
            if datetime.datetime.now() - leased < datetime.timedelta(days=1):
                log(f"keep {clone.name}: leased today, no branch yet")
                continue
        log(f"{'would release' if dry_run else 'release'} {clone.name}: {states or 'no branches'}")
        if not dry_run:
            cmd_done(clone, force=False)


def main() -> int:
    parser = argparse.ArgumentParser(prog="ws", description=__doc__.split("\n\n")[1])
    sub = parser.add_subparsers(dest="command", required=True)
    new = sub.add_parser("new", help="lease a clone and print its path")
    new.add_argument("name", nargs="?")
    new.add_argument("--project")
    new.add_argument("--hook", action="store_true", help="read WorktreeCreate JSON")
    done = sub.add_parser("done", help="release a clone")
    done.add_argument("path", nargs="?")
    done.add_argument("--force", action="store_true")
    done.add_argument("--hook", action="store_true", help="read WorktreeRemove JSON")
    sub.add_parser("ls", help="show the pool")
    sweep = sub.add_parser("sweep", help="release clones whose PRs all merged")
    sweep.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    if args.command == "new":
        name, cwd = args.name, Path.cwd()
        if args.hook:
            event = json.load(sys.stdin)
            name, cwd = event.get("name") or name, Path(event.get("cwd") or cwd)
        print(cmd_new(name, args.project, cwd))
    elif args.command == "done":
        path = Path(args.path) if args.path else Path.cwd()
        if args.hook:
            path = Path(json.load(sys.stdin)["worktree_path"])
        cmd_done(path.expanduser().resolve(), args.force)
    elif args.command == "ls":
        cmd_ls()
    elif args.command == "sweep":
        cmd_sweep(args.dry_run)
    return 0


if __name__ == "__main__":
    sys.exit(main())
