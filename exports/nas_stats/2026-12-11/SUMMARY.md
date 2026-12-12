# NAS stats export

> **Note added on the laptop, 12 Dec 2026.** Read `review/README.md` next to this file for what the export
> shows. Changed since Josh committed it: `host/untracked/src/out/` (21,027 per-day status files) is now
> one table, `host/src_out_day_status.csv`; the per-domain table `host/untracked/src/fed.us_domain_month.csv`
> is removed; `phase7/` is removed because it was a copy of the laptop files in `out/analysis/` (rebuilt
> from this run in `review/phase7/`). The rest of this file is as generated on the host.

- Generated on host `joshhost` at git commit `4713811701`.
- Server run: `/home/josh/rfc_adoption/out/openintel_full/server/timeline_monthly.parquet`, months ['2009-04', '2026-09'], 87938 rows.
- Panel run: `/home/josh/rfc_adoption/out/openintel_full/panel/timeline_monthly.parquet`, months ['2009-04', '2026-09'], 9327 rows.

## Blocks

| Block | Status | Seconds |
|---|---|---|
| inputs | ok | 0.1 |
| coverage | ok | 0.1 |
| adoption | ok | 0.2 |
| nsec3 | ok | 0.3 |
| algorithms | ok | 1.1 |
| stages | ok | 1.2 |
| events | ok | 4.7 |
| phase7 | ok | 0.0 |
| timelines | ok | 0.0 |
| host | ok | 1.7 |

## Coverage

| run | source | basis | first_month | last_month | months_present | months_in_span |
|---|---|---|---|---|---|---|
| server | afrinic | reverse | 2009-04 | 2026-09 | 200 | 210 |
| server | apnic | reverse | 2009-04 | 2024-12 | 179 | 189 |
| server | arin | reverse | 2009-04 | 2026-09 | 200 | 210 |
| server | ch | zonefile | 2020-05 | 2026-09 | 77 | 77 |
| server | ee | zonefile | 2019-07 | 2026-09 | 87 | 87 |
| server | fed.us | zonefile | 2017-05 | 2022-10 | 66 | 66 |
| server | fr | zonefile | 2022-08 | 2024-02 | 19 | 19 |
| server | gov | zonefile | 2017-05 | 2026-09 | 113 | 113 |
| server | lacnic | reverse | 2009-04 | 2026-09 | 200 | 210 |
| server | li | zonefile | 2020-05 | 2026-09 | 77 | 77 |
| server | nu | zonefile | 2016-06 | 2026-09 | 124 | 124 |
| server | ripe | reverse | 2009-04 | 2026-09 | 200 | 210 |
| server | se | zonefile | 2016-06 | 2026-09 | 124 | 124 |
| panel | _pooled-afrinic-arin | reverse | 2009-04 | 2026-09 | 200 | 210 |
| panel | afrinic | reverse | 2009-04 | 2026-09 | 200 | 210 |
| panel | arin | reverse | 2009-04 | 2026-09 | 200 | 210 |

## Adoption at the last month

Share of domains (forward: of NS-delegated names; reverse: of delegations). `change_since_2023_12_pp` is the change since the end of the laptop's copy.

| corpus | source | metric | last_month | last_share_pct | share_at_2023_12_pct | change_since_2023_12_pp |
|---|---|---|---|---|---|---|
| forward | ch | ds | 2026-09 | 56.137 | 52.187 | +3.950 |
| forward | ch | dnskey | 2026-09 | 56.792 | 52.768 | +4.024 |
| forward | ch | rrsig | 2026-09 | 56.788 | 52.761 | +4.026 |
| forward | ee | ds | 2026-09 | 27.168 | 22.962 | +4.206 |
| forward | ee | dnskey | 2026-09 | 27.818 | 23.463 | +4.355 |
| forward | ee | rrsig | 2026-09 | 27.816 | 23.463 | +4.353 |
| forward | fr | ds | 2024-02 | 20.361 | 20.443 | -0.081 |
| forward | fr | dnskey | 2024-02 | 21.883 | 21.879 | +0.004 |
| forward | fr | rrsig | 2024-02 | 21.880 | 21.875 | +0.004 |
| forward | gov | ds | 2026-09 | 13.038 | 16.100 | -3.062 |
| forward | gov | dnskey | 2026-09 | 15.160 | 18.177 | -3.017 |
| forward | gov | rrsig | 2026-09 | 15.109 | 18.124 | -3.014 |
| forward | li | ds | 2026-09 | 35.795 | 33.648 | +2.147 |
| forward | li | dnskey | 2026-09 | 36.942 | 34.799 | +2.143 |
| forward | li | rrsig | 2026-09 | 36.936 | 34.782 | +2.154 |
| forward | nu | ds | 2026-09 | 59.154 | 56.623 | +2.531 |
| forward | nu | dnskey | 2026-09 | 62.533 | 60.333 | +2.200 |
| forward | nu | rrsig | 2026-09 | 62.530 | 60.330 | +2.201 |
| forward | se | ds | 2026-09 | 62.543 | 60.639 | +1.904 |
| forward | se | dnskey | 2026-09 | 64.239 | 62.767 | +1.471 |
| forward | se | rrsig | 2026-09 | 64.235 | 62.765 | +1.470 |
| reverse_panel | _pooled-afrinic-arin | ds | 2026-09 | 0.879 | 0.611 | +0.268 |

No share (fewer than 30 names in every month): fed.us (forward, at most 5 names).

## NSEC3: when each TLD's share of names with more than 0 iterations fell

| source | pre_level_2022_23_median_pct | largest_1m_fall_month | largest_1m_fall_pp | largest_3m_fall_end_month | first_month_below_half_of_pre_level | last_month | last_pct |
|---|---|---|---|---|---|---|---|
| ch | 89.1 | 2025-05 | -48.5 | 2025-05 | 2025-05 | 2026-09 | 14.2 |
| ee | 99.9 | 2024-10 | -50.1 | 2024-11 | 2024-10 | 2026-09 | 1.1 |
| fr | 95.3 | 2023-02 | -1.0 | 2023-04 | — | 2024-02 | 95.0 |
| gov | 99.7 | 2024-11 | -27.7 | 2025-01 | 2025-03 | 2026-09 | 47.9 |
| li | 87.4 | 2025-05 | -39.4 | 2025-06 | 2025-05 | 2026-09 | 12.5 |
| nu | 91.5 | 2024-11 | -44.0 | 2024-12 | 2024-11 | 2026-09 | 10.1 |
| se | 96.7 | 2024-11 | -50.5 | 2024-12 | 2024-11 | 2026-09 | 5.2 |

## First sightings: GOST (12), Ed25519 (15), Ed448 (16), GOST digest (3)

| run | source | dimension | value | first_seen | first_month_10_names | first_partial_1pct | last_seen | last_share_pct |
|---|---|---|---|---|---|---|---|---|
| server | afrinic | digest_type_ds | 3 | 2020-03 | — | — | 2026-09 | 0.797 |
| server | apnic | algorithm_ds | 15 | 2024-04 | — | — | 2024-12 | 0.135 |
| server | apnic | digest_type_ds | 3 | 2017-09 | 2017-09 | 2017-09 | 2024-12 | 4.392 |
| server | arin | algorithm_ds | 15 | 2022-09 | 2025-02 | — | 2026-09 | 0.378 |
| server | arin | algorithm_ds | 16 | 2022-12 | — | — | 2026-09 | 0.049 |
| server | arin | digest_type_ds | 3 | 2011-05 | — | — | 2026-09 | 0.033 |
| server | ch | algorithm_dnskey | 15 | 2020-05 | 2020-05 | — | 2026-09 | 0.136 |
| server | ch | algorithm_dnskey | 16 | 2020-05 | 2022-12 | — | 2026-09 | 0.006 |
| server | ch | algorithm_ds | 15 | 2020-05 | 2020-08 | — | 2026-09 | 0.137 |
| server | ch | algorithm_ds | 16 | 2020-05 | 2022-12 | — | 2026-09 | 0.006 |
| server | ee | algorithm_dnskey | 15 | 2021-10 | — | — | 2026-09 | 0.010 |
| server | ee | algorithm_dnskey | 16 | 2023-02 | — | — | 2023-02 | 0.000 |
| server | ee | algorithm_ds | 15 | 2023-04 | — | — | 2026-09 | 0.010 |
| server | fr | algorithm_dnskey | 15 | 2022-08 | 2022-08 | — | 2024-02 | 0.004 |
| server | fr | algorithm_dnskey | 16 | 2022-08 | 2022-08 | — | 2024-02 | 0.002 |
| server | fr | algorithm_ds | 15 | 2022-08 | 2022-08 | — | 2024-02 | 0.004 |
| server | fr | algorithm_ds | 16 | 2022-08 | 2022-08 | — | 2024-02 | 0.002 |
| server | fr | digest_type_ds | 3 | 2022-08 | 2022-08 | — | 2024-02 | 0.002 |
| server | gov | algorithm_ds | 16 | 2024-10 | — | — | 2024-11 | 0.000 |
| server | li | algorithm_dnskey | 15 | 2020-09 | 2020-10 | 2020-12 | 2026-09 | 0.440 |
| server | li | algorithm_dnskey | 16 | 2021-01 | 2023-07 | — | 2026-09 | 0.017 |
| server | li | algorithm_ds | 15 | 2020-09 | 2020-10 | 2020-12 | 2026-09 | 0.448 |
| server | li | algorithm_ds | 16 | 2021-01 | 2023-07 | — | 2026-09 | 0.018 |
| server | nu | algorithm_dnskey | 15 | 2020-04 | 2020-04 | — | 2026-09 | 0.985 |
| server | nu | algorithm_dnskey | 16 | 2022-09 | — | — | 2022-10 | 0.000 |
| server | nu | algorithm_ds | 12 | 2019-05 | — | — | 2026-09 | 0.002 |
| server | nu | algorithm_ds | 15 | 2020-04 | 2020-04 | 2020-07 | 2026-09 | 1.041 |
| server | nu | digest_type_ds | 3 | 2023-01 | — | — | 2026-09 | 0.002 |
| server | ripe | algorithm_ds | 12 | 2013-01 | — | — | 2015-09 | 0.000 |
| server | ripe | algorithm_ds | 15 | 2022-09 | — | — | 2026-09 | 1.366 |
| server | ripe | digest_type_ds | 3 | 2011-05 | 2013-07 | 2013-07 | 2026-09 | 0.303 |
| server | se | algorithm_dnskey | 15 | 2019-01 | 2020-04 | 2020-05 | 2026-09 | 1.998 |
| server | se | algorithm_dnskey | 16 | 2021-03 | — | — | 2026-09 | 0.000 |
| server | se | algorithm_ds | 12 | 2019-08 | — | — | 2026-09 | 0.000 |
| server | se | algorithm_ds | 15 | 2019-01 | 2020-04 | 2020-05 | 2026-09 | 2.052 |
| server | se | algorithm_ds | 16 | 2021-03 | — | — | 2026-09 | 0.000 |
| server | se | digest_type_ds | 3 | 2016-06 | — | — | 2026-09 | 0.000 |
| panel | _pooled-afrinic-arin | algorithm_ds | 15 | 2022-09 | 2025-02 | — | 2026-09 | 0.351 |
| panel | _pooled-afrinic-arin | algorithm_ds | 16 | 2022-12 | — | — | 2026-09 | 0.046 |
| panel | _pooled-afrinic-arin | digest_type_ds | 3 | 2011-05 | — | — | 2026-09 | 0.107 |
| panel | afrinic | digest_type_ds | 3 | 2020-03 | — | — | 2026-09 | 0.797 |
| panel | arin | algorithm_ds | 15 | 2022-09 | 2025-02 | — | 2026-09 | 0.378 |
| panel | arin | algorithm_ds | 16 | 2022-12 | — | — | 2026-09 | 0.049 |
| panel | arin | digest_type_ds | 3 | 2011-05 | — | — | 2026-09 | 0.033 |

## Stage counts (bottom-up, re-run on this run)

- server: 30 configured, 24 seen, 17 reached partial (1%), 13 reached common (10%).
- panel: 30 configured, 14 seen, 11 reached partial (1%), 9 reached common (10%).

## Papers, blogs and RFCs vs adoption (first look)

Forward sources: se, nu, gov, fed.us, ee, ch, li, fr. Unusual means p < 0.10, so about 1 in 10 tests is unusual when nothing happens.

- masked, step12: 16 of 95 unusual (random months give about 9.5); up 13, down 3.
- masked, transient3: 3 of 95 unusual (random months give about 9.5); up 0, down 3.
- masked: DS, DNSKEY and RRSIG give the same verdict in 78 of 84 cases.
- unmasked, step12: 11 of 95 unusual (random months give about 9.5); up 8, down 3.
- unmasked, transient3: 5 of 95 unusual (random months give about 9.5); up 4, down 1.
- unmasked: DS, DNSKEY and RRSIG give the same verdict in 79 of 84 cases.

## Phase 7 outputs copied from the analysis folder

- Files: software_vs_adoption.json, software_vs_adoption_excluded.csv, software_vs_adoption_mapping.csv, software_vs_adoption_power.csv, software_vs_adoption_power_prevalence.csv, software_vs_adoption_prevalence_excluded.csv, software_vs_adoption_prevalence_mapping.csv, software_vs_adoption_q1.csv, software_vs_adoption_q1_releases.csv, software_vs_adoption_q2.csv, software_vs_adoption_q3.csv, software_vs_adoption_q4.csv, software_vs_adoption_q4_alignment.csv, software_vs_adoption_q5.csv, prevalence_metrics.csv, prevalence_metrics.json.
- Made from this run: False. If False, they come from another run; regenerate with `python scripts/run_openintel_full.py --main ... --step analyses` before quoting them.

## Monthly tables copied

- server: 1.1 MB
- panel: 0.1 MB

## The host checkout (what is not in git)

- `/home/josh/rfc_adoption` on branch `parallel`, last commit 4713811701418df367210e84b1cbc4c0477e9758 2026-12-10 ronelgazar scripts/nas: add the host block and --host-repo.
- 3 local commits not on GitHub; 0 changed tracked files; 64658 untracked files. Details: `host/git_state.json`; diff of source changes: `host/uncommitted.patch` (0 KB).
- Copied 21045 small untracked source files to `host/untracked/` (21352 skipped, see `host/untracked_skipped.csv`). **Look through `host/untracked/` and delete anything private before committing this folder.**
- File list of out/ and reporting/: `host/files.csv` (470 files, 13 large folders counted, not listed). Names and sizes only.
- Run-folder reports copied: server/extract_warnings.json, panel/extract_warnings.json, panel/inventory.json, panel/timeline_monthly.csv.
- No per-TLD prevalence table found. If the timeline charts were made from one, rerun with `--block host --prevalence PATH`.

