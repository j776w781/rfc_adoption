# Review of the 2026-12-11 NAS export (done on the laptop, 12 Dec 2026)

Josh ran `scripts/nas/export_stats.py` on the NAS host on 11 Dec. This folder holds what was worked out
from it. Nothing here touches the raw corpus; everything comes from the export's own files.

Made by:

```
python scripts/nas/review_export.py exports/nas_stats/2026-12-11       # the four tables below
# Phase 7 again, on the full run (in a scratch worktree, because the scripts overwrite out/analysis/):
DNSSEC_SERVER_RUN=<export>/timelines/server_timeline_monthly.parquet \
DNSSEC_PANEL_RUN=<export>/timelines/panel_timeline_monthly.parquet \
  python scripts/prevalence_metrics.py && python scripts/software_vs_adoption.py && python reporting/prevalence_metrics.py
python scripts/nas/redraw_josh_timelines.py exports/nas_stats/2026-12-11 # josh_timelines_fixed/
```

| File | What it is |
|---|---|
| `fast_slow_never.csv` | The 30 features of the stage table, each put in one class, with years from the RFC to first sight, 1% and 10%, and where it is at 10% or more today |
| `nsec3_switches.csv` | Every abrupt switch since 2021 of a group of names away from one NSEC3 iteration count (the group halves or vanishes within 1–4 months) |
| `nsec3_drop_groups.csv` | The groups behind each TLD's biggest one-month fall |
| `nsec3_zero_share_monthly.csv` | Share of NSEC3 names with 0 iterations, per TLD and month, 2022 on |
| `josh_vs_main_ds_share.csv` | DS share in Josh's per-TLD tables against the main pipeline's, per source and month |
| `phase7/` | Phase 7 outputs rebuilt from this export's timelines (the export's own `phase7/` was a copy of the laptop files already in `out/analysis/`, and is removed) |
| `charts/` | The four prevalence charts from the same rebuild |
| `josh_timelines_fixed/` | Josh's forward per-TLD timeline charts redrawn by his own plotting code, on shares of registered domains (see finding 1) |

## Cleanup of the export (12 Dec)

- `host/untracked/src/out/` (21,027 per-day `*.status.json` files from Josh's `parallel_effort` scans) is
  folded into one table, `host/src_out_day_status.csv`, same fields, one row per file.
- `host/untracked/src/fed.us_domain_month.csv` is removed: it is a per-domain table (466 rows of
  `.fed.us` host names). The export must never carry those.
- `phase7/` is removed (byte-identical to `out/analysis/` on `parallel`, as its `provenance.json` said:
  "made from this run: False"). The rebuilt files are in `review/phase7/`.
- Lines 10–11 of `host/git_state.json` held a credential inside the remote URL; Josh removed it by hand
  before committing. The exporter now strips credentials itself (commit after `a176f743`).

## What the export shows

1. **The two pipelines count the same thing on reverse DNS and different things on forward TLDs.**
   On the five RIRs, Josh's tables and the main pipeline agree to within 0.00001 points in all 979
   source-months. On forward TLDs Josh's DS share is about 2.6 times lower (median; range 1.7–3.5), because his denominator is
   every name OpenINTEL queried (`www.`, `mail.`, …), and only the registered domain can have a DS. The
   2024–26 direction differs too: .ch 52.2% → 56.1% in the main pipeline, 19.8% → 18.9% in Josh's tables;
   .se 60.6% → 62.5% against 22.2% → 21.9%. Josh's forward timeline charts are built on his tables.

   **Redrawn on the laptop (`josh_timelines_fixed/`).** `scripts/nas/redraw_josh_timelines.py` builds his
   per-(tld, month) table from `adoption/adoption_monthly.csv` (share of registered domains) and runs his own
   `plot_tld_timeline`, unchanged, for his four variants (`<tld>_timeline.png`, `_EVENTS`, `_RFCs`,
   `_PAPER_CVE`) on .ch, .ee, .gov, .li, .nu and .se. `ds_share_josh_vs_fixed.png` puts his DS line next to
   the fixed one. What changes besides the scale:
   - from 2023-12 to 2026-09 DS share rose in five of the six TLDs (.ch +3.9 points, .ee +4.2, .li +2.2,
     .nu +2.6, .se +1.9) and fell only in .gov (−3.1, see finding 2); his charts show .ch, .li and .se flat
     or falling over the same months;
   - .ch's jump (2021-03 → 2023-03) is 6.9% → 50.9% of domains, not 3.4% → 19.6%;
   - DNSKEY and RRSIG now sit with DS (his RRSIG line, about 70% in .se, counted signed sub-names).
   `.fed.us` is not redrawn: the main pipeline sees at most 5 registered domains there and leaves the share
   blank, so his .fed.us chart is about host names. The charts use his defaults (the 46-RFC list); the
   `_PAPER_CVE` variant reads today's `data/papers/cve_papers.json`. `n_domains` in the fixed table is the
   most domains seen on one day that month, and the `*_count` columns are share × that, so the counts are
   approximate; the charts plot only the shares. His reverse (RIR) charts need no change.

   **Checked: same signed domains, different base (12 Dec).** His DS and DNSKEY counts match the main
   pipeline's within about 1.5% in the median month for every TLD, and within about 1% at both 2023-12 and
   2026-09. So the redraw keeps his signed domains and only changes what they are divided by. The base is
   the names that answered with NS records, i.e. delegated domains that resolved. Registered domains that
   don't resolve are not in it, so read the shares as "of resolving domains". His base adds the sub-names:
   2.3–3.0 names per domain, and that number grew from 2023-12 to 2026-09 in every TLD (.ch 2.66 → 2.98).
   That growth is why his lines look flat while signed domains grew faster than domains (.ch: signed
   1,229,000 → 1,386,000, +13%; domains 2,356,000 → 2,469,000, +5%). Three differences remain:
   - RRSIG is a different count, not only a different base. The main pipeline counts RRSIGs over the
     DNSKEY set (signed zone tops). His counts every name carrying any RRSIG, about 3 times as many.
   - His month counts a domain that was signed on any day of it; the main pipeline averages over the days.
     The two agree within 5% except in months of fast change (.ch and .li mid-2021 to mid-2022, up to 31%
     higher in his; .se and .nu 2017–19). That changes the shape of the .ch climb a little, not its ends.
   - .nu's share rose while its signed domains fell (about 118,000 → 108,000). Unsigned domains left
     faster, so the rise is not new signing.
2. **.gov's fall since 2023 (16.1% → 13.0%) is growth, not loss.** Signed .gov domains went from
   1,552 to 2,120 (+37%) while all .gov delegations went from 9,636 to 16,250 (+69%). .gov before 2019 is
   a much smaller measured set (1,275 names in 2017-06, 88% signed); do not compare across it.
3. **The NSEC3 drop of 2024–25 came in six waves.** About 1.2 million names, in groups that each
   shared one iteration count, moved to 0 iterations, each group within 1–3 months
   (`nsec3_switches.csv`):

   | Months | TLDs | Group (iterations) | Names, about |
   |---|---|---|---|
   | 2024-01 → 03 | .se, .nu | 10 | 63,000 + 7,000 |
   | 2024-08 → 10 | .ee | 5 (97% of .ee's NSEC3 names) | 37,000 |
   | 2024-09 → 12 | .se, .nu | 1, opt-out switched off at the same time (23% → 0.3% and 27% → 0.2%) | 356,000 + 57,000 |
   | 2024-10 → 12 | .se, .nu | 5 | 240,000 + 14,000 |
   | 2024-10 → 2025-01 | .gov | 1 (half of it; the 10-iteration group stayed) | 380 |
   | 2025-03 → 05 | .ch, .li | 1 | 425,000 + 6,000 |

   Counted per TLD, that is 10 group switches; the CSV also has a small one (.li, 8 iterations, about 350
   names, 2024-07 → 08) and the 2021 switches in .ch, .li and .nu.

   TLDs that share a hosting market switch in the same month (.se with .nu, .ch with .li). Only the first
   switch falls in the KeyTrap month (Feb 2024); the rest come 8–15 months after it and 1–10 months after
   BIND 9.20 (Jul 2024). The pattern is what a few large operators changing their signer settings would
   look like. Which operators they are needs NS data (the per-operator job). There is no measurement break
   in 2020–26 (`coverage/measurement_breaks.json`).
4. **Fast, slow, never** (`fast_slow_never.csv`; share of all measured names; 1% = in use, 10% = common):
   - fast (10% within 3 years): RSA/SHA-256 (RFC 5702, 2.1 years) and the RSA/SHA-1 NSEC3 alias (RFC 5155, 1.4);
   - slow: ECDSA P-256 (RFC 6605, 6.8 years) and SHA-384 DS digests (RFC 6605, 9.3 years; 47% of .ch and 42% of .li today);
   - stuck between 1% and 10%: Ed25519, RSA/SHA-512, the GOST digest, CDS delete;
   - never above 1%: GOST, ECDSA P-384, Ed448, the GOST-2012 digest;
   - never seen: SM2/SM3, SM3 digest, ECC-GOST12 (all published in 2024, too early to judge);
   - left out: 9 already in use when the data starts, 3 deprecations, 2 DANE (not in this data), empty
     NSEC3 salt (not recorded: every value reads "present").
   Both fast features are RSA under a new number. The other 8 algorithms and digests published before
   2020: 2 reached 10% (after 7 and 9 years), 6 are stuck below 10% or never passed 1%, RSA/SHA-512
   among them.
5. **Stage counts on the full run: 24 seen, 17 in use (1%), 13 common (10%)** (laptop: 24 / 18 / 12).
   ECDSA P-384 drops out of "in use": the laptop's 2.4% in 2024-01 came from its forward data ending in
   2023-12, which left only reverse data in the pool. NSEC3 with 0 iterations becomes common (10% in
   2024-02, 91% today). Panel run: 14 seen, 11 in use, 9 common.
6. **Papers, blogs and RFCs (full run).** Out of 19 checks per event type, chance gives about 2. RFCs: 1
   (12-month check) and 2 (short check, both tiny dips in .li). Papers: 3 and 0, all in .ch. Critical
   blogs: 5 and 1. Nearly every hit is .ch in 2022-05 to 2025-10, after its 2021–22 jump, when the share was
   slowing every month; events late in that window slow less than random months. That is about when the
   events fall, not a push. Same verdict as the first look.
7. **Phase 7 reproduces exactly from the export's timelines.** 5 of 49 release tests unusual (5.3
   expected); 3 of 59 sudden jumps within 3 months of a default change (2.5 expected); default changes
   3 of 8 before masking (0.9 expected) and 1 of 3 after. These are the numbers quoted from Josh's
   notebook. Not quoted before: the short (±3 months) release check, masked, gives 10 of 52 against 5.2.

## Limits

- Forward data starts in 2016–2022 depending on the TLD, after most of these RFCs; .fr covers only
  2022-08 to 2024-02, apnic ends 2024-12, fed.us ends 2022-10.
- "Names" in the NSEC3 tables are approximate: the group's share times the month's NSEC3 names.
- The classes in `fast_slow_never.csv` rest on 11 features from 6 RFCs with a clean start date. They show
  what happened, not why.
