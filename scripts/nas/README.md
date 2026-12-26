# Getting the full-run numbers off the NAS

The full OpenINTEL run, with every TLD up to 2026-09 and .fr, exists only on the host that can reach the NAS. Without it:

- The laptop copy of the forward data stops at 2023-12.
- Nothing about 2024–26 can be checked off the NAS: the NSEC3 drop, the newer papers, or any current share.

`export_stats.py` runs **on that host**:

- **It reads** the run's two monthly tables. These hold aggregate counts per source, month and value (for example algorithm 13), with no domain names. It also reads the analysis outputs.
- **It writes** one folder of CSV and JSON plus `SUMMARY.md`.
- **It does not touch** the raw corpus. It changes nothing in the run.

## What to run (on the NAS host)

**A. If your checkout has no uncommitted changes**, from the repo root:

```bash
git fetch origin && git switch organize-nas-stats   # this branch

# 1. Does it find the run? (reads only the column headers, writes nothing)
python scripts/nas/export_stats.py --check

# 2. Export (a few minutes)
python scripts/nas/export_stats.py
```

**B. If you have local changes you don't want to touch**, run it from a separate worktree and point it at your usual checkout. Your checkout, its branch and its files stay as they are:

```bash
cd /path/to/your/rfc_adoption
git fetch origin && git worktree add ../rfc_adoption_nas origin/organize-nas-stats
cd ../rfc_adoption_nas
python scripts/nas/export_stats.py --host-repo /path/to/your/rfc_adoption --check
python scripts/nas/export_stats.py --host-repo /path/to/your/rfc_adoption
```

`--host-repo` tells the script where the run, `out/analysis` and your timeline tables are. When you are done, `git worktree remove ../rfc_adoption_nas` deletes the worktree.

If the run is not in `out/openintel_full/`, point the script at it with one of these:

- `--run-dir /path/to/openintel_full`;
- `--server-run DIR --panel-run DIR`;
- the environment variables `DNSSEC_SERVER_RUN` and `DNSSEC_PANEL_RUN`, the same ones the other scripts use.

**Requirements:** pandas, numpy and pyarrow. The `stages` block also needs pydantic. The run's own environment has all of these.

## Sending it back

The output goes to `exports/nas_stats/<date>/`, with a `.tar.gz` of the same folder next to it.

**Before sending, look through `host/untracked/`.** It holds copies of your small untracked scripts and data files (see the table below). Delete anything you don't want shared.

Then send it back in one of two ways:

- **Commit the folder to this branch.** It is a few MB. The `.tar.gz` is gitignored.
  ```bash
  git add exports/nas_stats/<date> && git commit -m "NAS stats export <date>"
  git push origin HEAD:organize-nas-stats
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
| `host/` | The per-TLD prevalence tables your timeline charts are drawn from (`parallel_effort rollup` output, found by their columns, also under `src/`); a list of the files in `out/` and `reporting/` (names, sizes, Parquet columns, no contents); the run folder's small reports; git state, local commits not on GitHub, the diff of uncommitted source changes and copies of small untracked scripts | Lets us redraw your timelines with the 69-RFC list and check your prevalence against ours, without asking you again. Never copied: tables with a domain-name column, files inside run-output folders (`out/`, `*checkpoints/`, `*_by_period/`, also under `src/`), files whose name looks like a secret or whose text holds a token. Credentials in remote URLs are replaced by `<redacted>`. At most 500 untracked files are copied. If your table isn't found, add `--prevalence PATH`. |

## After it comes back (on the laptop)

```bash
python scripts/nas/review_export.py exports/nas_stats/<date>
```

writes `exports/nas_stats/<date>/review/`: the fast/slow/never table, the NSEC3 group switches, and Josh's
per-TLD DS share against the main pipeline's. To rebuild Phase 7 on the full run, run the three analysis
scripts with `DNSSEC_SERVER_RUN` / `DNSSEC_PANEL_RUN` set to the export's `timelines/*.parquet` in a scratch
worktree (they overwrite `out/analysis/`). The 2026-12-11 export's `review/README.md` has the commands and
the results.

```bash
python scripts/nas/redraw_josh_timelines.py exports/nas_stats/<date>
```

redraws Josh's forward per-TLD timeline charts with his own plotting code, on shares of registered domains
instead of every queried name, into `review/josh_timelines_fixed/`.

## Checked against the laptop copy

The same command, run on the local copy (`--server-run out/server_run --panel-run out/panel_run`), reproduces the numbers already on the inventory page:

- the papers/blogs headline: 12-month test 0 of 29, 3-month test 11 of 95, all down;
- DS, DNSKEY and RRSIG agree in 47 of 54 cases;
- `metric_agreement.csv` matches;
- the adoption shares equal `scripts/software_vs_adoption.py`'s series (`tests/test_nas_export.py`).

## Second job: DNSSEC states and DNS operators (`zone_states.py`)

This job implements definition v1.7 (owner-approved 27 Dec 2026). It reads the raw daily files and returns counts only. It is the one host run that v1.7 plans for, so please run this version and no earlier one.

```bash
git fetch origin && git switch organize-nas-stats && git pull    # or the worktree of option B above
python scripts/nas/zone_states.py --check        # minutes: finds the files and the daily counts, plans the days
python scripts/nas/zone_states.py --workers 1    # the whole job: many hours; stop and restart any time
```

From a separate worktree (option B above), add `--host-repo /path/to/your/rfc_adoption` to both commands, so the job finds the run's inventory (`out/openintel_full/server/inventory.json`) and its per-day checkpoints.

**What it reads.** For each TLD (.se .nu .ch .li .ee .gov) and month, one snapshot day: the first day in the order 15, 14, 16, 13, … with at least 90% of the month's largest number of names answering NS. Those numbers come from the full run's per-day checkpoints, so no extra pass over the drives is needed; a day without a checkpoint is counted from its raw files. Days picked at 80% or 95% instead are also read, where they differ.

**What it computes.** For every resolving domain on each snapshot day: its DNSSEC state (secured, broken, island, …), why it is broken, which records it has, every feature (DS algorithm and digest, NSEC3 settings, opt-out, CDS/CDNSKEY), and its DNS operator. Then, for every pair of months up to 12 months apart, how many domains changed, by DNS operator.

**What it writes.** `exports/nas_stats/zone_states_v17/`:
- small CSV tables per day (`states.csv`, `quality.csv`, `features.csv`, …) and `snapshots.csv`;
- Parquet files: `operators_<tld>.parquet`, `transitions_<tld>_lag<NN>.parquet` (one per TLD and number of months between the two days, 01–12) and `reconciliation.parquet`;
- `manifest.json`, with the versions of the script, the Public Suffix List and the alias table, the sizes of all files, and any errors.

**Sending it back.** Commit the folder the same way as the first job, **unless the script says a file is over 90 MB** (GitHub refuses files over 100 MB). In that case, commit everything else and tell us the sizes listed under `over_90_mb` in `manifest.json`; we will arrange another way for those files.

**Memory and time.** Each worker reads one day at a time. Measured on the laptop, a day ten times the size of a .gov day took 8 s and 1.7 GB; a .se or .ch day is about ten times that again, so allow about 20 GB per worker and **start with `--workers 1`** unless the host has more than 48 GB free. The pairs step reads two per-domain tables at a time, needs less memory, and takes most of the time (an estimate: 10–20 hours in all).

**Stopping and restarting.** Stop it any time; the same command carries on where it stopped.
- Finished days, pairs and the per-domain tables are kept in `out/zone_states_tasks/<version>/`. That folder is gitignored, holds domain names, and must never be sent. It is tied to the exact versions of the script, the suffix list and the alias table, so a newer version never reuses old results. Delete it when the export has been received.
- If a worker dies (usually out of memory), rerun with fewer workers.
- If any task is still missing at the end, the script says so and exits with code 1.

**Privacy.**
- No measured domain name is written to the export.
- A DNS operator is named only if it serves at least 50 resolving domains in that TLD on that day (after merging brands by `operator_aliases.csv`); in a combined set like `a+b`, every member must pass on its own. Everything else is `other`.
- Every table is checked against these rules before it is written. A failed task records only the error type and the script's line numbers, never the message, which could quote a name.

**Pinned inputs.** `public_suffix_list.dat` (see `public_suffix_list.PIN`) and `operator_aliases.csv` (sources in `operator_aliases.md`) are part of this branch, so the host needs no internet access. Requirements: pandas, numpy and pyarrow, as for the first job.
