# Run this configuration only on Cato machines
test "$MACHINE_PROFILE" = cato || return

# Added by OrbStack: command-line tools and integration
# This won't be added again if you remove it.
source ~/.orbstack/shell/init2.fish 2>/dev/null || :

set -gx JJ_DEFAULT_LOG_REVSETS 'trunk() | bookmarks() & trunk().. | mine() & trunk().. & ~(::(bookmarks() | remote_bookmarks()))'

# Cato-internal values (like the frontend dev PROXY_HOST) live in the private
# notes vault, because this repo is public.
set -l private ~/notes/20-knowledge/tools/cato-shell-env.fish
test -f $private; and source $private

# For `frontend` development
set -gx CMA_FRONTEND_REPO_PATH /Users/hagai.akibayov/projects/frontend

# For frontend local API gateway devcontainer
set -gx DOCKER_HUB_USER hagaiakibayov26971
set -gx GIT_USER hagai-akibayov_catonian
set -gx GIT_EMAIL hagai.akibayov@catonetworks.com
set -gx NODE_EXTRA_CA_CERTS $HOME/CatoNetworksTrustedRootCA.pem

# Mise - polyglot runtime manager (https://mise.jdx.dev)
status is-interactive && mise activate fish | source

# Datadog Personal Access Token for pup and the coding agents (Claude and
# Codex inherit it).
#
# The token lives in the macOS keychain, never in this repo. It expires after
# at most a year. When it's set, pup uses it in place of its OAuth login, so we
# skip it when it isn't stored and pup falls back to `pup auth login`.
set -gx DD_SITE datadoghq.com
if set -l token (security find-generic-password -s datadog-pat -w 2>/dev/null)
    set -gx DD_ACCESS_TOKEN $token
end
