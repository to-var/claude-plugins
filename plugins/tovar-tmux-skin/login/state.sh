#!/usr/bin/env bash
# state.sh save     Snapshot all tmux sessions (tmux-state.timer runs this).
# state.sh restore  Bring them back, only if the snapshot predates this boot.
# Written by tovar-tmux-skin, do not edit by hand. Uses the scripts of tmux-resurrect.
export LC_ALL=C.UTF-8  # without UTF-8, tmux replaces the tabs in the snapshot
plugin=$(cd "$(dirname "$0")" && pwd)/resurrect/scripts
dir=${XDG_DATA_HOME:-$HOME/.local/share}/tmux/resurrect
boot=$(cat /proc/sys/kernel/random/boot_id 2>/dev/null) && command -v flock >/dev/null || exit 1  # Linux only
mkdir -p "$dir"
exec 9>"$dir/.lock"   # a save must never see a half done restore

case $1 in
  save)
    flock -n 9 || exit 0
    tmux has-session 2>/dev/null || exit 0
    "$plugin/save.sh" quiet 9>&- && echo "$boot" >"$dir/boot_id"
    ;;
  restore)
    flock -w 30 9 || exit 1
    tmux has-session 2>/dev/null && exit 0
    [ -s "$dir/last" ] || exit 1
    [ "$(cat "$dir/boot_id" 2>/dev/null)" != "$boot" ] || exit 1
    # The plugin expects one placeholder session named 0, and removes it.
    tmux new-session -d -s 0 -c "$HOME" 9>&- || exit 1
    TMUX=$(tmux display-message -p '#{socket_path},#{pid},0')
    export TMUX
    "$plugin/restore.sh" >/dev/null 2>&1 9>&-
    # It selects windows through an attached client, there is none yet.
    awk -F'\t' '$1=="pane" && $9==1 {print $2 ":" $3 "." $6}' "$dir/last" |
      while read -r p; do tmux select-pane -t "=$p"; done
    awk -F'\t' '$1=="window" && $5==1 {print $2 ":" $3}' "$dir/last" |
      while read -r w; do tmux select-window -t "=$w"; done
    echo "$boot" >"$dir/boot_id"
    ;;
  *) echo "usage: state.sh save|restore" >&2; exit 2 ;;
esac
