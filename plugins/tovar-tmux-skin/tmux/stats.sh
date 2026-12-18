#!/bin/sh
# Prints CPU: 30% | RAM: 40% | HDD: 67% for the tmux status bar.
# Usage is measured since the last call (the status refresh), from /proc/stat.
state="${XDG_RUNTIME_DIR:-/tmp}/tmux-cpu.$(id -u)"
set -- $(head -n1 /proc/stat)
shift
idle=$(( $4 + $5 ))
total=0
for n in "$@"; do total=$(( total + n )); done
read -r pidle ptotal 2>/dev/null < "$state" || { pidle=0; ptotal=0; }
echo "$idle $total" > "$state"
dt=$(( total - ptotal )); di=$(( idle - pidle ))
[ "$dt" -gt 0 ] && pct=$(( (100 * (dt - di) + dt / 2) / dt )) || pct=0
ram=$(awk '/^MemTotal:/{t=$2} /^MemAvailable:/{a=$2} END{printf "%d", (100*(t-a)+t/2)/t}' /proc/meminfo)
hdd=$(df -P / | awk 'NR==2{sub("%","",$5); print $5}')
echo "CPU: ${pct}% | RAM: ${ram}% | HDD: ${hdd}%"
