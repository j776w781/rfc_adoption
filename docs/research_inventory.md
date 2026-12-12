# DNSSEC research: what we have and what we don't

*Written 2026-12-10, from the `parallel` branch at c6de5e73. Updated 2026-12-12 with Josh's NAS export (`exports/nas_stats/2026-12-11/`; what it shows is in its `review/README.md`).*

**Sources:**
- the three project folders;
- the handoff notes in `docs/handoff/`;
- the owner's prompts from the Sept–Dec Claude sessions;
- the June progress deck.

The full transcripts of the earlier Claude sessions no longer exist; only the prompts and the handoff notes survive.

Paths are relative to the `DNSSEC/` folder. The research lives in three places:

| Folder | What it is | Who | When | Version control |
|---|---|---|---|---|
| `rfc-analysis/` | The DNSSEC RFC corpus and how RFCs get written (revisions, authors, buckets) | Ron | Apr–Jun 2026 | Local git. The working branch was never pushed (see Housekeeping). |
| `rfc_adoption/` | Measuring adoption (OpenINTEL, RIR reverse DNS), the software/CVE cross-reference, operator-ease research, Josh's timelines | Ron + Josh | Jul–Dec 2026 | GitHub `j776w781/rfc_adoption`, branch `parallel` |
| `rfc-classification/` | BERT topic classifier for RFC text → per-RFC categories; rule-based PCAP→RFC prototype | Ron | Jul–Nov 2026 | **None.** The folder is not under git. |
| `dnssec02.06.2026.pptx` | June progress deck (rfc-analysis results) | Ron | Jun 2026 | – |

---

## 1. The research question, and where each part stands

The question the owner set on 2026-09-14: **why are some DNSSEC RFCs adopted fast and others not at all?** The work splits into six sub-questions:

| # | Sub-question | Status | Main gap |
|---|---|---|---|
| Q1 | Which DNSSEC RFCs exist, and what is each one about? | **Mostly done** | Three different RFC lists are in use (45 / 46 / 69). The labels come from LLMs and no human has checked them. |
| Q2 | How do DNSSEC RFCs get written, and by whom? | **Done for June scope** | Citation graph and problem extraction never built. Manual bucket review not started. |
| Q3 | How much is each RFC actually deployed? | **Partial** | Only 30 RFCs have a measurement checklist. 7 RFCs can't be measured from our data (see §5). Josh's 2024–26 monthly tables are in the repo since 12 Dec. |
| Q4 | Do software releases, new defaults or CVE fixes move adoption? | **Answered: no measurable effect** (reproduced on the full run, 12 Dec), with one open case | The NSEC3 drop of 2024–25 is now dated: six waves of group switches, the first in the KeyTrap month (§4). The formal KeyTrap / BIND 9.20 test is not run. |
| Q4b | Do papers, blog posts or RFCs move adoption? | **No measurable push, also on the full run (12 Dec)** — see §4b | Can't see influence through operators. The blog list was picked by hand. |
| Q5 | What makes a change easy or hard for an operator? | **Literature review done**, nothing measured | No per-operator data. The NSEC3 switches of 2024–25 (§4) are the clearest operator-sized events so far. |
| Q6 | Timelines: RFCs by category vs. prevalence and events | **Plots exist** | They use the 46-RFC list. Their inputs came back in the export. Their forward DS share is about 2.6 times too low, because it counts every name, not domains (§4). **Redrawn correctly on the laptop (12 Dec)** in `exports/nas_stats/2026-12-11/review/josh_timelines_fixed/`. No test has been run on them. |

**First cut (12 Dec):** `exports/nas_stats/2026-12-11/review/fast_slow_never.csv` sorts the 30 measured features into fast / slow / stuck / never (§4). It shows what happened, not why; the "why" step (joining parent involvement and who forced the change) is still open.

---

## 2. What we have, by sub-question

### Q1 — RFC corpus and categories
- **Corpus lists:**
  - `rfc-analysis/configs/corpus_seed.yaml`: 46 candidates, 45 included (37 current, 8 obsolete; 9563 excluded). Each RFC is tagged with a "generation" (algorithm, operational, historical, …).
  - `rfc-classification/bert_rfc_classifier/reports/dnssec_rfc_categories.csv`: **69 RFCs**. These are the 46 corpus RFCs plus 23 that were missing: 2537, 2541, 2931, 3008, 3090, 3225, 3226, 3445, 3655, 3757, 3845, 4431, 4955, 4956, 4986, 5702, 5933, 6841, 6944, 8749, 9859, 9975 and 10026. Each row has a release date and one category.
  - `rfc_adoption/data/dnssec_rfc_categories.csv`: **only the 46 corpus RFCs** (not the first 46 rows: e.g. 2537 and 2541 are missing, 9906 is present). Josh copied it on 2026-11-20.
- **Classifier** (`rfc-classification/bert_rfc_classifier/`):
  - 13 topic labels. Main topic correct for 92.5% of passages (4,668, cross-validated), or 89.3% if passages with no label count as wrong. Micro-F1 0.814 on held-out RFCs.
  - Per RFC it is weaker: on a 39-RFC check (`reports/doc_eval.md`) the shipped ensemble matches the expected topic 77% (strict) to 85% (lenient).
  - Explainer deck: `reports/rfc-bert-overview.pptx`.
- **Four "buckets"** (crypto / network / deployment / system) from rfc-analysis. The classifier labels map onto them.

### Q2 — How RFCs get written (`rfc-analysis/`)
- **Data:**
  - Database: `data/processed/dnssec_rfc_analysis.duckdb` (927 MB). CSV exports in `data/exports/extract/`.
  - 507 draft revisions and 462 diffs.
  - 51 authors, 107 author–RFC rows.
  - 139 updates/obsoletes links, 48 errata.
  - 44 requirement changes (27 breaking) and `data/exports/operator_migration_checklist.md`.
- **Findings shown in June:**
  - Time to publish: median 1.8 years, longest 7.9 years.
  - 18 of 45 RFCs changed bucket while being drafted.
  - 27 of 45 RFCs have no author the LLM tagged as a crypto expert (a proxy; the deck says it does not prove no cryptographer influenced them). Some of the 18/45 bucket changes are LLM label noise (identical abstracts changed bucket for RFC 9276 and 9615).
  - Author–RFC rows are 75 of 107 industry, 14 academia.
- **Design points** (P1, from the 2026-06-18 plan): 5 points with 15 verified quotes, plus the 2004-redesign trace. These are only on the unpushed branch.
- **Dashboard:** 8 tabs, including an Ollama chat tab. There is also a 16-step "architecture explorer" HTML page.

### Q3 — Measuring adoption (`rfc_adoption/`)
- **Definitions:**
  - **Adoption**: the share of unique domains in a month with at least one DS, DNSKEY or RRSIG record.
  - **Feature use**: which settings zones that are already signed use (algorithm, digest, NSEC3 iterations…).
  - **Stages:** first seen → partial (≥1% and ≥10 zones) → common (≥10%), defined in `docs/stages.md`.
- **Checklist:** `data/rfc_checklists/dnssec_rfc_checklists.json` covers 30 RFCs with 51 indicators. Per-RFC verdicts are in `reporting/rfc_classification.csv`: 19 measurable, 2 partly, 2 ambiguous only, 7 not measurable.
- **Runs:**
  - `out/server_run/`: the server run, 12 sources, 15,179 source-days. Forward data ends 2023-12 because it used an older copy of the drive.
  - `out/panel_run/`: the strict reverse panel.
  - Josh's main + spill run, which goes to 2026-09: the executed notebook `notebooks/dnssec_software_vs_adoption.ipynb`, 55 charts and, since 12 Dec, its two monthly tables (`exports/nas_stats/2026-12-11/timelines/`).

### Q4 — Software, defaults and CVEs
- **Release timelines:** `data/software/timelines/` has 8 program timelines (BIND9, Unbound, NSD, Knot, Knot Resolver, OpenDNSSEC, PowerDNS Auth and Recursor). **All 8 were checked by a separate verification pass and corrected.**
- **CVE list:** `data/software/cve_inventory.json`, 434 CVEs of which 97 are DNSSEC.
- **OS releases:** `data/software/distro_ships.json`, the versions shipped by Ubuntu, Debian and RHEL.
- **Tests and reports:** `scripts/software_vs_adoption.py`, the notebook above and `docs/handoff/07`–`10`.

### Q5 — Operator ease (`docs/research/00`–`05`, uncommitted)
- **Three factors set the difficulty:**
  - whether the parent zone has to act (anything touching the DS goes through the registrar);
  - who runs the zone (the top 10 operators serve at least 77.7% of NSEC3 domains);
  - whether something forces or rewards the change (registry enforcement, Zonemaster, mandates).
- **A new software default does not migrate existing zones.** Automation, not training, is what moves the numbers.
- **No lab/user study of DNSSEC operators was found** (`docs/research/05` L300–318), but interview studies exist: 24 ccTLD operators, 39 mail operators, and SOUPS 2026 (24 resolver operators, who found DNSSEC simpler than feared once deployed). Sources include Chung et al., Müller et al., "Zeros Are Heroes" (IMC 2024), KeyTrap (CCS 2024) and the deSEC campaign.

### Q6 — Josh's timelines (`src/parallel_effort/`)
- **Pipeline:** scan → merge → rollup → regress → timeline. It produces DS/DNSKEY/RRSIG prevalence per TLD and month.
- **Overlaid events:**
  - RFCs, by category;
  - software support (27 events);
  - distro ships (11);
  - CVEs, filtered by severity;
  - 7 positive and 7 negative "sentiment" events;
  - a paper→CVE lane (KeyTrap, NSEC3-Encloser and two more).
- **Outputs:** 48 PNGs in `out/TLD_timelines/` and `out/RIR_timelines/`. That is 7 TLDs and 5 RIRs, each with 4 variants.

---

## 3. Data we have

| Dataset | Coverage | Where | Notes |
|---|---|---|---|
| OpenINTEL forward, server run | se/nu 2016-06→2023-12, gov 2017-05→, fed.us 2017-05→2022-10, ee 2019-07→, ch/li 2020-05→ | `out/server_run/` (not in git; outputs on branch `server_results`) | Measurement breaks: .se 2017, 2018-19; .nu 2017, 2018-19; .gov 2018 |
| OpenINTEL forward, Josh's run | all TLDs to 2026-09; .fr 2022-08→2024-02 | monthly tables in `exports/nas_stats/2026-12-11/timelines/`; raw data only on Josh's host | Every 2024–26 forward claim rests on this |
| RIR reverse DNS (5 RIRs) | 2009-04→2026-09 (APNIC to 2024-12) | `out/reverse/corpus` (1.1 GB) | NS and DS only, so no DNSKEY/RRSIG. 10 gap months. RIPE format change 2015-09 |
| SecSpider (Wayback) | 96 usable months, 2006-09→2026-09, with holes | `data/external/secspider/` | Its denominator is SecSpider's own list, so it is **not a prevalence** |
| Software repos | 8 programs | `out/software_repos/` (2 GB) | |
| `.com`, `.nl`, root | – | – | Not published by OpenINTEL, or never scanned |
| Resolver / validation data | – | – | **None.** Resolver-side RFCs can't be measured |

---

## 4. Results that can be quoted

**From Josh's NAS export (12 Dec; `exports/nas_stats/2026-12-11/review/README.md`):**
- **The NSEC3 drop of 2024–25 came in six waves** (10 group switches counted per TLD). About 1.2 million names, in groups that each shared one iteration count, moved to 0 iterations, each group within 1–3 months. Names with more than 0 iterations: .ee 99.6% → 2.3% (2024-08 → 12), .se 82.8% → 6.0%, .nu 77.4% → 10.5% (2024-09 → 2025-01), .ch 79.8% → 13.0%, .li 67.6% → 12.7% (2025-03 → 07), .gov 94.9% → 58.5% (2024-09 → 2025-01).
  - The groups: .se/.nu at 10 iterations in 2024-01 → 03 (about 63,000 + 7,000 names); .ee at 5 in 2024-08 → 10 (37,000, 97% of .ee's NSEC3 names); .se/.nu at 1 with opt-out in 2024-09 → 12 (356,000 + 57,000; opt-out went from 23% and 27% of records to 0.3% and 0.2% at the same time); .se/.nu at 5 in 2024-10 → 12 (240,000 + 14,000); .ch/.li at 1 in 2025-03 → 05 (425,000 + 6,000); half of .gov's 1-iteration group in 2024-10 → 2025-01.
  - TLDs that share a hosting market switch in the same month. Only the first switch falls in the KeyTrap month (Feb 2024); the others come 8–15 months after it. No measurement break in 2020–26.
  - **This is timing and shape, not cause.** It looks like a few large operators changing signer settings; naming them needs NS data.
- **Fast, slow, never** (share of all measured names; 1% = in use, 10% = common): fast = RSA/SHA-256 (2.1 years to 10%) and the RSA/SHA-1 NSEC3 alias (1.4); slow = ECDSA P-256 (6.8) and SHA-384 DS digests (9.3; 47% of .ch, 42% of .li today); stuck between 1% and 10% = Ed25519, RSA/SHA-512, the GOST digest, CDS delete; never above 1% = GOST, ECDSA P-384, Ed448, the GOST-2012 digest; never seen = SM2/SM3, SM3 and ECC-GOST12 (published 2024). Both fast ones are RSA under a new number. The other 8 algorithms and digests published before 2020: 2 reached 10% (after 7 and 9 years), 6 are stuck below 10% or never passed 1%, RSA/SHA-512 among them. Rests on 11 features from 6 RFCs.
- **.gov's fall (16.1% → 13.0% since 2023-12) is growth, not loss:** signed .gov domains 1,552 → 2,120 (+37%), all .gov delegations 9,636 → 16,250 (+69%).
- **Phase 7 reproduces exactly from the exported tables:** 5 of 49 release tests, 3 of 59 sudden jumps, default changes 3 of 8 and 1 of 3 masked.

**Adoption levels:**
- DS share (domains with a DS in the parent) at 2026-09, from Josh's run (notebook cell 12): .se 62.5%, .nu 59.2%, .ch 56.1%, .li 35.8%, .ee 27.2%, .gov 13.0%.
- Reverse strict panel: 0.128% in 2015-01 → 0.879% in 2026-09 (Josh's full run, notebook cell 13). The local `out/panel_run` ends 2026-08 at 0.865%.
- .ch rose from about 7% to about 40% in 2021–22 with no software trigger.

**Feature use:**
- Forward and reverse disagree. At 2023-12, ECDSA P-256 is 76.2% forward vs. 43.5% reverse, and SHA-1 DS is 3.05% vs. 47.6%. Of 20 forward/reverse pairs, 1 agrees, 9 disagree (6 by more than 5 points, 3 seen on one side only) and 10 are under 0.5% on both sides (`docs/full_run_findings.md` L144–163).

**Onsets:**
- 24 of 30 observable changes were ever seen (`docs/full_run_findings.md`).
- **Stage counts on the full run (NAS export, 12 Dec): 24 seen, 17 reached partial, 13 reached common** (laptop: 24 / 18 / 12). ECDSA P-384 drops out of partial: the laptop's 2.4% in 2024-01 came from its forward data ending in 2023-12, which left only reverse data in the pool. NSEC3 with 0 iterations becomes common (10% in 2024-02, 91% today). Panel run: 14 / 11 / 9, but `stages.md` says 14/9/7; that gap is not explained yet. The bands are thin (n = 1–5).

**No software release or default change was shown to move adoption (full run, within the tests' power):**
- 5 of 49 program × corpus release tests (TLDs and the reverse panel) were unusual; random months give about 5.3.
- 3 of 59 sudden jumps or drops in signed domains came right after a default change, against about 4% of all months.
- The default-change tests themselves: 3 of 8 unusual before masking (p ≈ 0.05), 1 of 3 after.
- "Inside the band" means no large lasting shift, not no effect (notebook cells 8, 18, 121).

**The exception, RFC 9276:**
- Names with ≥100 NSEC3 iterations collapsed in Oct–Nov 2021 (.nu 12,145 → 110).
- This came 2–3 months after the Unbound 1.13.2 and PowerDNS 4.5.0 caps, and 10 months before the RFC.
- **The timing matches, but cause is not proven.**

**CVEs:**
- Fixes ship before the CVE is published (median −8 days).
- In months with a CVE and months with an RFC, adoption rates are indistinguishable.
- KeyTrap was fixed in 4 codebases within 7 days.

**Practice lags behind RFCs, unless a registry enforces it:**
- A year after RFC 9276, use of more than 0 iterations was unchanged in 5 of 7 TLDs.
- After RFC 8624, SHA-1 DS took 34–47 months to fall below half.
- Source for both: Josh's full-run notebook, cells 117–118 (also handoff 09). The local run covers only 6 TLDs (4 of 6 flat).
- .ch/.li: the registry (SWITCH) deleted SHA-1 DS records in the last week of April 2023. The share went from 2.7% in 2023-04 to 0% from 2023-05 (local run; `docs/research/02` L244).

### Do **not** quote (retracted, unverified or wrong)
- "Debian 9 triggered the ECDSA step." Retracted.
- "CVEs preceded deployment." False: NSEC3 appears in 2009-07, before its first CVE.
- "Each new algorithm took longer to adopt" (the monotonic onset claim). Withdrawn.
- "Vendors **caused** the 2021 iteration collapse." Only the timing is shown.
- **Josh's forward timeline levels** (e.g. .se DS about 22%). His tables count every name OpenINTEL queried (`www.`, `mail.`, …), so the DS share is about 2.6 times too low and its 2024–26 direction can flip (.ch: 52.2% → 56.1% in the main pipeline, 19.8% → 18.9% in his). Reverse DNS agrees exactly. Use the redrawn charts in `review/josh_timelines_fixed/` instead: they keep his signed-domain counts (checked: within about 1%) and divide by resolving domains, and they show DS share still rising in 2024–26 in five of six TLDs (in .nu only because unsigned domains left faster). Their RRSIG line is a different count from his (signed zone tops, not every signed name).
- **Claims flagged in `docs/research/00`:**
  - the ".de outage May 2026";
  - "Loopia runs PowerDNS";
  - "52% of .ch signed at end-2025";
  - claims attributed to the IMC 2020 paper (only its slides and abstract were read).
- **June deck errors:**
  - "119 editorial diffs detected without the LLM". Only 13 were; the LLM labelled the other 106.
  - "RFC 9904 = ML-DSA". It is the algorithm recommendation update process.
  - The dual-bucket table has 16 rows, but the heatmap says 18.

---

## 4b. First look: do papers, blog posts or RFCs move adoption? (10 Dec, not a claim yet)

Script: scratchpad `events_vs_adoption.py`, which reuses `scripts/software_vs_adoption.py` unchanged (same series, detrending, break masking and circular-shift test). Events: 69 RFCs (BERT CSV), 21 papers from `data/papers/cve_papers.json` (first public date), 7 + 7 press/blog items from `data/sentiments/`. Data: local run, forward 2016-06 → 2023-12, reverse panel → 2026-08.

| Event type | Main test (12-month trend), unusual | Short test (±3 months), unusual | Short-test hits |
|---|---|---|---|
| RFCs (69) | 0 of 7 | 0 of 19 | none |
| Attack papers (6) | 0 of 7 | 2 of 19 | both low, .nu |
| Measurement & operator papers (13) | 0 of 7 | 4 of 19 | all low, .se/.li |
| Press & blogs, pro-DNSSEC (7) | 0 of 1 | 4 of 19 | all low, .ch/.li, May 2023 (right after SWITCH deleted SHA-1 DS) |
| Press & blogs, critical (7) | 0 of 7 | 1 of 19 | low, .nu |
| Random months | about 3 of 29 | about 9.5 of 95 | |

- Reverse panel: 0 of 14 tests unusual, with 29 RFCs and 17 papers in its window.
- Masked results are primary. Unmasked, hits go both ways (measurement breaks).
- **Choice of metric barely matters.** DNSKEY and RRSIG shares are identical (r = 1.000, gap under 0.08 points). DS vs DNSKEY: levels r 0.979–1.000, monthly changes r 0.787–1.000; DS is lower in .nu (6.4 points) and .se (2.9) where signed zones lack a DS. Test verdicts agree across the three in 47 of 54 cells; the 7 that differ are short tests with p 0.04–0.09.
- **Limits:** detection about 5–10 points (TLDs) and 0.1 point (reverse); can't see influence through operators acting later; only 5 of 21 papers fall in the local TLD window after masking; the blog list was picked by hand; dates use preprints.

**Full run (NAS export, 12 Dec; `exports/nas_stats/2026-12-11/events/`).** Forward data now runs to 2026-09, so the 2024–26 papers are inside the window. Out of 19 checks per event type (chance gives about 2): RFCs 1 on the 12-month test and 2 on the short test (both tiny dips in .li); papers 3 and 0, all in .ch; critical blogs 5 and 1; pro-DNSSEC blogs 3 and 0. Nearly every hit is .ch in 2022-05 → 2025-10, after its 2021–22 jump, when the share was slowing every month; events late in that window slow less than random months, which says when the events fall, not that they pushed. DS, DNSKEY and RRSIG give the same verdict in 78 of 84 cases. **Same verdict as the first look: no measurable push.**

**Paper markers.** `data/papers/cve_papers.json` went from 4 to 21 papers (uncommitted): 17 added with a `kind` (attack / measurement / usability / context); NSEC3-Encloser corrected to WOOT '24 (2024-08-12); "Mind the Gap" folded into DNSSEC-Formal-Proof (same arXiv 2512.11431). Afek et al., USENIX Security 2025 (POPS) is a DNS cache-poisoning paper that omits DNSSEC "due to its limited deployment" (citing "<30%" from a vendor page); it is `context`, and its 14 historical CVEs are kept in `background_cves`, not drawn. `src/parallel_effort/timeline_plot.py` gained a `paper` overlay (every paper at its first public date; papers already in a `paper_cve` lane are skipped).

## 5. What we don't have

**Blocking the main question:**
1. ~~Josh's 2024–26 run data is not in the repo.~~ **Done 12 Dec:** Josh ran `scripts/nas/export_stats.py`; the export is in `exports/nas_stats/2026-12-11/` (monthly tables, coverage, shares, NSEC3, stages, events, his per-TLD tables). The raw corpus is still only on his host.
2. **"Fast / slow / never": first cut only.** `review/fast_slow_never.csv` sorts the features (§4), but nothing yet links them to parent involvement or to whether a registry or software forced the change. The BERT categories don't separate them (13 of the 15 clean rows are `crypto_algorithm`).
3. **No per-operator attribution.** Q5 says operators drive changes (bulk moves by registrars and hosters, e.g. +118,961 algorithm-13 names in 2019-02), but no data identifies the operator. The NSEC3 group switches of 2024–25 (six waves, 10 TLD-groups) are now the best-defined targets: a job on Josh's host that groups the names that switched in those months by NS operator would name them.
4. **Seven RFCs can't be measured here.** 4035, 6840, 7583, 8198, 9364, 9615 and 9904 need fields OpenINTEL doesn't record (`reporting/rfc_classification.csv`). Several are not resolver-side (7583 rollover timing, 9364 BCP profile, 9615 bootstrapping, 9904 process). The resolver half of 5011 would need validation data, which the project doesn't have.
5. **The NSEC3 2024–25 drop is dated but not tested.** The months and groups are in `review/nsec3_switches.csv` (handoff 10 §6 step 2, done). Still open: map BIND 9.20 to the 0-iteration series and add the KeyTrap ecosystem test (steps 3–5).

**Coverage gaps:**
- **The checklist covers 30 RFCs: 29 of the 105 current DNSSEC/DANE RFCs plus one historic one** (`docs/rfc_coverage.md`). 13 measurable RFCs are not in it, including ZONEMD (8976), Compact Denial of Existence (9824), multi-signer (8901), SSHFP, OPENPGPKEY and SMIMEA.
- **The 23 newly added RFCs are not in the repo CSV**, so Josh's timelines miss them. That includes 5702 (RSA/SHA-256) and 8749 (DLV retired).
- **14 borderline RFCs are undecided:** 2539, 2540, 3007, 3130, 3833, 4310, 5910, 4471, 7477, 7901, 8063, 8914, 8976 and 9520.
- **Forward data starts in 2016**, after most RFCs were published. `.com` and `.nl` are not available.
- **The reverse data has only DS.** The reverse share was not rerun with pooled sources, so its denominator is inflated (locally 8,492 vs. 6,581).
- **The "empty salt" half of RFC 9276 is not measured.**

**Quality gaps:**
- **No human has checked any labels:** neither the BERT categories, nor the rfc-analysis buckets, nor the June LLM tags (which flip on identical text).
- **CVE list:**
  - 9 Unbound 1.26.1 CVEs and CVE-2026-14586 are missing (handoff/01 L78; verify/unbound.md L99).
  - 26 BIND CVEs have no fix tag.
  - BIND rows have no RFC field, so BIND is missing from the RFC-lag table.
- **The 26-of-144 feature-use count is not corrected for counting units** (one movement per program × corpus).
- **Josh's timelines:**
  - Their inputs and regeneration script live only on his host.
  - There are no tests and no doc.
  - The "sentiment" events were hand-picked (7 + 7) with no stated criteria.
  - Segmented regression was tried only on .ch, and no results were kept.
  - The all-events `_timeline.png` files are stale: they predate both the categories and the paper lanes.

**Unfinished rfc-analysis work** (from the 2026-06-18 plan):
- No citation graph; `src/graph/` is empty.
- No problem/limitation extraction; `src/extraction/` is empty.
- Manual bucket review (P3) not done: 46 rows, none filled in.
- PKI comparison and historical-records memos (P4) not started.
- Open-questions list (P5) not started.
- Four obsolete RFCs (3658, 3755, 4641, 5074) have no text, so they have no sections and no authors.
- 6 tests failed in the last run (Jun 26).

---

## 6. Contradictions and stale docs

1. **"Adoption".** `docs/vocabulary.md` retires the word. The handoff notes and the notebook define it as DS/DNSKEY/RRSIG prevalence. Pick one.
2. **Ed25519 first seen** has three different values: 2021-01 / 3.9 y, 2019-01 / 1.9 y and 2022-09 / 5.6 y. They appear across `vocabulary.md`, `bottom_up.md`, `measuring_adoption.md`, `full_run_findings.md`, `rfc_why.md` and `stages.md`. **The full run settles it:** first seen 2019-01 in .se (1.9 years after RFC 8080), 1% pooled in 2020-04; the docs still need the sweep.
3. **The feature-use story.** `docs/handoff/09` says the excess is the 2021 movements and won't change the picture. `docs/handoff/10` says the main NSEC3 shift is in 2024–25 and was never tested.
4. **Cause vs. timing for 2021.** `software_crossref.md` and `cve_crossref.md` say vendors caused the collapse. The Phase 7 analysis says the evidence shows timing only.
5. **Local-run and full-run numbers are mixed across docs.** For example, defaults are 2/8 vs. 3/8 and releases 4/28 vs. 5/49. Quote the full run.
6. **GOST (algorithm 12).** Notebook cell 119 says it never appears. The server run shows it in 2012-12 (reverse) and 2019-05 (forward).
7. **Stale docs:**
   - `README.md`: says three forward zones starting 2018, 8 RFCs, checklist 0.2.1 and 718 tests.
   - `measuring_adoption.md`: says a rescan is needed and still contains the withdrawn monotonic claim.
   - `bottom_up.md`: says 5011/9276 are not scanned.
   - `out/server_run/summary.md`: predates the month-label fix.
   - `cve_vs_rfc_rates.md`, `software_crossref.md` and `program_rfc_cases.md`: built before the timelines were verified.
   - The rfc-analysis `README.md` and `docs/PROJECT_OVERVIEW.md`.
8. **Corpus size:** 8.24 TB (`docs/full_run_findings.md` L3, `bottom_up.md` L62) vs. 7.5 TB. Probably TB vs. TiB (8.24 TB ≈ 7.49 TiB).

---

## 7. Housekeeping: work that exists but others can't see

- **`rfc_adoption`, branch `parallel`:** uncommitted work that is not on GitHub:
  - `docs/research/` (all of Q5);
  - `docs/handoff/09_slack_message_brief.md` and `10_handoff_next_agent.md`;
  - an edit to `RESUME.md`;
  - the 55 full-run charts in `reporting/charts/software_vs_adoption_full_run/`;
  - this file.
- **`rfc_adoption`, other branches:**
  - **Branch `server_results`** holds 2 commits not on `parallel`, which are the only git copy of the server run's outputs (`out/full_run/*`, which is gitignored on `parallel`).
  - `main` is 231 commits behind. Every other branch is already merged into `parallel`.
- **`rfc-analysis`:** local branch `design-points-tracker`, 9 commits ahead of master and never pushed. It also has about 2,700 modified tracked files, mostly `.cache`.
- **`rfc-classification`:** no git at all.

---

## 8. Suggested next steps, in order

1. **Agree on one RFC list.** Start from the 69, then decide on the 14 borderline RFCs. Put the CSV in the repo and ask Josh to regenerate the timelines.
2. ~~Get Josh's full-run outputs.~~ Done 12 Dec. Still to do: merge or tag `server_results` (Josh has 3 local commits on it that are not on GitHub).
3. **Commit and push** the uncommitted research docs and charts. Push the rfc-analysis branch. Put rfc-classification under git.
4. **Finish the "fast / slow / never" test.** The first cut is done (`review/fast_slow_never.csv`); next, join parent involvement and who forced each change. This is the first direct answer to the main question.
5. **Close the NSEC3 2024–25 question:** step 2 done (months and groups dated); step 3 (BIND 9.20 mapping + KeyTrap test) open; then ask Josh for the per-operator job on the six switch waves.
6. **Fix the definition of "adoption"** in one place, and sweep the stale docs listed in §6.
7. **Human spot-check** of about 100 labels: BERT categories and rfc-analysis buckets.
8. **Decide whether resolver-side adoption is in scope.** If it is, a validation dataset is needed; none is in the project today.
