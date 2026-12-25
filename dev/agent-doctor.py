#!/usr/bin/env python3
"""Compare this machine's coding agents with config/agents.toml."""

import argparse
import json
import os
import re
import shutil
import subprocess
import tomllib
from collections import Counter
from collections.abc import Iterable, Iterator
from pathlib import Path
from typing import Any, cast

ROOT = Path(__file__).resolve().parent.parent
MANIFEST = ROOT / "config/agents.toml"
HOME = Path.home()
CLAUDE_PLUGINS = HOME / ".claude/plugins"
SERVER_CLIS = {"datadog": "pup", "github": "gh"}
PROMPT = (
    "Without running tools, reply with three lines: the number of skills "
    "you can see, the name of one of them, and the first heading of your "
    "global instructions."
)
CONFIG_ERRORS = (OSError, ValueError, KeyError, TypeError, AttributeError)
Config = dict[str, Any]


def _path(name: str) -> Path:
    return ROOT / Path(name).expanduser()


def _short(path: Path) -> str:
    if path.is_relative_to(ROOT):
        return str(path.relative_to(ROOT))
    if path.is_relative_to(HOME):
        return f"~/{path.relative_to(HOME)}"
    return str(path)


def _marker(name: str, default: str) -> str:
    try:
        return (ROOT / name).read_text(encoding="utf-8").strip()
    except FileNotFoundError:
        return default


def _names(items: Iterable[str]) -> str:
    return ", ".join(sorted(items))


class _Checks:
    def __init__(self) -> None:
        self.rows: list[dict[str, str]] = []

    def add(self, status: str, message: str) -> None:
        self.rows.append({"status": status, "message": message})

    def read(self, path: Path, required: bool) -> Config | None:
        try:
            with path.open("rb") as file:
                data: object = (
                    tomllib.load(file)
                    if path.suffix == ".toml"
                    else json.load(file)
                )
        except FileNotFoundError:
            # A missing file is only a problem when the manifest expects
            # something in it (for example cloud agents have no settings file).
            if required:
                self.add("error", f"{_short(path)} missing")
        except (OSError, ValueError) as exc:
            self.add("error", f"{_short(path)} · {exc}")
        else:
            if isinstance(data, dict):
                return cast("Config", data)
            self.add("error", f"{_short(path)} · expected an object")
        return None

    def compare(
        self,
        label: str,
        actual: set[str],
        expected: Iterable[str],
        severity: str = "error",
        hint: str = "",
    ) -> None:
        wanted = set(expected)
        differences: list[str] = []
        if missing := wanted - actual:
            differences.append(f"missing {_names(missing)}")
        if extra := actual - wanted:
            differences.append(f"extra {_names(extra)}")
        if differences:
            self.add(severity, " · ".join([label, *differences]) + hint)
        else:
            self.add("ok", f"{label} · {len(actual)}{hint}")

    def link(self, path: Path, target: Path, *, directory: bool) -> bool:
        try:
            valid = path.is_dir() if directory else path.is_file()
            if not valid:
                self.add("error", f"{_short(path)} missing or wrong type")
                return False
            actual = path.resolve(strict=True)
            if actual != target.resolve(strict=True):
                self.add(
                    "error",
                    f"{_short(path)} -> {_short(actual)}"
                    f" · expected {_short(target)}",
                )
                return False
        except (OSError, RuntimeError) as exc:
            self.add("error", f"{_short(path)} · {exc}")
            return False
        return True


def _walk(root: Path, exclude: set[str]) -> Iterator[tuple[Path, list[str]]]:
    def fail(exc: OSError) -> None:
        raise exc

    for folder, dirs, files in os.walk(root, onerror=fail):
        dirs[:] = sorted(set(dirs) - exclude)
        yield Path(folder), sorted(files)


def _vcs_commands(text: str) -> Iterator[int]:
    fence = ""
    for number, line in enumerate(text.splitlines(), 1):
        stripped = line.strip()
        if fence:
            if stripped.startswith(fence) and not stripped.strip(fence[0]):
                fence = ""
            elif stripped.startswith(("git ", "jj ")):
                yield number
        elif match := re.match(r"`{3,}|~{3,}", stripped):
            fence = match[0]


def _lint_commands(checks: _Checks, relative: Path, text: str) -> None:
    if relative.is_relative_to("vcs/git"):
        for number, line in enumerate(text.splitlines(), 1):
            if match := re.search(r"\bgh\s+(?:pr|issue)\s|graphql", line):
                checks.add(
                    "error",
                    f"{relative}:{number} · {match[0].strip()}"
                    " · use gh api (REST)",
                )
    # agent-setup shows the cloud bootstrap commands, which are setup, not a
    # VCS workflow.
    elif relative.parts[0] not in {"vcs", "agent-setup"}:
        lines = ", ".join(map(str, _vcs_commands(text)))
        if lines:
            checks.add("warn", f"{relative}:{lines} · move commands to vcs/ops")


def _scan_skills(root: Path, checks: _Checks) -> tuple[int, set[str]]:
    count = 0
    operations: set[str] = set()
    claude: set[str] = set()
    excluded = {"synced", ".trash", ".venv", "__pycache__", "node_modules"}
    for folder, files in _walk(root, excluded):
        if "SKILL.md" in files:
            count += 1
        for name in files:
            path = folder / name
            relative = path.relative_to(root)
            if not path.is_file():
                continue
            text = path.read_text(encoding="utf-8", errors="replace")
            operations.update(re.findall(r"\bops/([\w.-]+\.md)\b", text))
            if re.search(r"\b(?:SendMessage\b|subagent_type\b|Agent\()", text):
                claude.add(relative.parts[0])
            _lint_commands(checks, relative, text)
    _check_explicit_only(checks, root)
    if claude:
        checks.add("info", f"Claude-only tools · {_names(claude)}")
    if not checks.rows:
        checks.add("ok", f"{_short(root)} · skill lint")
    return count, operations


def _check_explicit_only(checks: _Checks, root: Path) -> None:
    """Warn when a slash-only skill would still start by itself in Codex.

    Claude reads `disable-model-invocation: true` from SKILL.md. Codex ignores
    it and reads `policy.allow_implicit_invocation: false` from
    agents/openai.yaml instead. Without that file, Codex can pick a skill like
    `cm` on its own.
    """
    missing: list[str] = []
    for skill in sorted(root.glob("*/SKILL.md")):
        head = skill.read_text(encoding="utf-8", errors="replace")[:2000]
        if not re.search(r"(?m)^disable-model-invocation:\s*true\b", head):
            continue
        policy = skill.parent / "agents/openai.yaml"
        text = policy.read_text() if policy.is_file() else ""
        if not re.search(r"allow_implicit_invocation:\s*false\b", text):
            missing.append(skill.parent.name)
    if missing:
        checks.add(
            "warn",
            f"{_short(root)} · no Codex explicit-only policy"
            f" (agents/openai.yaml) · {_names(missing)}",
        )


def _check_operations(
    checks: _Checks, skills: Path, operations: set[str]
) -> None:
    for flavor in ("jj", "git"):
        folder = skills / "vcs" / flavor
        for nested in sorted(folder.rglob("SKILL.md")):
            checks.add("error", f"{nested.relative_to(skills)} · nested skill")
        missing = {op for op in operations if not (folder / op).is_file()}
        if missing:
            empty = flavor == "git" and not any(folder.glob("*.md"))
            checks.add(
                "warn" if empty else "error",
                f"vcs/{flavor} missing {_names(missing)}",
            )


def _check_spread(
    checks: _Checks, name: str, path: Path, skills: Path, count: int
) -> None:
    """Check a folder that links each personal skill on its own.

    Claude's ~/.claude/skills is one, so that the skills Claude syncs from
    claude.ai (in synced/) stay out of the folder Codex reads.
    """
    expected = {p.parent.name for p in skills.glob("*/SKILL.md")}
    linked = {
        child.name
        for child in path.iterdir()
        if child.is_symlink() and child.resolve() == (skills / child.name)
    }
    if missing := expected - linked:
        checks.add(
            "error", f"{name} missing {_names(missing)} · run dev/link.py"
        )
    else:
        checks.add("ok", f"{name} links each of {count} skills")


def _check_imports(
    checks: _Checks, name: str, path: Path, instructions: Path, shared: Config
) -> None:
    """Check that Claude's local CLAUDE.md imports the shared and local files.

    Locally it's a two-line file of `@path` imports, so local agents get the
    shared instructions plus the local-only ones, and cloud agents only the
    shared ones.
    """
    try:
        lines = {
            _path(line[1:].strip()).resolve()
            for line in path.read_text().splitlines()
            if line.startswith("@")
        }
    except OSError as exc:
        checks.add("error", f"{name} · {exc}")
        return
    wanted = {instructions, _path(shared["local_instructions"])}
    if missing := {p for p in wanted if p.resolve() not in lines}:
        checks.add("error", f"{name} doesn't import {_names(map(_short, missing))}")
    else:
        checks.add("ok", f"{name} imports {_names(map(_short, wanted))}")


def _check_developer_instructions(
    checks: _Checks, path: Path, settings: Config, shared: Config
) -> None:
    """Check that Codex's developer_instructions is a copy of the local file."""
    local = _path(shared["local_instructions"])
    try:
        want = local.read_text().strip()
    except OSError as exc:
        checks.add("error", f"{_short(local)} · {exc}")
        return
    if settings.get("developer_instructions", "").strip() == want:
        checks.add("ok", f"{_short(path)} developer_instructions = {_short(local)}")
    else:
        checks.add(
            "error",
            f"{_short(path)} developer_instructions differs from {_short(local)}"
            " · copy it over",
        )


def _check_cloud_skills(
    checks: _Checks, name: str, path: Path, local_only: set[str]
) -> None:
    """Check that the bootstrap left the local-only skills out of the cloud."""
    names = {child.name for child in path.iterdir()}
    if leaked := names & local_only:
        checks.add("error", f"{name} has local-only {_names(leaked)}")
    else:
        checks.add("ok", f"{name} · {len(names)} skills, none local-only")


def _check_links(
    checks: _Checks,
    agent: Config,
    shared: Config,
    count: int,
    operations: set[str],
) -> None:
    instructions = _path(shared["instructions"])
    skills = _path(shared["skills"])
    local = agent["where"] == "local" and "local_instructions" in shared
    for name in agent["instructions"]:
        path = _path(name)
        if local and agent["product"] == "claude":
            _check_imports(checks, name, path, instructions, shared)
        elif checks.link(path, instructions, directory=False):
            checks.add("ok", f"{name} -> {_short(instructions)}")
    local_only = set(shared.get("local_only_skills", []))
    for name in agent["skills"]:
        path = _path(name)
        if agent["where"] == "cloud" and path.is_dir():
            _check_cloud_skills(checks, name, path, local_only)
        elif path.is_dir() and path.resolve() != skills.resolve():
            _check_spread(checks, name, path, skills, count)
        elif checks.link(path, skills, directory=True):
            checks.add("ok", f"{name} -> {_short(skills)} · {count} skills")
    flavor = agent["vcs"]
    marker = _marker(".agent-vcs", "jj")
    if marker != flavor:
        checks.add("error", f".agent-vcs · {marker} · expected {flavor}")
    ops = skills / "vcs/ops"
    if checks.link(ops, ops.parent / flavor, directory=True):
        checks.add("ok", f"vcs/ops -> vcs/{flavor}")
    _check_operations(checks, skills, operations)


def _claude_plugins(
    checks: _Checks, agent: Config, enabled: set[str]
) -> set[str]:
    installed = CLAUDE_PLUGINS / "installed_plugins.json"
    allowed = set(agent["plugins"]) | set(agent.get("managed_plugins", []))
    data = checks.read(installed, bool(allowed))
    if data is not None:
        extra = (data.get("plugins", {}).keys() & enabled) - allowed
        if extra:
            checks.add("warn", f"{_short(installed)} · enabled {_names(extra)}")

    synced = CLAUDE_PLUGINS / "synced"
    connectors: set[str] = set()
    for path in sorted(synced.glob("*/*/.claude-plugin/plugin.json")):
        plugin = checks.read(path, bool(agent.get("connectors")))
        if plugin is not None:
            if name := plugin.get("name"):
                connectors.add(name)
            else:
                checks.add("error", f"{_short(path)} missing name")
    checks.compare(
        f"{_short(synced)} connectors",
        connectors,
        agent.get("connectors", []),
        "warn",
    )
    return connectors


def _claude_servers(
    checks: _Checks, repos: list[Path], required: bool
) -> dict[str, str]:
    path = HOME / ".claude.json"
    data = checks.read(path, required) or {}
    sources = dict.fromkeys(data.get("mcpServers", {}), _short(path))
    for repo in repos:
        project = data.get("projects", {}).get(str(repo), {})
        for name in project.get("mcpServers", {}):
            sources[name] = f"{_short(repo)} project"
        config = repo / ".mcp.json"
        if config.is_file():
            local = checks.read(config, required=False) or {}
            for name in local.get("mcpServers", {}):
                sources[name] = _short(config)
    return sources


def _check_servers(
    checks: _Checks,
    manifest: Config,
    agent: Config,
    sources: dict[str, str],
    label: str,
) -> None:
    expected = agent["mcp_servers"]
    hints: list[str] = []
    for name in sorted(sources):
        if name not in expected and sources[name] != label:
            hints.append(f"{name} in {sources[name]}")
        cli = SERVER_CLIS.get(name.lower(), name.lower())
        if (
            manifest["policy"]["prefer_cli"]
            and cli in manifest["shared"]["clis"]
        ):
            hints.append(
                f"use {cli}" if len(sources) == 1 else f"use {cli} for {name}"
            )
    hint = "".join(f" · {item}" for item in hints)
    checks.compare(f"{label} MCP", set(sources), expected, hint=hint)


def _expand_command(command: str) -> str:
    return str(HOME) + command[1:] if command.startswith("~/") else command


def _check_hooks(
    checks: _Checks, path: Path, settings: Config, agent: Config
) -> None:
    actual = {
        event: [
            hook["command"]
            for group in groups
            for hook in group.get("hooks", [])
            if "command" in hook
        ]
        for event, groups in settings.get("hooks", {}).items()
    }
    expected = agent.get("hooks", {})
    differences: list[str] = []
    for event in sorted(actual.keys() | expected.keys()):
        commands = actual.get(event, [])
        wanted = expected.get(event, [])
        if list(map(_expand_command, commands)) != list(
            map(_expand_command, wanted)
        ):
            differences.append(f"{event} {commands} · expected {wanted}")
    label = f"{_short(path)} hooks"
    if differences:
        checks.add("error", " · ".join([label, *differences]))
    else:
        checks.add("ok", f"{label} · {sum(map(len, actual.values()))}")


def _check_settings(
    checks: _Checks, manifest: Config, agent: Config, repos: list[Path]
) -> None:
    claude = agent["product"] == "claude"
    default = "~/.claude/settings.json" if claude else "~/.codex/config.toml"
    path = _path(agent.get("settings", default))
    required = agent.get("hooks" if claude else "mcp_servers")
    settings = checks.read(path, bool(agent["plugins"] or required))
    enabled: set[str] = set()
    if settings is not None:
        if claude:
            enabled = {
                k
                for k, v in settings.get("enabledPlugins", {}).items()
                if v is True
            }
        else:
            enabled = {
                k
                for k, v in settings.get("plugins", {}).items()
                if v.get("enabled") is True
            }
        checks.compare(f"{_short(path)} plugins", enabled, agent["plugins"])

    if claude:
        connectors = _claude_plugins(checks, agent, enabled)
        sources = _claude_servers(checks, repos, bool(agent["mcp_servers"]))
        _check_servers(checks, manifest, agent, sources, "~/.claude.json")
        if settings is not None:
            _check_hooks(checks, path, settings, agent)
    else:
        connectors = set(agent.get("connectors", []))
        sources = dict.fromkeys(
            (settings or {}).get("mcp_servers", {}), _short(path)
        )
        if settings is not None:
            _check_servers(checks, manifest, agent, sources, _short(path))
            if agent["where"] == "local" and "local_instructions" in manifest["shared"]:
                _check_developer_instructions(
                    checks, path, settings, manifest["shared"]
                )
        hooks = HOME / ".codex/hooks.json"
        if (data := checks.read(hooks, bool(agent.get("hooks")))) is not None:
            _check_hooks(checks, hooks, data, agent)

    slack = {
        n for n in enabled | connectors | sources.keys() if "slack" in n.lower()
    }
    if slack and agent["product"] not in manifest["policy"]["slack_allowed"]:
        checks.add("error", f"agents.toml blocks Slack · {_names(slack)}")
    else:
        checks.add("ok", "agents.toml Slack policy")


def _run(checks: _Checks, command: list[str], *, live: bool) -> None:
    label = command[0] if live else " ".join(command)
    try:
        result = subprocess.run(
            command,
            capture_output=True,
            text=True,
            errors="replace",
            timeout=None if live else 15,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        checks.add("error", f"{label} · {exc}")
        return
    if result.returncode:
        label += f" · exit {result.returncode}"
    if live:
        label += f" · {(result.stdout or result.stderr).strip()}"
    checks.add("error" if result.returncode else "ok", label)


def _live(checks: _Checks, product: str) -> None:
    if product == "claude":
        command = ["claude", "-p", "--model", "haiku"]
    else:
        command = [
            "codex",
            "exec",
            "-c",
            "model_reasoning_effort=low",
            "--skip-git-repo-check",
        ]
    _run(checks, [*command, PROMPT], live=True)


def _check_clis(checks: _Checks, clis: list[str], where: str) -> None:
    for cli in clis:
        if path := shutil.which(cli):
            checks.add("ok", f"{cli} · {_short(Path(path))}")
        else:
            checks.add("error", f"{cli} missing from PATH")
    if where == "local":
        _run(checks, ["gh", "auth", "status"], live=False)


def _check_repo(repo: Path, skills: list[Path]) -> _Checks:
    checks = _Checks()
    for folder in skills:
        if folder.is_dir():
            _check_explicit_only(checks, folder)
    exclude = {".git", ".jj", "node_modules", ".venv"}
    only_claude: list[str] = []
    try:
        for folder, files in _walk(repo, exclude):
            if "CLAUDE.md" in files and "AGENTS.md" not in files:
                only_claude.append(str(folder.relative_to(repo)))
    except OSError as exc:
        checks.add("error", f"repo scan · {exc}")
    if only_claude:
        # Codex reads these through its CLAUDE.md fallback, so we only count
        # them and name a few, instead of listing every test fixture folder.
        examples = ", ".join(sorted(only_claude)[:3])
        checks.add(
            "info",
            f"{len(only_claude)} dirs with CLAUDE.md but no AGENTS.md"
            f" · e.g. {examples}",
        )
    elif not checks.rows:
        checks.add("ok", "AGENTS.md coverage")
    return checks


def _doctor(
    args: argparse.Namespace, manifest: Config, groups: dict[str, _Checks]
) -> None:
    where = args.where or (
        "cloud" if _marker(".machine-profile", "local") == "cloud" else "local"
    )
    shared = manifest["shared"]
    repos = [_path(p) for p in manifest["repos"].values()]
    repo_skills: dict[Path, list[Path]] = {}
    for entry in shared.get("repo_skills", []):
        key, _, folder = entry.partition(":")
        if key in manifest["repos"]:
            repo = _path(manifest["repos"][key])
            repo_skills.setdefault(repo, []).append(repo / folder)
    common = _Checks()
    try:
        count, operations = _scan_skills(_path(shared["skills"]), common)
    except OSError as exc:
        common.add("error", f"skill scan · {exc}")
        count, operations = 0, set[str]()
    for name, agent in manifest["agents"].items():
        if args.agent and name != args.agent:
            continue
        checks = groups[name] = _Checks()
        status = agent.get("status")
        if (
            status in {"pending", "candidate", "not-used"}
            or agent["where"] != where
        ):
            checks.add("info", f"skipped ({status or agent['where']})")
            continue
        try:
            _check_links(checks, agent, shared, count, operations)
            _check_settings(checks, manifest, agent, repos)
        except CONFIG_ERRORS as exc:
            checks.add("error", f"invalid setup · {exc}")
        if args.live and where == "local":
            _live(checks, agent["product"])
    groups["shared"] = common
    _check_clis(common, shared["clis"], where)
    if where == "local":
        for repo in repos:
            if repo.is_dir():
                groups[_short(repo)] = _check_repo(repo, repo_skills.get(repo, []))


def main() -> int:
    """Print checks grouped by agent and fail if any check failed."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--where", choices=("local", "cloud"))
    parser.add_argument("--agent", metavar="NAME")
    parser.add_argument(
        "--live", action="store_true", help="run paid local prompts"
    )
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    groups: dict[str, _Checks] = {}
    try:
        with MANIFEST.open("rb") as file:
            manifest = tomllib.load(file)
        if args.agent and args.agent not in manifest["agents"]:
            raise ValueError(f"unknown agent {args.agent}")
        _doctor(args, manifest, groups)
    except CONFIG_ERRORS as exc:
        groups.setdefault("shared", _Checks()).add(
            "error", f"config/agents.toml · {exc}"
        )

    rows = {name: checks.rows for name, checks in groups.items()}
    counts = Counter(row["status"] for group in rows.values() for row in group)
    totals = {
        status: counts[status] for status in ("ok", "warn", "error", "info")
    }
    if args.json:
        print(json.dumps({"checks": rows, "totals": totals}, indent=2))
    else:
        for name, group in rows.items():
            if len(group) == 1 and group[0]["message"].startswith("skipped"):
                print(f"{name} · info {group[0]['message']}")
                continue
            print(name)
            for row in group:
                print(f"  {row['status']:<5} {row['message']}")
        print(" · ".join(f"{n} {status}" for status, n in totals.items()))
    return int(bool(counts["error"]))


if __name__ == "__main__":
    raise SystemExit(main())
