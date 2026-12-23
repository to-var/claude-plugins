#!/usr/bin/env bash
# Menu shown in every new terminal: resume a tmux session, or open something new.
# Written by tovar-tmux-skin, do not edit by hand. Your shell startup file calls it.
# Exit 0: tmux was used, so the login shell can close. Any other code: stay in a plain shell.
here=$(cd "$(dirname "$0")" && pwd)
command -v tmux >/dev/null 2>&1 || exit 10

# $1 = header. Reads "key label" lines, prints the key of the choice (nothing for back).
pick() {
  if command -v fzf >/dev/null 2>&1; then
    fzf --with-nth=2.. --layout=reverse --height=100% --no-sort --cycle \
        --prompt='tmux> ' --header="$1" --bind=tab:down,btab:up | cut -d' ' -f1
    return
  fi
  local keys=() line n=0 answer
  printf '\n%s\n' "$1" >&2
  while IFS= read -r line; do
    n=$((n + 1)); keys[n]=${line%% *}
    printf '  %d) %s\n' "$n" "${line#* }" >&2
  done
  printf 'Number (Enter for 1, q to leave): ' >&2
  read -r answer </dev/tty || return
  answer=${answer:-1}
  case $answer in *[!0-9]*) return ;; esac
  printf '%s\n' "${keys[answer]}"
}

sessions() { # Most recently used first: "<id> <label>"
  tmux list-sessions -F '#{session_activity} #{session_id} #{session_name}  (#{t/p:session_activity}, #{session_windows} win#{?session_attached, - attached elsewhere,})  #{W:#{window_name} }' 2>/dev/null |
    sort -rn | cut -d' ' -f2-
}

# Prints a session id. Only asks when there is more than one session.
target() {
  if [ "$(sessions | wc -l)" -eq 1 ]; then
    sessions | cut -d' ' -f1
  else
    sessions | pick "$1"
  fi
}

new_session() {
  local name
  read -erp 'Session name (Enter for automatic): ' name || return 1
  name=${name//[.:]/_}
  if [ -n "$name" ]; then
    tmux new-session -A -s "$name" -c "$HOME"
  else
    tmux new-session -c "$HOME"
  fi
  exit
}

# After a reboot, bring back the last saved sessions.
[ -n "$(sessions)" ] || "$here/state.sh" restore 2>/dev/null

while :; do
  if [ -z "$(sessions)" ]; then
    echo 'No tmux sessions running, starting a new one.'
    new_session || exit 10
  fi

  choice=$(
    {
      sessions | sed 's/ / Resume       /'
      echo 'window New window   (tab) in a session'
      echo 'pane New pane     (split) in a session'
      echo 'session New session'
      echo 'shell Plain shell  (no tmux)'
    } | pick 'Enter: select   Esc: plain shell'
  )

  case $choice in
    \$*) tmux attach-session -t "$choice"; exit ;;
    window)
      id=$(target 'New window in which session?   Esc: back')
      [ -n "$id" ] || continue
      tmux new-window -t "$id:" -c "$HOME" \; attach-session -t "$id"; exit ;;
    pane)
      id=$(target 'Split which session?   Esc: back')
      [ -n "$id" ] || continue
      tmux split-window -h -t "$id:" -c "$HOME" \; attach-session -t "$id"; exit ;;
    session) new_session ;;
    *) exit 10 ;;
  esac
done
