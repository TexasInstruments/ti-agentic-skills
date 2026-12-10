#!/usr/bin/env bash
# capture.sh - list TI board consoles, or capture one to a log for a few seconds. Read-only:
# it opens the port, it does not flash or reset the board.
#
#   scripts/capture.sh --list
#   scripts/capture.sh [-p <port>] [-b <baud>] [-t <seconds>] [-o <log>] [-w <text>]
#
#   -p  serial device (default: the only TI XDS110 -if00 port, if there is exactly one)
#   -b  baud rate (default 115200)
#   -t  seconds to capture (default 15)
#   -o  log file (default console.log)
#   -w  stop early once this text is seen and exit 0; exit 1 if it never appears
#
# Start it BEFORE flashing or resetting the board, in the background, so the boot lines are kept:
#   scripts/capture.sh -t 20 -w 'Booting Zephyr' & ; <flash or reset> ; wait
set -u

list() {
    local l t
    if [ -d /dev/serial/by-id ]; then
        for l in /dev/serial/by-id/*; do
            [ -e "$l" ] || continue
            t=$(readlink -f "$l")
            printf '%s -> %s\n' "$l" "$t"
        done
    fi
    ls /dev/ttyUSB* /dev/ttyACM* 2>/dev/null | sed 's/^/device: /'
}

port="" baud=115200 secs=15 log=console.log want=""
while [ $# -gt 0 ]; do
    case "$1" in
        --list) list; exit 0 ;;
        -p) port=$2; shift 2 ;;
        -b) baud=$2; shift 2 ;;
        -t) secs=$2; shift 2 ;;
        -o) log=$2; shift 2 ;;
        -w) want=$2; shift 2 ;;
        -h|--help) sed -n '2,16p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'; exit 0 ;;
        *) echo "capture.sh: unknown option $1" >&2; exit 2 ;;
    esac
done

if [ -z "$port" ]; then
    mapfile -t cands < <(ls /dev/serial/by-id/*XDS110*-if00 2>/dev/null)
    if [ "${#cands[@]}" -ne 1 ]; then
        echo "capture.sh: found ${#cands[@]} XDS110 console ports; pass one with -p:" >&2
        if [ "${#cands[@]}" -gt 0 ]; then printf '  %s\n' "${cands[@]}" >&2; else list >&2; fi
        exit 2
    fi
    port=${cands[0]}
fi
[ -r "$port" ] && [ -w "$port" ] || {
    echo "capture.sh: no read/write access to $port (add the user to the 'dialout' group, then log in again)" >&2
    exit 2
}
if command -v fuser >/dev/null 2>&1 && fuser "$(readlink -f "$port")" >/dev/null 2>&1; then
    echo "capture.sh: $port is open in another program (close picocom/minicom/screen first)" >&2
    exit 2
fi

stty -F "$port" "$baud" raw -echo -echoe -echok cs8 -cstopb -parenb || exit 2
: > "$log"
timeout "$secs" cat "$port" >> "$log" &
pid=$!
echo "capturing $port at $baud for ${secs}s into $log"
rc=0
if [ -n "$want" ]; then
    rc=1
    end=$((SECONDS + secs))
    while [ $SECONDS -lt $end ] && kill -0 "$pid" 2>/dev/null; do
        if grep -qF -- "$want" "$log"; then rc=0; break; fi
        sleep 0.5
    done
    kill "$pid" 2>/dev/null
fi
wait "$pid" 2>/dev/null
tr -d '\r' < "$log"
[ -n "$want" ] && { [ $rc -eq 0 ] && echo "--- found: $want" || echo "--- not seen: $want"; }
exit $rc
