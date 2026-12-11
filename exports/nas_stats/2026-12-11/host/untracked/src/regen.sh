#!/usr/bin/env bash
set -euo pipefail


TLDS=(ch ee fed.us gov li nu se)


for tld in "${TLDS[@]}"; do
	echo "=== $tld ==="
	python3 -m parallel_effort.cli timeline \
		--input "${tld}_tld_month.parquet" \
		--tld "$tld" \
		--out "${tld}_timeline_EVENTS.png" \
		--events sentiment cve
	#	--events sentiment cve
done


echo "Done."
