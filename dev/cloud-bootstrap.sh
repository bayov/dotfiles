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
	mkdir -p "$(dirname "$2")"
	rm -rf "$2"
	ln -s "$1" "$2"
	log "linked $2 -> $1"
}

# Markers read by pybayov.machine and dev/link.tags.toml.
echo cloud >"$DOTFILES/.machine-profile"
echo git >"$DOTFILES/.agent-vcs"

# Instructions and skills.
link "$DOTFILES/home/.agents" "$HOME/.agents"
link git "$DOTFILES/home/.agents/skills/vcs/ops"
link "$DOTFILES/config/AGENTS.md" "$HOME/.claude/CLAUDE.md"
link "$DOTFILES/home/.agents/skills" "$HOME/.claude/skills"
# Only AGENTS.md: the VM's ~/.codex may already hold Codex's own login and
# config, and our local config.toml carries local paths and local-only hooks.
link "$DOTFILES/config/AGENTS.md" "$HOME/.codex/AGENTS.md"

# Repos the cloud's GitHub integration can't reach or can't push to (for
# example one on a company-managed account where the Claude app can't be
# installed, or one on a personal account). We use them over SSH, each with a
# deploy key that works for that one repo only.
#
# DEPLOY_REPOS is a space-separated list of "owner/name". Each repo's private
# key, in base64 on one line (environment variables can't hold newlines), is in
# DEPLOY_KEY_B64_<NAME>, where NAME is the repo name in upper case with any
# other character as "_" (notes -> DEPLOY_KEY_B64_NOTES). Each repo goes to
# ~/<name>. When it's already there (like ~/dotfiles, cloned read-only by the
# setup script), we switch its remote to the deploy key so pushes work.
use_deploy_repo() {
	local repo=$1 key_b64=$2 name dir key alias
	name="${repo##*/}"
	dir="$HOME/$name"
	key="$HOME/.ssh/deploy_$name"
	alias="github-deploy-$name"
	# Check before touching the repo, so a failure leaves its remote as it was.
	command -v ssh >/dev/null 2>&1 || return 1
	mkdir -p "$HOME/.ssh" && chmod 700 "$HOME/.ssh"
	printf '%s' "$key_b64" | base64 -d >"$key" || return 1
	chmod 600 "$key"
	grep -q "^github.com ssh-ed25519" "$HOME/.ssh/known_hosts" 2>/dev/null ||
		ssh-keyscan -t ed25519 github.com >>"$HOME/.ssh/known_hosts" 2>/dev/null
	grep -q "^Host $alias\$" "$HOME/.ssh/config" 2>/dev/null ||
		cat >>"$HOME/.ssh/config" <<-EOF_SSH
			Host $alias
			  HostName github.com
			  User git
			  IdentityFile $key
			  IdentitiesOnly yes
		EOF_SSH
	if [ -d "$dir/.git" ]; then
		git -C "$dir" remote set-url origin "git@$alias:$repo.git" || return 1
		if [ "$(git -C "$dir" rev-parse --is-shallow-repository)" = true ]; then
			git -C "$dir" fetch --unshallow origin || return 1
		fi
		git -C "$dir" pull --ff-only || return 1
	else
		git clone "git@$alias:$repo.git" "$dir" || return 1
	fi
	DEPLOY_CLONES="$DEPLOY_CLONES $dir"
	log "$repo ready at $dir, push enabled"
}

DEPLOY_CLONES=""
# The cloud image may not have an SSH client, which the deploy keys need.
if [ -n "${DEPLOY_REPOS:-}" ] && ! command -v ssh >/dev/null 2>&1; then
	{ apt-get update -qq && apt-get install -y -qq openssh-client; } >/dev/null 2>&1 &&
		log "installed openssh-client" || log "failed to install openssh-client"
fi
for repo in ${DEPLOY_REPOS:-}; do
	var="DEPLOY_KEY_B64_$(printf '%s' "${repo##*/}" | tr '[:lower:]' '[:upper:]' | tr -c 'A-Z0-9\n' '_')"
	if [ -z "${!var:-}" ]; then
		log "no $var set, skipping $repo"
		continue
	fi
	use_deploy_repo "$repo" "${!var}" || log "failed to set up $repo"
done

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
		[ -f "$skill/SKILL.md" ] || continue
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
for dir in $DEPLOY_CLONES; do
	[ "$(cd "$dir" && pwd -P)" != "$DOTFILES" ] && set -- "$@" "$dir"
done
for repo in "$@"; do
	link_repo_skills "$(cd "$repo" && pwd -P)" || log "failed to link skills into $repo"
done

# CLIs from their GitHub releases, checked against the release checksums. We
# install to /usr/local/bin when we can, because agent sessions may not have
# ~/.local/bin on PATH.
BIN=/usr/local/bin
[ -w "$BIN" ] || BIN="$HOME/.local/bin"
mkdir -p "$BIN"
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

# pup (Datadog CLI): auth comes from DD_API_KEY, DD_APP_KEY and DD_SITE, which
# the cloud platform injects as network secrets.
install_release pup \
	"https://github.com/DataDog/pup/releases/download/v${PUP_VERSION}" \
	"pup_${PUP_VERSION}_Linux_${ARCH_UPPER}.tar.gz" \
	"pup_${PUP_VERSION}_checksums.txt" \
	pup

# Check the result against config/agents.toml. It reports, it doesn't fail the
# setup, so a drifted item never blocks a cloud session from starting.
if command -v python3 >/dev/null 2>&1; then
	python3 "$DOTFILES/dev/agent-doctor.py" --where cloud || log "agent-doctor found differences (see above)"
fi
exit 0
