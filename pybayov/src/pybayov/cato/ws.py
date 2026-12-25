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

Picking and leasing a clone happens under a lock on pool/.lock, so parallel
`ws new` calls (e.g. several subagents with worktree isolation) never get the
same clone. A fresh clone is built in pool/.build-<project>-<n> and only gets
its final name once setup succeeds, so a half-built clone is never handed out.

`--hook` reads Claude Code's WorktreeCreate / WorktreeRemove JSON from stdin.
That makes `claude -w`, EnterWorktree and subagent worktree isolation use pool
clones instead of git worktrees.

Stdlib only and Python 3.9 compatible, because agents run it with whatever
python3 is first on PATH.
"""

from __future__ import annotations

import argparse
import contextlib
import datetime
import fcntl
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Dict, Iterator, List, Optional, Tuple

PROJECTS_DIR = Path.home() / "projects"
POOL_DIR = Path.home() / "workspaces" / "pool"
LEASE = "ws-lease.json"
COPY_ALLOWLIST = [".env"]
# A project name becomes a folder name in the pool, so keep it to plain names.
PROJECT_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")
# Sweep leaves a leased clone alone until nothing has touched its git state for
# this long, so it never resets a clone an agent is still using.
SWEEP_IDLE = datetime.timedelta(days=1)
# A clone whose branches are all pushed but have no PR (or a PR that moved on)
# is released after this long without activity.
SWEEP_IDLE_NO_PR = datetime.timedelta(days=7)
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


@contextlib.contextmanager
def pool_lock() -> Iterator[None]:
    POOL_DIR.mkdir(parents=True, exist_ok=True)
    with open(POOL_DIR / ".lock", "w") as handle:
        fcntl.flock(handle, fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(handle, fcntl.LOCK_UN)


def write_lease(clone: Path, name: Optional[str]) -> Dict[str, str]:
    now = datetime.datetime.now().isoformat(timespec="seconds")
    lease = {"name": name or clone.name, "leased_at": now}
    lease_path(clone).write_text(json.dumps(lease) + "\n")
    return lease


def clones(project: Optional[str] = None) -> List[Path]:
    if not POOL_DIR.is_dir():
        return []
    found = []
    for path in sorted(POOL_DIR.iterdir(), key=_clone_sort_key):
        if path.name.startswith("."):
            continue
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
    # --no-optional-locks: don't rewrite the index, because sweep reads the
    # index's mtime to tell when an agent last used the clone.
    return bool(git(["--no-optional-locks", "status", "--porcelain"], clone))


def stashes(clone: Path) -> List[str]:
    out = git(["stash", "list"], clone)
    return [line for line in out.splitlines() if line]


def unpushed(clone: Path, merged: Tuple[str, ...] = ()) -> List[str]:
    """Local commits that no remote branch has.

    That includes commits on a detached HEAD. A clone is handed out detached at
    trunk, so an agent that commits without making a branch leaves its work
    only on HEAD.

    `merged` names branches whose PR was merged (or closed) at their current
    tip. Their commits count as pushed, because after a squash merge GitHub
    deletes the branch and no remote ref has the original commits anymore.
    """
    current = git(["symbolic-ref", "--quiet", "--short", "HEAD"], clone, check=False)
    tips = []
    if current not in merged:
        tips.append("HEAD")
    tips += [f"refs/heads/{b}" for b in local_branches(clone) if b not in merged]
    if not tips:
        return []
    out = git(
        ["log", *tips, "--not", "--remotes", *[f"refs/heads/{b}" for b in merged],
         "--format=%h %s"],
        clone,
    )
    return [line for line in out.splitlines() if line]


def local_work(clone: Path) -> List[str]:
    """Everything that releasing the clone would throw away."""
    problems = []
    if dirty(clone):
        problems.append("uncommitted changes:\n" + git(["status", "--short"], clone))
    if commits := unpushed(clone):
        problems.append("commits no remote has:\n" + "\n".join(commits))
    if stash := stashes(clone):
        problems.append("stashes:\n" + "\n".join(stash))
    return problems


def local_branches(clone: Path) -> List[str]:
    out = git(["for-each-ref", "--format=%(refname:short)", "refs/heads"], clone)
    return [line for line in out.splitlines() if line]


def reset_to_trunk(clone: Path) -> None:
    """Throw away all local state and check out the latest trunk.

    Callers check local_work() first, unless the user passed --force.
    """
    branch = trunk(clone)
    git(["fetch", "--quiet", "--prune", "origin"], clone)
    git(["switch", "--quiet", "--discard-changes", "--detach", f"origin/{branch}"], clone)
    for name in local_branches(clone):
        git(["branch", "--quiet", "-D", name], clone)
    git(["stash", "clear"], clone)
    # Untracked files only. Ignored ones (.env, .venv, node_modules, build
    # caches) stay, because they make the next lease fast.
    git(["clean", "--quiet", "-fd"], clone)


# ---------------------------------------------------------------------------
# Commands
# ---------------------------------------------------------------------------


def reserve_build_dir(project: str) -> Path:
    """Pick the next free clone number and claim it with a build folder.

    Called under pool_lock. The build folder holds the number until the clone
    is ready, so a parallel `ws new` picks the next one.
    """
    taken = set()
    for path in POOL_DIR.iterdir():
        name, _, index = path.name.removeprefix(".build-").rpartition("-")
        if name == project and index.isdigit():
            taken.add(int(index))
    index = next(i for i in range(1, len(taken) + 2) if i not in taken)
    build = POOL_DIR / f".build-{project}-{index}"
    build.mkdir()
    return build


def build_clone(project: str, build: Path, name: Optional[str]) -> Path:
    """Clone and set up a new clone in its build folder, then move it in place.

    On any failure we delete the build folder, so the pool never holds a
    half-built clone.
    """
    dest = POOL_DIR / build.name.removeprefix(".build-")
    try:
        source = source_repo(project)
        if source is None:
            raise SystemExit(
                f"error: no source checkout for {project!r} in {PROJECTS_DIR},"
                " so we can't find its origin or .env"
            )
        url = git(["remote", "get-url", "origin"], source)
        log(f"pool has no free {project} clone, cloning {dest}")
        subprocess.run(
            ["git", "clone", "--quiet", url, str(build)], check=True, stdout=sys.stderr
        )
        # Same starting state as a reused clone: detached at trunk, no branches.
        reset_to_trunk(build)
        for item in COPY_ALLOWLIST:
            src = source / item
            if src.is_file():
                shutil.copy2(src, build / item)
                log(f"copied {item}")
        setup(project, build)
        write_lease(build, name)
        build.rename(dest)
    except BaseException:
        log(f"setup of {dest} failed, removing {build}")
        shutil.rmtree(build, ignore_errors=True)
        raise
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


def claim_free(project: str, name: Optional[str]) -> Optional[Path]:
    """Lease the first free clone that holds no local work. Under pool_lock."""
    for candidate in clones(project):
        if read_lease(candidate) is not None:
            continue
        try:
            problems = local_work(candidate)
        except SystemExit as exc:
            log(f"skipping {candidate}: {exc}")
            continue
        if problems:
            log(f"skipping {candidate}: free but has local work, check it by hand")
            continue
        write_lease(candidate, name)
        return candidate
    return None


def cmd_new(name: Optional[str], project: Optional[str], cwd: Path) -> Path:
    project = project or infer_project(cwd)
    if not PROJECT_RE.fullmatch(project):
        raise SystemExit(f"error: {project!r} is not a plain project name")
    with pool_lock():
        clone = claim_free(project, name)
        build = reserve_build_dir(project) if clone is None else None
    if build is not None:
        clone = build_clone(project, build, name)
    else:
        try:
            reset_to_trunk(clone)
        except BaseException:
            lease_path(clone).unlink(missing_ok=True)
            raise
    log(f"leased {clone} as {name or clone.name!r} at origin/{trunk(clone)}")
    return clone


def cmd_done(path: Path, force: bool) -> None:
    clone = repo_root(path)
    if clone is None or clone.parent != POOL_DIR:
        raise SystemExit(f"error: {path} is not a pool clone in {POOL_DIR}")
    if not force and (problems := local_work(clone)):
        raise SystemExit(
            f"error: not releasing {clone}, it has\n" + "\n".join(problems)
            + "\nPush or drop them first, or pass --force to discard them."
        )
    release(clone)


def release(clone: Path) -> None:
    reset_to_trunk(clone)
    lease_path(clone).unlink(missing_ok=True)
    log(f"released {clone}")


def pr_states(clone: Path, branches: List[str]) -> Dict[str, str]:
    """Each branch's latest PR state: open, merged, closed, none or unknown.

    A merged or closed PR whose head isn't the local branch tip counts as
    "moved", because the branch name was reused or has newer commits. That
    keeps an old PR for the same branch name (or for `main`) from looking
    finished.
    """
    url = git(["remote", "get-url", "origin"], clone)
    slug = re.sub(r"\.git$", "", url.rstrip("/"))
    owner, repo = re.split(r"[:/]", slug)[-2:]
    states = {}
    for branch in branches:
        tip = git(["rev-parse", f"refs/heads/{branch}"], clone)
        out = subprocess.run(
            [
                "gh", "api",
                f"repos/{owner}/{repo}/pulls?head={owner}:{branch}&state=all",
                "--jq",
                '[.[] | "\\(if .merged_at then "merged" else .state end) \\(.head.sha)"]'
                ' | first // "none -"',
            ],
            capture_output=True,
            text=True,
        )
        state, _, sha = out.stdout.strip().partition(" ")
        if out.returncode != 0 or not state:
            state = "unknown"
        elif state in {"merged", "closed"} and sha != tip:
            state = "moved"
        states[branch] = state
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


def idle_for(clone: Path) -> datetime.timedelta:
    """Time since anything touched the clone's git state (or its lease)."""
    git_dir = clone / ".git"
    paths = [git_dir / "index", git_dir / "HEAD", git_dir / "logs" / "HEAD", lease_path(clone)]
    latest = max(p.stat().st_mtime for p in paths if p.exists())
    return datetime.datetime.now() - datetime.datetime.fromtimestamp(latest)


def sweep_one(clone: Path, dry_run: bool) -> None:
    if read_lease(clone) is None:
        return
    # Before any git command, because those can touch the files idle_for reads.
    idle = idle_for(clone)
    if idle < SWEEP_IDLE:
        log(f"keep {clone.name}: used {idle.days}d {idle.seconds // 3600}h ago")
        return
    if dirty(clone) or stashes(clone):
        log(f"keep {clone.name}: uncommitted changes or stashes")
        return
    main = trunk(clone)
    branches = [b for b in local_branches(clone) if b != main]
    states = pr_states(clone, branches)
    finished = tuple(b for b, s in states.items() if s in {"merged", "closed"})
    if unpushed(clone, merged=finished):
        log(f"keep {clone.name}: commits no remote has")
        return
    if any(s in {"open", "unknown"} for s in states.values()):
        log(f"keep {clone.name}: {states}")
        return
    if len(finished) < len(branches) and idle < SWEEP_IDLE_NO_PR:
        log(f"keep {clone.name}: pushed, no finished PR yet {states}")
        return
    log(f"{'would release' if dry_run else 'release'} {clone.name}: {states or 'no branches'}")
    if not dry_run:
        release(clone)


def cmd_sweep(dry_run: bool) -> None:
    for clone in clones():
        # One broken clone (or no network) must not stop the rest.
        try:
            sweep_one(clone, dry_run)
        except (Exception, SystemExit) as exc:
            log(f"keep {clone.name}: {exc}")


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
