#!/usr/bin/env python3
"""
Run Claude Code sessions on this Mac from another agent (Codex or a dot).

Usage:
    cc-session start <name> --repo R [--tier T] "<task>"   # prints the id
    cc-session list                    # every Claude session, as JSON
    cc-session read <id> [--all]       # Claude's last answer, or all of them
    cc-session send <id> "<message>"   # continue a session
    cc-session stop <id>               # stop it, but keep it for `send`
    cc-session remove <id>             # stop it and release its clone

A work repo (haka) gets its own clone from the `ws` pool. A personal repo
(notes, dotfiles) runs in place.

Codex may run this command outside its sandbox (see ~/.codex/rules), so it has
to stay narrower than `claude` itself. The caller picks a repo, a tier and the
text, but never raw `claude` flags. Sessions always run in auto mode, so
Claude's own permission checks stay on. `send`, `stop` and `remove` only work on
sessions that this command started, never on the user's own.

Stdlib only and Python 3.9 compatible, because agents run it with whatever
python3 is first on PATH.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

import ws

STATE_DIR = Path.home() / ".local" / "state" / "cc-session"
TRANSCRIPTS = Path.home() / ".claude" / "projects"
# Model and effort per kind of work. The reasons are in the notes vault, in
# ai-model-routing.
TIERS = {
    "search": ("haiku", "low"),
    "light": ("sonnet", "medium"),
    "default": ("opus", "medium"),
    "hard": ("fable", "high"),
}
NAME_RE = re.compile(r"[a-z0-9][a-z0-9-]{0,39}")
ID_RE = re.compile(r"[0-9a-f]{8}")
SESSION_ID_RE = re.compile(r"[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}")
STARTED_RE = re.compile(r"backgrounded · ([0-9a-f]{8})")
LIST_FIELDS = ("id", "name", "kind", "state", "status", "waitingFor", "cwd")


def claude(args: List[str], cwd: Optional[Path] = None) -> str:
    # When a Claude session runs us, its own CLAUDE* variables would leak into
    # the new session.
    env = {k: v for k, v in os.environ.items() if not k.startswith("CLAUDE")}
    try:
        result = subprocess.run(
            ["claude", *args],
            cwd=cwd,
            env=env,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=60,
        )
    except subprocess.TimeoutExpired:
        raise SystemExit(f"error: claude {args[0]} took over a minute") from None
    if result.returncode != 0:
        detail = (result.stderr.strip() or result.stdout.strip())[-1000:]
        raise SystemExit(f"error: claude {args[0]} failed:\n{detail}")
    return result.stdout


def sessions() -> List[Dict[str, Any]]:
    return json.loads(claude(["agents", "--json", "--all"]))


def find(short_id: str) -> Optional[Dict[str, Any]]:
    return next((s for s in sessions() if s.get("id") == short_id), None)


def check_id(short_id: str) -> str:
    if not ID_RE.fullmatch(short_id):
        raise SystemExit(f"error: {short_id!r} is not a session id, see cc-session list")
    return short_id


def record_path(short_id: str) -> Path:
    return STATE_DIR / f"{check_id(short_id)}.json"


def read_record(short_id: str) -> Dict[str, str]:
    try:
        return json.loads(record_path(short_id).read_text())
    except FileNotFoundError:
        raise SystemExit(
            f"error: cc-session didn't start {short_id}, so it can only read it"
        ) from None


def write_record(short_id: str, record: Dict[str, str]) -> None:
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    record_path(short_id).write_text(json.dumps(record) + "\n")


def stop(short_id: str) -> None:
    """Stop a session and wait until its process is gone.

    `claude stop` returns a moment before that. Until then `claude --resume`
    copies the session under a new id instead of continuing it.
    """
    session = find(short_id)
    if session is None or not session.get("pid"):
        return
    claude(["stop", short_id])
    for _ in range(20):
        session = find(short_id)
        if session is None or not session.get("pid"):
            return
        time.sleep(0.5)
    raise SystemExit(f"error: {short_id} didn't stop within 10 seconds")


def launch(args: List[str], text: str, cwd: Path) -> Dict[str, Any]:
    """Run `claude --bg` and return the session it started or continued."""
    # "--" keeps a text that starts with a dash from being read as a flag.
    out = claude(["--bg", *args, "--", text], cwd)
    match = STARTED_RE.search(out)
    if match is None:
        raise SystemExit(f"error: claude --bg printed no session id:\n{out[-1000:]}")
    for _ in range(10):
        if session := find(match[1]):
            return session
        time.sleep(0.5)
    raise SystemExit(f"error: session {match[1]} started, but claude doesn't list it")


def cmd_start(name: str, repo: str, tier: str, task: str) -> None:
    if not NAME_RE.fullmatch(name):
        raise SystemExit("error: a name is lowercase letters, digits and dashes")
    if repo in ws.EXTRA_SOURCES:
        cwd, clone = ws.EXTRA_SOURCES[repo], ""
    else:
        cwd = ws.cmd_new(name, repo, Path.home())
        clone = str(cwd)
    model, effort = TIERS[tier]
    options = ["--name", name, "--model", model, "--effort", effort]
    try:
        session = launch([*options, "--permission-mode", "auto"], task, cwd)
    except SystemExit:
        # The clone stays leased when claude did start and changed something.
        if clone:
            ws.cmd_done(cwd, force=False)
        raise
    record = {"session_id": session["sessionId"], "cwd": str(cwd), "clone": clone}
    if clone:
        record["leased_at"] = (ws.read_lease(cwd) or {}).get("leased_at", "")
    write_record(session["id"], record)
    print(session["id"])


def cmd_list() -> None:
    rows = []
    for session in sessions():
        row = {k: session[k] for k in LIST_FIELDS if session.get(k) is not None}
        short_id = session.get("id", "")
        row["ours"] = bool(ID_RE.fullmatch(short_id)) and record_path(short_id).exists()
        rows.append(row)
    print(json.dumps(rows, indent=1))


def answers(session_id: str) -> List[str]:
    if not SESSION_ID_RE.fullmatch(session_id):
        raise SystemExit(f"error: unexpected session id {session_id!r}")
    path = next(TRANSCRIPTS.glob(f"*/{session_id}.jsonl"), None)
    if path is None:
        return []
    found = []
    with path.open() as lines:
        for line in lines:
            try:
                entry = json.loads(line)
            except ValueError:
                continue  # Claude is still writing this line.
            if entry.get("type") != "assistant" or entry.get("isSidechain"):
                continue
            blocks = entry["message"]["content"]
            text = "\n".join(b["text"] for b in blocks if b.get("type") == "text")
            if text.strip():
                found.append(text)
    return found


def cmd_read(short_id: str, everything: bool) -> None:
    session = find(check_id(short_id))
    session_id = session["sessionId"] if session else read_record(short_id)["session_id"]
    state = session.get("state", "unknown") if session else "removed"
    print(f"state: {state}", file=sys.stderr)
    texts = answers(session_id)
    print("\n\n---\n\n".join(texts if everything else texts[-1:]) or "(no answer yet)")


def cmd_send(short_id: str, message: str) -> None:
    record = read_record(short_id)
    session = find(short_id)
    if session and session.get("state") == "working":
        raise SystemExit(f"error: {short_id} is still working, wait or stop it first")
    if session and session.get("waitingFor"):
        raise SystemExit(
            f"error: {short_id} waits for the user ({session['waitingFor']})."
            f" They answer it with `claude attach {short_id}`"
        )
    # claude copies a session that's still open instead of continuing it, even
    # when the session is idle.
    stop(short_id)
    resumed = launch(["--resume", record["session_id"]], message, Path(record["cwd"]))
    if resumed["id"] != short_id:
        write_record(resumed["id"], {**record, "session_id": resumed["sessionId"]})
        print(f"warning: claude made a copy, use {resumed['id']}", file=sys.stderr)
    print(resumed["id"])


def cmd_stop(short_id: str) -> None:
    read_record(short_id)
    stop(short_id)


def cmd_remove(short_id: str) -> None:
    record = read_record(short_id)
    stop(short_id)
    clone = Path(record["clone"]) if record["clone"] else None
    # `ws sweep` or the `done` skill may have released the clone already, and
    # another task may be using it by now.
    if clone and (ws.read_lease(clone) or {}).get("leased_at") == record["leased_at"]:
        # This refuses when the clone has work that isn't pushed. The session
        # then stays listed, so it can still be told to push.
        ws.cmd_done(clone, force=False)
    if find(short_id):
        claude(["rm", short_id])
    record_path(short_id).unlink()


def main() -> int:
    parser = argparse.ArgumentParser(
        prog="cc-session",
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    sub = parser.add_subparsers(dest="command", required=True)
    start = sub.add_parser("start", help="start a session and print its id")
    start.add_argument("name")
    start.add_argument("--repo", required=True, help="haka, notes, dotfiles, ...")
    start.add_argument("--tier", choices=TIERS, default="default")
    start.add_argument("task")
    sub.add_parser("list", help="every Claude session, as JSON")
    read = sub.add_parser("read", help="print Claude's last answer")
    read.add_argument("id")
    read.add_argument("--all", action="store_true", help="print every answer")
    send = sub.add_parser("send", help="continue a session")
    send.add_argument("id")
    send.add_argument("message")
    for name, text in (("stop", "stop a session"), ("remove", "stop and clean up")):
        sub.add_parser(name, help=text).add_argument("id")
    args = parser.parse_args()

    if args.command == "start":
        cmd_start(args.name, args.repo, args.tier, args.task)
    elif args.command == "list":
        cmd_list()
    elif args.command == "read":
        cmd_read(args.id, args.all)
    elif args.command == "send":
        cmd_send(args.id, args.message)
    elif args.command == "stop":
        cmd_stop(args.id)
    elif args.command == "remove":
        cmd_remove(args.id)
    return 0


if __name__ == "__main__":
    sys.exit(main())
