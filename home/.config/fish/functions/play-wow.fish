# Start the WoW /play session: a low-effort Claude that routes tickets, the daily
# log audit and our requests to subagents while we play. Arguments name the
# clients to watch, like `play-wow beta`. With none it watches the release.
function play-wow --description 'Start the WoW /play session'
    set -l here $PWD
    cd "/mnt/d/Gaming/World of Warcraft"; or return
    claude --name play-wow --effort low (string join ' ' -- /play $argv)
    cd $here
end
