#!/usr/bin/env bash
# Set up a cloud agent VM (Claude Code cloud, Codex cloud) with the same
# instructions and skills as the local agents.
#
# Run it from the cloud environment's setup script:
#
#   git clone --depth 1 https://github.com/bayov/dotfiles ~/dotfiles
#   ~/dotfiles/dev/cloud-bootstrap.sh
#
# We link only the agent files, not all of home/. The VM already has its own
# ~/.bashrc and friends, and our fish/starship setup isn't installed there, so
# running the full dev/link.py would fight the VM's files. What each agent
# should end up with is declared in config/agents.toml, and agent-doctor checks
# it at the end.
#
# Cloud agents use git, not jj, so the vcs skill's `ops` points at git/.
set -euo pipefail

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
	curl -fsSL -o "$tmp/$tarball" "$base/$tarball"
	curl -fsSL -o "$tmp/sums.txt" "$base/$sums"
	(cd "$tmp" && grep " ${tarball}\$" sums.txt | sha256sum -c -)
	tar -xzf "$tmp/$tarball" -C "$tmp"
	install -m 0755 "$tmp/$inner" "$BIN/$name"
	rm -rf "$tmp"
	log "installed $name to $BIN"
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
