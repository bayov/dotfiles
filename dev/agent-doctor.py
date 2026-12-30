#!/usr/bin/env python3
"""Compare this machine's coding agents with config/agents.toml."""

import argparse
import json
import os
import re
import shlex
import shutil
import subprocess
import tomllib
from collections import Counter
from collections.abc import Callable, Iterable, Iterator
from pathlib import Path
from typing import Any, TypeVar, cast

ROOT = Path(__file__).resolve().parent.parent
MANIFEST = ROOT / "config/agents.toml"
HOME = Path.home()
CLAUDE_PLUGINS = HOME / ".claude/plugins"
CLAUDE_LOCAL_SETTINGS = HOME / ".claude/settings.local.json"
SERVER_CLIS = {"datadog": "pup", "github": "gh"}
PROMPT = (
    "Without running tools, reply with three lines: the number of skills "
    "you can see, the name of one of them, and the first heading of your "
    "global instructions."
)
CONFIG_ERRORS = (OSError, ValueError, KeyError, TypeError, AttributeError)
Config = dict[str, Any]
T = TypeVar("T")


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


def _fenced(text: str) -> Iterator[tuple[int, str, bool]]:
    """Yield each stripped line with its number and whether it's in a fence.

    The fence lines themselves are left out.
    """
    fence = ""
    for number, line in enumerate(text.splitlines(), 1):
        stripped = line.strip()
        if fence:
            if stripped.startswith(fence) and not stripped.strip(fence[0]):
                fence = ""
            else:
                yield number, stripped, True
        elif match := re.match(r"`{3,}|~{3,}", stripped):
            fence = match[0]
        else:
            yield number, stripped, False


def _vcs_commands(text: str) -> Iterator[int]:
    for number, line, fenced in _fenced(text):
        if fenced and line.startswith(("git ", "jj ")):
            yield number


# Resolving a review thread and marking a PR ready need GraphQL. These files use
# another route on Claude cloud, where GraphQL is blocked.
_GRAPHQL_ALLOWED = {Path("vcs/git/basics.md"), Path("vcs/git/codex-reviews.md")}


def _lint_commands(checks: _Checks, relative: Path, text: str) -> None:
    if relative.is_relative_to("vcs/git"):
        for number, line in enumerate(text.splitlines(), 1):
            match = re.search(r"\bgh\s+(?:pr|issue)\s|graphql", line)
            if match and (match[0] != "graphql" or relative not in _GRAPHQL_ALLOWED):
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
        # A commented-out line doesn't set the policy.
        if not re.search(r"(?m)^[^#\n]*allow_implicit_invocation:\s*false\b", text):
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


def _guard(
    checks: _Checks, default: T, check: Callable[..., T], *args: Any
) -> T:
    """Run one check function and turn a bad value into an error row.

    One wrong value in agents.toml or a settings file (say a string where a
    list goes) used to end every check after it for that agent. Now only that
    check fails, and the others still run.
    """
    try:
        return check(checks, *args)
    except CONFIG_ERRORS as exc:
        label = check.__name__.lstrip("_").removeprefix("check_")
        checks.add("error", f"{label.replace('_', ' ')} · {exc}")
        return default


def _personal_skills(shared: Config) -> tuple[Path, set[str], set[str]]:
    """Return the personal skills folder, its skill names and the local-only ones."""
    skills = _path(shared["skills"])
    names = {p.parent.name for p in skills.glob("*/SKILL.md")}
    return skills, names, set(shared.get("local_only_skills", []))


def _check_spread(
    checks: _Checks,
    name: str,
    path: Path,
    skills: Path,
    count: int,
    vault: set[str] = frozenset(),
) -> None:
    """Check a folder that links each personal skill on its own.

    Claude's ~/.claude/skills is one, so that the skills Claude syncs from
    claude.ai (in synced/) stay out of the folder Codex reads.

    Anything else in it is reported too. A dangling link left by a renamed
    skill, or a skill added by hand, means Claude sees skills Codex doesn't.
    """
    expected = {p.parent.name for p in skills.glob("*/SKILL.md")}
    children = list(path.iterdir())
    linked = {
        child.name
        for child in children
        if child.is_symlink() and child.resolve() == (skills / child.name)
    }
    if missing := expected - linked:
        checks.add(
            "error", f"{name} missing {_names(missing)} · run dev/link.py"
        )
    else:
        checks.add("ok", f"{name} links each of {count} skills")
    allowed = (linked & expected) | {"synced"} | vault
    if extra := {child.name for child in children} - allowed:
        checks.add("warn", f"{name} extra {_names(extra)}")


def _check_imports(
    checks: _Checks, name: str, path: Path, instructions: Path, shared: Config
) -> None:
    """Check that Claude's local CLAUDE.md imports the shared and local files.

    Locally it's a two-line file of `@path` imports, so local agents get the
    shared instructions plus the local-only ones, and cloud agents only the
    shared ones. An `@` line inside a code fence is an example, not an import.
    """
    try:
        text = path.read_text()
    except OSError as exc:
        checks.add("error", f"{name} · {exc}")
        return
    lines = {
        _path(line[1:].strip()).resolve()
        for _, line, fenced in _fenced(text)
        if line.startswith("@") and not fenced
    }
    # Claude skips an import it can't find without saying so.
    if broken := {p for p in lines if not p.is_file()}:
        checks.add(
            "error", f"{name} imports missing {_names(map(_short, broken))}"
        )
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


def _first_heading(path: Path) -> str:
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("#"):
            return line.strip()
    raise ValueError(f"{_short(path)} has no heading")


def _check_workspace_instructions(
    checks: _Checks, agent: Config, shared: Config
) -> None:
    """Check the AGENTS.md the bootstrap writes next to the repos for Codex cloud.

    Codex cloud chats have a read-only home, so this file is all they read. It
    must hold the shared instructions, nothing from the local-only ones, and a
    skill list without the local-only skills. We find each file by its first
    heading. The bootstrap only writes it when the home is read-only, so a
    missing file is fine.
    """
    name = agent.get("workspace_instructions")
    if not name:
        return
    path = _path(name).resolve()
    if not path.is_file():
        checks.add("info", f"{_short(path)} not written · home is writable")
        return
    lines = set(path.read_text(encoding="utf-8").splitlines())
    text = "\n".join(lines)
    problems: list[str] = []
    heading = _first_heading(_path(shared["instructions"]))
    if heading not in lines:
        problems.append(f"no {heading!r} from {shared['instructions']}")
    if local := shared.get("local_instructions"):
        heading = _first_heading(_path(local))
        if heading in lines:
            problems.append(f"has {heading!r} from {local}")
    _, personal, local_only = _personal_skills(shared)
    # A skill the agent may start by itself gets a line with its SKILL.md
    # path. Slash-only skills share one line that only names them.
    listed = set(re.findall(r"/([\w.-]+)/SKILL\.md`", text))
    for names in re.findall(r"(?m)^- Only when the user names them[^:]*: (.+?)\. ", text):
        listed.update(name.strip() for name in names.split(","))
    if leaked := listed & local_only:
        problems.append(f"lists local-only {_names(leaked)}")
    if missing := personal - local_only - listed:
        problems.append(f"missing skills {_names(missing)}")
    if problems:
        checks.add("error", " · ".join([_short(path), *problems]))
    else:
        checks.add(
            "ok", f"{_short(path)} · shared instructions · {len(listed)} skills"
        )


def _repo_skills_folder(repo: Path) -> Path:
    """Return the skills folder the bootstrap links into, as it picks it."""
    if (repo / ".claude/skills").exists():
        return (repo / ".claude/skills").resolve()
    if (repo / ".agents/skills").is_dir():
        return (repo / ".agents/skills").resolve()
    return repo / ".claude/skills"


def _check_repo_skill_links(
    checks: _Checks, agent: Config, shared: Config
) -> None:
    """Check the personal skills in each repo attached to a Claude cloud session.

    Claude cloud only reads the repo's own skills folder, so the bootstrap links
    each personal skill into it, minus the local-only ones. The attached repos
    sit next to our dotfiles clone. A repo's own skill with the same name as a
    personal one wins, and counts as present.
    """
    if not agent.get("repo_skill_links"):
        return
    skills, personal, local_only = _personal_skills(shared)
    repos = sorted(
        repo
        for repo in ROOT.parent.iterdir()
        if (repo / ".git").is_dir() and repo.resolve() != ROOT
    )
    if not repos:
        checks.add("warn", f"no repos next to {_short(ROOT)} to link skills into")
    for repo in repos:
        folder = _repo_skills_folder(repo)
        children = list(folder.iterdir()) if folder.is_dir() else []
        linked = {
            child.name
            for child in children
            if child.is_symlink()
            and child.resolve() == (skills / child.name).resolve()
        }
        own = {child.name for child in children if not child.is_symlink()}
        problems: list[str] = []
        if missing := personal - local_only - linked - own:
            problems.append(f"missing {_names(missing)}")
        if leaked := linked & local_only:
            problems.append(f"has local-only {_names(leaked)}")
        if problems:
            checks.add("error", " · ".join([_short(folder), *problems]))
        else:
            checks.add("ok", f"{_short(folder)} · {len(linked)} personal skills")


def _check_instructions(checks: _Checks, agent: Config, shared: Config) -> None:
    instructions = _path(shared["instructions"])
    local = agent["where"] == "local" and "local_instructions" in shared
    for name in agent["instructions"]:
        path = _path(name)
        if local and agent["product"] == "claude":
            _check_imports(checks, name, path, instructions, shared)
        elif checks.link(path, instructions, directory=False):
            checks.add("ok", f"{name} -> {_short(instructions)}")


def _cato_skills(shared: Config) -> set[str]:
    """The vault skills this machine should link, or none off Cato machines."""
    if _marker(".machine-profile", "local") != "cato":
        return set()
    return set(shared.get("cato_skills", []))


def _check_cato_skills(checks: _Checks, agent: Config, shared: Config) -> None:
    """Check the vault skills linked into the agent's skills on Cato machines."""
    wanted = _cato_skills(shared)
    if not wanted or "cato_skills_dir" not in agent:
        return
    folder = _path(agent["cato_skills_dir"])
    source = _path(shared["cato_skills_source"])
    missing = {
        name
        for name in wanted
        if not (folder / name / "SKILL.md").is_file()
        or (folder / name).resolve() != (source / name).resolve()
    }
    if missing:
        checks.add("error", f"{_short(folder)} missing vault {_names(missing)} · run dev/link.py")
    else:
        checks.add("ok", f"{_short(folder)} links vault {_names(wanted)}")


def _check_skills(
    checks: _Checks, agent: Config, shared: Config, count: int
) -> None:
    skills = _path(shared["skills"])
    for name in agent["skills"]:
        path = _path(name)
        if path.is_dir() and path.resolve() != skills.resolve():
            _check_spread(checks, name, path, skills, count, _cato_skills(shared))
        elif checks.link(path, skills, directory=True):
            checks.add("ok", f"{name} -> {_short(skills)} · {count} skills")


def _check_vcs(
    checks: _Checks, agent: Config, shared: Config, operations: set[str]
) -> None:
    skills = _path(shared["skills"])
    flavor = agent["vcs"]
    # Agents use git now, so a checkout without the marker means git.
    marker = _marker(".agent-vcs", "git")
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
    checks: _Checks, label: str, settings: Config, agent: Config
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
    label = f"{label} hooks"
    if differences:
        checks.add("error", " · ".join([label, *differences]))
    else:
        checks.add("ok", f"{label} · {sum(map(len, actual.values()))}")


def _check_hook_programs(checks: _Checks, agent: Config) -> None:
    """Check that the program of each hook in agents.toml exists.

    A hook whose script was renamed or never linked still matches the settings
    file, so we look for the program itself (the first word of the command).
    """
    commands = [c for group in agent.get("hooks", {}).values() for c in group]
    missing = {
        command
        for command in commands
        if not shutil.which(_expand_command(shlex.split(command)[0]))
    }
    if missing:
        checks.add("error", f"hook programs missing · {_names(missing)}")
    elif commands:
        checks.add("ok", f"hook programs · {len(commands)}")


def _check_settings_link(checks: _Checks, path: Path, target: Path) -> None:
    """Check that the settings file the agent loads is the one in dotfiles.

    We read the live file below, but agents.toml names the repo file. They
    differ when Codex rewrites ~/.codex/config.toml into a plain file, or when
    ~/.claude/settings.json links to settings.personal.json.
    """
    if path.is_file() and path.resolve() == path.absolute():
        checks.add(
            "error", f"{_short(path)} is a plain file · link it to {_short(target)}"
        )
    elif checks.link(path, target, directory=False):
        checks.add("ok", f"{_short(path)} -> {_short(target)}")


def _merge_local_settings(checks: _Checks, settings: Config) -> Config:
    """Add ~/.claude/settings.local.json on top of settings.json.

    Claude reads both. Hooks from both files run, and a plugin switched on or
    off in the local file wins.
    """
    local = checks.read(CLAUDE_LOCAL_SETTINGS, required=False)
    if local is None:
        return settings
    hooks = {event: list(groups) for event, groups in settings.get("hooks", {}).items()}
    for event, groups in local.get("hooks", {}).items():
        hooks.setdefault(event, []).extend(groups)
    return {
        **settings,
        **local,
        "enabledPlugins": {
            **settings.get("enabledPlugins", {}),
            **local.get("enabledPlugins", {}),
        },
        "hooks": hooks,
    }


def _check_plugins(
    checks: _Checks, label: str, settings: Config, agent: Config
) -> set[str]:
    if agent["product"] == "claude":
        enabled = {
            k for k, v in settings.get("enabledPlugins", {}).items() if v is True
        }
    else:
        enabled = {
            k
            for k, v in settings.get("plugins", {}).items()
            if v.get("enabled") is True
        }
    checks.compare(f"{label} plugins", enabled, agent["plugins"])
    return enabled


def _check_slack(
    checks: _Checks, manifest: Config, agent: Config, names: set[str]
) -> None:
    slack = {n for n in names if "slack" in n.lower()}
    if slack and agent["product"] not in manifest["policy"]["slack_allowed"]:
        checks.add("error", f"agents.toml blocks Slack · {_names(slack)}")
    else:
        checks.add("ok", "agents.toml Slack policy")


def _check_settings(
    checks: _Checks, manifest: Config, agent: Config, repos: list[Path]
) -> None:
    """Check the settings files the agent loads, not the copies in dotfiles."""
    claude = agent["product"] == "claude"
    path = HOME / (".claude/settings.json" if claude else ".codex/config.toml")
    if "settings" in agent:
        _guard(checks, None, _check_settings_link, path, _path(agent["settings"]))
    required = agent.get("hooks" if claude else "mcp_servers")
    settings = checks.read(path, bool(agent["plugins"] or required))
    label = _short(path)
    if claude and settings is not None and CLAUDE_LOCAL_SETTINGS.is_file():
        settings = _guard(checks, settings, _merge_local_settings, settings)
        label += " + settings.local.json"
    enabled: set[str] = set()
    if settings is not None:
        enabled = _guard(checks, set(), _check_plugins, label, settings, agent)

    if claude:
        connectors = _guard(checks, set(), _claude_plugins, agent, enabled)
        sources = _guard(
            checks, {}, _claude_servers, repos, bool(agent["mcp_servers"])
        )
        _guard(
            checks, None, _check_servers, manifest, agent, sources, "~/.claude.json"
        )
        if settings is not None:
            _guard(checks, None, _check_hooks, label, settings, agent)
    else:
        connectors = set(agent.get("connectors", []))
        sources = dict.fromkeys(
            (settings or {}).get("mcp_servers", {}), _short(path)
        )
        if settings is not None:
            _guard(checks, None, _check_servers, manifest, agent, sources, label)
            if agent["where"] == "local" and "local_instructions" in manifest["shared"]:
                _guard(
                    checks,
                    None,
                    _check_developer_instructions,
                    path,
                    settings,
                    manifest["shared"],
                )
        hooks = HOME / ".codex/hooks.json"
        if (data := checks.read(hooks, bool(agent.get("hooks")))) is not None:
            _guard(checks, None, _check_hooks, _short(hooks), data, agent)
    _guard(checks, None, _check_hook_programs, agent)
    _guard(
        checks, None, _check_slack, manifest, agent,
        enabled | connectors | sources.keys(),
    )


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


def _linked_root() -> Path | None:
    """Return the dotfiles checkout that ~/.agents points into, if any."""
    target = (HOME / ".agents").resolve()
    if target.parts[-2:] == ("home", ".agents") and target.is_dir():
        return target.parent.parent
    return None


def _doctor(
    args: argparse.Namespace, manifest: Config, groups: dict[str, _Checks]
) -> None:
    where = args.where or (
        "cloud" if _marker(".machine-profile", "local") == "cloud" else "local"
    )
    if where == "local" and (linked := _linked_root()) not in {None, ROOT}:
        # Run from a second clone (like a pool clone), every link points at
        # the other checkout, and "run dev/link.py" would point $HOME here.
        groups["shared"] = checks = _Checks()
        checks.add(
            "warn",
            f"~/.agents points into {_short(cast('Path', linked))}, not this"
            " checkout · run the doctor from there",
        )
        return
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
        _guard(checks, None, _check_instructions, agent, shared)
        _guard(checks, None, _check_skills, agent, shared, count)
        _guard(checks, None, _check_cato_skills, agent, shared)
        _guard(checks, None, _check_vcs, agent, shared, operations)
        _guard(checks, None, _check_workspace_instructions, agent, shared)
        _guard(checks, None, _check_repo_skill_links, agent, shared)
        _guard(checks, None, _check_settings, manifest, agent, repos)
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
