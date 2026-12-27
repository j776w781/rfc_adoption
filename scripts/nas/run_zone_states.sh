#!/usr/bin/env bash
# The second NAS job in one command: check, run, pack. Prints the one file to upload.
#
#   bash scripts/nas/run_zone_states.sh                     # from your usual checkout, on this branch
#   bash scripts/nas/run_zone_states.sh /path/to/checkout   # from a separate worktree: the checkout with the run
#
# Safe to stop (Ctrl-C) and run again: it carries on where it stopped.
# Extra arguments are passed to zone_states.py (for example --roots DIR if there is no inventory).
set -euo pipefail
cd "$(dirname "$0")/../.."
PY=${PYTHON:-python3}
OUT=${ZS_OUT:-exports/nas_stats/zone_states_v17}
args=(--out "$OUT")
if [ $# -ge 1 ] && [ -d "$1" ]; then args+=(--host-repo "$1"); shift; fi
args+=("$@")

# one worker per 24 GB of free memory (a .se or .ch day needs about 20 GB), between 1 and 4
avail_gb=$(awk '/MemAvailable/ {print int($2 / 1048576)}' /proc/meminfo 2>/dev/null || echo 0)
workers=$(( avail_gb / 24 )); [ "$workers" -lt 1 ] && workers=1; [ "$workers" -gt 4 ] && workers=4

echo "== 1/3 check (a few minutes)"
"$PY" scripts/nas/zone_states.py --check "${args[@]}"
echo "== 2/3 the job: $workers worker(s), many hours. Ctrl-C is safe; run this command again to carry on."
if ! "$PY" scripts/nas/zone_states.py --workers "$workers" "${args[@]}"; then
    echo "Not finished yet. Run the same command again; it carries on where it stopped."
    exit 1
fi
echo "== 3/3 packing"
file="$(dirname "$OUT")/zone_states_v17_$(date +%Y%m%d).tar.gz"
tar -czf "$file" -C "$(dirname "$OUT")" "$(basename "$OUT")"
echo
echo "Done. Upload this one file: $(cd "$(dirname "$file")" && pwd)/$(basename "$file") ($(du -h "$file" | cut -f1))"
echo "Do not send out/zone_states_tasks/: it holds domain names. Delete it once the upload is confirmed."
