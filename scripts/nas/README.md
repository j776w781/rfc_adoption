# Getting the full-run numbers off the NAS

The full OpenINTEL run, with every TLD up to 2026-09 and .fr, exists only on the host that can reach the NAS. Without it:

- The laptop copy of the forward data stops at 2023-12.
- Nothing about 2024–26 can be checked off the NAS: the NSEC3 drop, the newer papers, or any current share.

`export_stats.py` runs **on that host**:

- **It reads** the run's two monthly tables. These hold aggregate counts per source, month and value (for example algorithm 13), with no domain names. It also reads the analysis outputs.
- **It writes** one folder of CSV and JSON plus `SUMMARY.md`.
- **It does not touch** the raw corpus. It changes nothing in the run.

## What to run (on the NAS host, from the repo root)

```bash
git fetch origin && git switch organize-nas-stats   # this branch

# 1. Does it find the run? (reads only the column headers, writes nothing)
python scripts/nas/export_stats.py --check

# 2. Export (a few minutes; the papers/blogs test is the slow part)
python scripts/nas/export_stats.py
```

If the run is not in `out/openintel_full/`, point the script at it with one of these:

- `--run-dir /path/to/openintel_full`;
- `--server-run DIR --panel-run DIR`;
- the environment variables `DNSSEC_SERVER_RUN` and `DNSSEC_PANEL_RUN`, the same ones the other scripts use.

**Requirements:** pandas, numpy and pyarrow. The `stages` block also needs pydantic. The run's own environment has all of these.

## Sending it back

The output goes to `exports/nas_stats/<date>/`, with a `.tar.gz` of the same folder next to it. Send it back in one of two ways:

- **Commit the folder to this branch.** It is a few MB. The `.tar.gz` is gitignored.
  ```bash
  git add exports/nas_stats/<date> && git commit -m "NAS stats export <date>" && git push
  ```
- **Or send the `.tar.gz`** any way that works.

If a block fails, the others still finish:

- Its traceback is in `errors/<block>.txt`.
- `SUMMARY.md` lists the blocks that failed.
- The script exits with code 1.

Send the folder anyway.

## What comes back, and which open question it answers

| Folder | Files | Answers |
|---|---|---|
| `manifest.json` | Host, git commit, package versions, and each input file's size, sha256 and month range | Which run the numbers come from. |
| `coverage/` | `months_by_source.csv` (first and last month, gaps, measured days), the run's `coverage.json` and `run_config.json`, `measurement_breaks.json` | Does every TLD reach 2026-09? Which months are masked as measurement breaks? |
| `adoption/` | `adoption_monthly.csv` (DS, DNSKEY and RRSIG share per TLD per month; reverse DS share for the panel and each RIR), `adoption_latest.csv`, `adoption_year_end.csv` | The current shares to quote (e.g. .se DS 62.5% at 2026-09, reverse panel 0.879%), and the change since 2023-12. |
| `nsec3/` | `nsec3_monthly.csv` (shares with 0, >0, >50 … iterations; opt-out; salt), `nsec3_iterations_values.csv`, `nsec3_drops.csv` | **The exact month each TLD's NSEC3 drop happened** (handoff 10 §6 step 2). |
| `algorithms/` | `share_monthly.csv`, `first_seen.csv` (first sighting, ≥10 names, ≥1%, ≥10%, last sighting) | The conflicting Ed25519 first-seen dates and whether GOST (12) appears at all (inventory §6 items 2 and 6). |
| `stages/` | `bottom_up` / `top_down` / `comparison` / `cross_reference` for the server and panel runs, `stage_counts.json` | Re-derives the "18 partial, 12 common" counts and the onset times. The only source for these today is a stale summary. |
| `events/` | Papers, blogs and RFCs vs adoption on the full run (`scripts/events_vs_adoption.py`): tests, per-event values, metric agreement, verdict agreement | Repeats the "first look" with the 2024–26 papers inside the data window. |
| `phase7/` | Copies of `out/analysis/software_vs_adoption*` and `prevalence_metrics*`, plus `provenance.json` | The full-run Phase 7 numbers, with a check that they were built from this run. |
| `timelines/` | The two monthly tables themselves | Everything else can then be recomputed here, without the NAS. |

## Checked against the laptop copy

The same command, run on the local copy (`--server-run out/server_run --panel-run out/panel_run`), reproduces the numbers already on the inventory page:

- the papers/blogs headline: 12-month test 0 of 29, 3-month test 11 of 95, all down;
- DS, DNSKEY and RRSIG agree in 47 of 54 cases;
- `metric_agreement.csv` matches;
- the adoption shares equal `scripts/software_vs_adoption.py`'s series (`tests/test_nas_export.py`).
