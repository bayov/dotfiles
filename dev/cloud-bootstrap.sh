#!/usr/bin/env bash
# Set up a cloud agent VM (Claude Code cloud, Codex cloud) with the same
# instructions and skills as the local agents.
#
# Run it from the cloud environment's setup script:
#
#   bash <path to dotfiles>/dev/cloud-bootstrap.sh [repo dir...] || true
#
# (see home/.agents/skills/agent-setup/cloud.md for the full setup script).
#
# Claude Code cloud doesn't read ~/.claude/skills, only the repo's own skills
# folder. So we also link each personal skill into the skills folder of every
# repo dir given, and hide the links from `git status` through
# .git/info/exclude. With no repo dirs given, we use every git repo next to
# dotfiles (the session's other attached repos) plus the current dir.
#
# A failing setup script stops cloud sessions from starting, so every step here
# logs its failure and moves on, and the script always exits 0.
#
# We link only the agent files, not all of home/. The VM already has its own
# ~/.bashrc and friends, and our fish/starship setup isn't installed there, so
# running the full dev/link.py would fight the VM's files. What each agent
# should end up with is declared in config/agents.toml, and agent-doctor checks
# it at the end.
#
# Cloud agents use git, not jj, so the vcs skill's `ops` points at git/.
set -uo pipefail

DOTFILES="$(cd "$(dirname "$0")/.." && pwd)"
PUP_VERSION="3.2.7"
GH_VERSION="2.108.0"

log() { printf '[cloud-bootstrap] %s\n' "$*"; }

link() {
	# link <target> <link path>: replace whatever is at <link path>.
	if mkdir -p "$(dirname "$2")" 2>/dev/null && rm -rf "$2" 2>/dev/null &&
		ln -s "$1" "$2" 2>/dev/null; then
		log "linked $2 -> $1"
	else
		log "could not link $2 (read-only?)"
		return 1
	fi
}

# Markers read by pybayov.machine and dev/link.tags.toml.
echo cloud >"$DOTFILES/.machine-profile"
echo git >"$DOTFILES/.agent-vcs"

# Skills that only make sense locally (e.g. `done`, for the local clone pool).
# Cloud sessions don't get them. agents.toml keeps the list on one line.
LOCAL_ONLY_SKILLS=" $(sed -n 's/^local_only_skills *= *\[\(.*\)\].*/\1/p' \
	"$DOTFILES/config/agents.toml" | tr -d '",') "
local_only() { case "$LOCAL_ONLY_SKILLS" in *" $1 "*) return 0 ;; esac; return 1; }

# spread_skills <dir>: one link per personal skill, minus the local-only ones.
spread_skills() {
	local dir=$1 skill name
	{ [ -L "$dir" ] && rm -f "$dir"; mkdir -p "$dir"; } 2>/dev/null || {
		log "could not create $dir (read-only?)"
		return 1
	}
	for skill in "$DOTFILES"/home/.agents/skills/*/; do
		name="$(basename "$skill")"
		[ -f "$skill/SKILL.md" ] && ! local_only "$name" || continue
		ln -sfn "${skill%/}" "$dir/$name"
	done
	log "linked personal skills into $dir"
}

# Instructions and skills. Only the shared instructions: config/AGENTS.local.md
# is for local agents.
link git "$DOTFILES/home/.agents/skills/vcs/ops"
spread_skills "$HOME/.agents/skills" || true
link "$DOTFILES/config/AGENTS.md" "$HOME/.claude/CLAUDE.md"
spread_skills "$HOME/.claude/skills" || true
# Only AGENTS.md: the VM's ~/.codex may already hold Codex's own login and
# config, and our local config.toml carries local paths and local-only hooks.
link "$DOTFILES/config/AGENTS.md" "$HOME/.codex/AGENTS.md" || home_read_only=1

# Codex cloud chats have a read-only home and start in /workspace, the folder
# that holds the repos (and our clone). Codex reads AGENTS.md from the folder
# it starts in, so we write the instructions there. We skip this when the home
# links worked, because Claude also reads CLAUDE.md files in parent folders and
# would get the instructions twice.
#
# Skills can't go there the same way. Codex mounts /workspace/.agents
# read-only, and it only registers skills at the start of a chat, from the
# folder it starts in. So we append the list of personal skills to the
# instructions, with the path of each SKILL.md, and the agent reads the one
# that fits the task.
#
# list_skills <SKILL.md...>: one line per skill the agent may pick by itself,
# with its SKILL.md path and description. Slash-only skills
# (disable-model-invocation in Claude) get a single line with just their names,
# because Codex doesn't read that setting and their descriptions only add bloat
# for skills the agent shouldn't start on its own. All the paths given must
# share one skills folder. Local-only skills are left out, personal or repo.
list_skills() {
	local skill name desc manual=""
	for skill in "$@"; do
		[ -f "$skill" ] || continue
		name="$(basename "$(dirname "$skill")")"
		local_only "$name" && continue
		if grep -q '^disable-model-invocation: *true' "$skill"; then
			manual="$manual${manual:+, }$name"
			continue
		fi
		desc="$(sed -n 's/^description: *//p' "$skill" | head -1)"
		printf -- '- `%s`: %s\n' "$skill" "$desc"
	done
	if [ -n "$manual" ]; then
		printf -- '- Only when the user names them (`/name`): %s. Each is `<name>/SKILL.md` in `%s`.\n' \
			"$manual" "$(dirname "$(dirname "$1")")"
	fi
}

# The repo's own skills. Symlinked ones are the personal skills that
# link_repo_skills adds, and they are already listed above.
repo_skill_list() {
	local repo=$1 dir="" d files=()
	if [ -e "$repo/.claude/skills" ]; then
		dir="$(cd "$repo/.claude/skills" && pwd -P)"
	elif [ -d "$repo/.agents/skills" ]; then
		dir="$(cd "$repo/.agents/skills" && pwd -P)"
	fi
	[ -n "$dir" ] || return 0
	for d in "$dir"/*/; do
		d="${d%/}"
		[ -L "$d" ] || files+=("$d/SKILL.md")
	done
	[ ${#files[@]} -eq 0 ] || list_skills "${files[@]}"
}

write_workspace_agents_md() {
	local out=$1 ws repo
	ws="$(dirname "$out")"
	{
		cat "$DOTFILES/config/AGENTS.md"
		# Chats don't see the environment's Start skill, so the PATH hint for
		# the CLIs we install (gh, pup, lq) goes here.
		if [ -n "${AGENT_BIN:-}" ]; then
			printf '\n## Cloud CLIs\n\n'
			printf 'The setup installs CLIs (`gh`, `pup` for Datadog, `lq` for Linear) in\n'
			printf '`%s`. Run `export PATH="%s:$PATH"` in each shell before using them.\n' "$AGENT_BIN" "$AGENT_BIN"
		fi
		printf '\n## Skills\n\n'
		printf 'Skills are not registered in this environment, because chats start in\n'
		printf '%s and not inside a repo. When a task fits one, or the user names it\n' "$ws"
		printf '(e.g. "/phrasing"), read its SKILL.md and follow it. Paths inside a\n'
		printf 'skill are relative to its folder.\n\n### Personal\n\n'
		list_skills "$DOTFILES"/home/.agents/skills/*/SKILL.md
		# Chats also don't load a repo's own AGENTS.md, for the same reason.
		for repo in "$ws"/*/; do
			repo="${repo%/}"
			[ -d "$repo/.git" ] || continue
			# dotfiles' skills are the personal ones, listed above.
			[ "$(cd "$repo" && pwd -P)" = "$(cd "$DOTFILES" && pwd -P)" ] && continue
			printf '\n### %s\n\n' "$(basename "$repo")"
			if [ -f "$repo/AGENTS.md" ] || [ -f "$repo/CLAUDE.md" ]; then
				printf 'Before working in this repo, read `%s/AGENTS.md` (or CLAUDE.md), and\n' "$repo"
				printf 'the AGENTS.md of each folder you change.\n\n'
			fi
			repo_skill_list "$repo"
		done
	} >"$out.tmp" && rm -rf "$out" && mv "$out.tmp" "$out" &&
		log "wrote $out ($(wc -c <"$out" | tr -d ' ') bytes)" ||
		log "could not write $out"
}
if [ -n "${home_read_only:-}" ]; then
	write_workspace_agents_md "$(dirname "$DOTFILES")/AGENTS.md"
fi

# Personal skills inside each repo, for agents that only read repo skills.
link_repo_skills() {
	local repo=$1 dir skill name
	[ -d "$repo/.git" ] || {
		log "$repo is not a git repo, skipping repo skills"
		return
	}
	# Use the folder `.claude/skills` really points at (haka links it to
	# .agents/skills), so Codex sees the same links.
	if [ -e "$repo/.claude/skills" ]; then
		dir="$(cd "$repo/.claude/skills" && pwd -P)"
	elif [ -d "$repo/.agents/skills" ]; then
		dir="$(cd "$repo/.agents/skills" && pwd -P)"
	else
		dir="$repo/.claude/skills"
		mkdir -p "$dir"
	fi
	for skill in "$DOTFILES"/home/.agents/skills/*/; do
		name="$(basename "$skill")"
		[ -f "$skill/SKILL.md" ] && ! local_only "$name" || continue
		if [ -e "$dir/$name" ] && [ ! -L "$dir/$name" ]; then
			log "$dir/$name exists in the repo, keeping the repo's version"
			continue
		fi
		ln -sfn "${skill%/}" "$dir/$name"
		grep -qxF "/${dir#"$repo"/}/$name" "$repo/.git/info/exclude" 2>/dev/null ||
			echo "/${dir#"$repo"/}/$name" >>"$repo/.git/info/exclude"
	done
	log "linked personal skills into $dir"
}

if [ $# -eq 0 ]; then
	for repo in "$(dirname "$DOTFILES")"/*/; do
		repo="$(cd "$repo" && pwd -P)"
		[ -d "$repo/.git" ] && [ "$repo" != "$DOTFILES" ] && set -- "$@" "$repo"
	done
	top="$(git rev-parse --show-toplevel 2>/dev/null || true)"
	if [ -n "$top" ] && [ "$top" != "$DOTFILES" ]; then
		case " $* " in *" $top "*) ;; *) set -- "$@" "$top" ;; esac
	fi
fi
for repo in "$@"; do
	link_repo_skills "$(cd "$repo" && pwd -P)" || log "failed to link skills into $repo"
done

# CLIs from their GitHub releases, checked against the release checksums. We
# install to /usr/local/bin when we can, because agent sessions may not have
# ~/.local/bin on PATH.
#
# AGENT_BIN picks the folder instead. Codex cloud needs it, because there the
# home folder can be read-only and only /workspace is writable, so its setup
# script passes a folder its startup instructions put on PATH.
pick_bin() {
	local dir
	for dir in ${AGENT_BIN:-} /usr/local/bin "$HOME/.local/bin"; do
		mkdir -p "$dir" 2>/dev/null && [ -w "$dir" ] && {
			echo "$dir"
			return
		}
	done
	return 1
}
BIN="$(pick_bin)" || {
	log "no writable folder for CLIs, set AGENT_BIN"
	exit 0
}
export PATH="$BIN:$PATH"

case "$(uname -m)" in
x86_64 | amd64) ARCH_UPPER=x86_64 ARCH_GO=amd64 ;;
aarch64 | arm64) ARCH_UPPER=arm64 ARCH_GO=arm64 ;;
*) ARCH_UPPER="" ARCH_GO="" ;;
esac

# install_release <name> <release base url> <tarball> <checksums file> <path of binary in tarball>
install_release() {
	local name=$1 base=$2 tarball=$3 sums=$4 inner=$5 tmp
	if command -v "$name" >/dev/null 2>&1; then
		log "$name already installed"
		return
	fi
	if [ -z "$ARCH_GO" ]; then
		log "unsupported arch $(uname -m), skipping $name"
		return
	fi
	tmp="$(mktemp -d)"
	if curl -fsSL -o "$tmp/$tarball" "$base/$tarball" &&
		curl -fsSL -o "$tmp/sums.txt" "$base/$sums" &&
		(cd "$tmp" && grep " ${tarball}\$" sums.txt | sha256sum -c -) &&
		tar -xzf "$tmp/$tarball" -C "$tmp" &&
		install -m 0755 "$tmp/$inner" "$BIN/$name"; then
		log "installed $name to $BIN"
	else
		log "failed to install $name, skipping it"
	fi
	rm -rf "$tmp"
}

# gh: GitHub auth comes from the cloud platform's GitHub integration.
install_release gh \
	"https://github.com/cli/cli/releases/download/v${GH_VERSION}" \
	"gh_${GH_VERSION}_linux_${ARCH_GO}.tar.gz" \
	"gh_${GH_VERSION}_checksums.txt" \
	"gh_${GH_VERSION}_linux_${ARCH_GO}/bin/gh"

# pup (Datadog CLI): auth comes from DD_ACCESS_TOKEN and DD_SITE. The cloud
# platform puts the real token in through its network proxy.
install_release pup \
	"https://github.com/DataDog/pup/releases/download/v${PUP_VERSION}" \
	"pup_${PUP_VERSION}_Linux_${ARCH_UPPER}.tar.gz" \
	"pup_${PUP_VERSION}_checksums.txt" \
	pup

# lq (Linear GraphQL): a script in dotfiles, so we link it. It needs jq. Auth
# comes from LINEAR_API_KEY, a placeholder the cloud's network proxy replaces
# with the real key.
link "$DOTFILES/home/.local/bin/lq" "$BIN/lq" || true
command -v jq >/dev/null 2>&1 || log "jq is missing, lq won't work"

# Check the result against config/agents.toml. It reports, it doesn't fail the
# setup, so a drifted item never blocks a cloud session from starting.
if command -v python3 >/dev/null 2>&1; then
	# With a read-only home we're in Codex cloud, where the Claude cloud checks
	# can only fail.
	python3 "$DOTFILES/dev/agent-doctor.py" --where cloud ${home_read_only:+--agent codex-cloud} || log "agent-doctor found differences (see above)"
fi
exit 0
