#!/usr/bin/bash
set -euo pipefail


TLDS=(ee fed.us gov li nu se)


for tld in "${TLDS[@]}"; do
	echo "=== $tld ==="
	python3 -m parallel_effort.cli merge \
		--checkpoint-dir "out/checkpoints" \
		--source "$tld" \
		--out "${tld}_domain_month.parquet" \
		--by-period \
		--chunk-months 6 \
		--intermediate-dir "out/${tld}_by_period" \
		--csv


	python3 -m parallel_effort.cli rollup \
		--input "${tld}_domain_month.parquet" \
		--out "${tld}_tld_month.parquet" \
		--csv

done


echo "Done."
