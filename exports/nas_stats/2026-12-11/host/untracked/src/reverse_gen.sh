#!/usr/bin/bash
set -euo pipefail


SOURCES=(ripe afrinic apnic arin lacnic)


for source in "${SOURCES[@]}"; do
	echo "=== $source ==="
	python3 -m parallel_effort.cli scan \
		--cache-root "../out/reverse/corpus/" \
		--source "$source" \
		--checkpoint-dir "out/${source}_checkpoints"
	

	python3 -m parallel_effort.cli merge \
		--checkpoint-dir "out/${source}_checkpoints" \
		--source "$source" \
		--out "${source}_delegation_month.parquet" \
		--by-period \
		--chunk-months 6 \
		--intermediate-dir "out/${source}_by_period" \
		--csv

	
	python3 -m parallel_effort.cli rollup \
		--input "${source}_delegation_month.parquet" \
		--out "${source}_rir_month.parquet" \
		--csv

	python3 -m parallel_effort.cli timeline \
		--input "${source}_rir_month.parquet" \
		--tld "$source" \
		--out "${source}_timeline.png"


done


echo "Done."
