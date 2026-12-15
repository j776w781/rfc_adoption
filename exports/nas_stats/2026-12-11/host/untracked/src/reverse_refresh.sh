#!/usr/bin/bash
set -euo pipefail


SOURCES=(ripe afrinic apnic arin lacnic)


for source in "${SOURCES[@]}"; do
	echo "=== $source ==="
	python3 -m parallel_effort.cli timeline \
		--input "${source}_rir_month.parquet" \
		--tld "$source" \
		--out "${source}_timeline_EVENTS.png" \
		--events sentiment cve
done

echo "Done."
