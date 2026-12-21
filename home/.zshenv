# Skip compinit's ownership check (compinit -u) in every zsh session.
#
# Homebrew cask upgrades leave WezTerm's completion file owned by _brew, and
# plain compinit then stops with an "insecure files" prompt. This must live in
# .zshenv because .zprofile (nvm's bash_completion) runs compinit before .zshrc.
ZSH_DISABLE_COMPFIX=true
