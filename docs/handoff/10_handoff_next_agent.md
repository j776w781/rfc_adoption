# Handoff: where this stands, what is broken, what to do next (2026-10-04)

For a fresh agent with no other context. Read this whole file before touching anything. The previous agent
lost precision late in the session (it put wrong figures into drafts several times); the "Mistakes not to
repeat" section exists so you don't.

## 1. The project in one paragraph

A student research project on DNSSEC adoption. Question the owner is answering: **does DNSSEC adoption follow
the release updates of DNS software** (BIND 9, Unbound, Knot DNS, Knot Resolver, NSD, OpenDNSSEC, PowerDNS
Authoritative, PowerDNS Recursor) -- version releases, default changes, RFC-driven changes, CVE patches -- or
do operators adopt on their own? Data: OpenINTEL forward zone files (TLDs .se .nu .gov .ee .ch .li, and .fr
in the full run) and RIR reverse DNS (strict panel = AFRINIC+ARIN pooled; reverse data has DS records only).

**Adoption (the team's definition, use exactly this):** % of unique domains in a month with at least one DS,
at least one DNSKEY, or at least one RRSIG record. **Feature use** is something else: which settings the
already-signed zones use (algorithm, DS digest, NSEC3 iterations, key size). Keep the two apart everywhere.

## 2. Repository state

- Repo: `/mnt/shared/Documents/University/year2/DNSSEC/rfc_adoption`, remote `origin`
  (github.com/j776w781/rfc_adoption).
- **Checked-out branch: `parallel`** (Josh's). It contains `software-timelines-v2` (pushed, b861a6c2) plus
  Josh's commits: f86809fb (merge), 2e465a97 (5 PNGs in `src/`), de807063 (**the executed notebook from the
  full-dataset run**, plus pyproject/requirements).
- Uncommitted, written this session: `docs/handoff/09_slack_message_brief.md` (context for phrasing the team
  Slack message), `reporting/charts/software_vs_adoption_full_run/` (the 55 charts extracted from Josh's
  executed notebook -- these are the FULL-RUN charts; `reporting/charts/software_vs_adoption/` holds the OLD
  local-run charts), and this file.
- Commit attribution: end commit messages with `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.
  Push only when the owner asks. Never use `git commit -am` while a subagent edits files (it once swept an
  agent's half-finished files into a commit).
- The old scratch Python venv is GONE (temp dir cleared). Use system `python3` for JSON/CSV; for pandas,
  create a venv in the session scratchpad (`pip install pandas pyarrow matplotlib nbformat nbclient ipykernel`).
- `docs/handoff/RESUME.md` is the long-form history; this file supersedes it for "what next".

## 3. The pipeline (all built and verified by fresh agents; reports in `docs/handoff/verify/`)

| phase | output | doc |
|---|---|---|
| 1-3 per-program release/default/CVE timelines, verified | `data/software/timelines/<program>.{json,md}` | `01_program_timelines.md` |
| 4-5 cross-program comparison, verified | `scripts/cross_program.py`, `out/analysis/cross_program*` | `04_cross_program.md` |
| 6 adoption (prevalence) metrics | `scripts/prevalence_metrics.py`, `out/analysis/prevalence_metrics.csv` | `03_prevalence_metrics.md` |
| 7 software vs adoption tests (3 verification rounds) | `scripts/software_vs_adoption.py`, `out/analysis/software_vs_adoption*.{json,csv}` | `07_software_vs_adoption.md` |
| 8 notebook | `notebooks/build_software_vs_adoption_notebook.py` -> `notebooks/dnssec_software_vs_adoption.ipynb` | `08_phase8_brief.md` |
| full-corpus run driver | `scripts/run_openintel_full.py` (multi-drive, resumable), `scripts/_run_paths.py` (env `DNSSEC_SERVER_RUN`/`DNSSEC_PANEL_RUN`) | -- |

Method (Phase 7): **step test** = fit a line to the 24 months before an event, extrapolate 12 months, statistic
= mean gap (pp). Compared with the same statistic at every other testable month of the series (default
changes; at most ~148 months) or with the program's whole release calendar shifted to random offsets (1,000
draws, but only ~100-150 distinct offsets). "Unusual" = outside the middle 90% of those. With no effect, ~1 in
10 tests are unusual. Headline counts are **one test per program x corpus (or default x corpus) on the DS
series**, because DS/DNSKEY/RRSIG adoption move as one line. Measurement breaks (zone list of a TLD changing
sharply) are found by a written rule and a break-masked sensitivity is reported. Detection power: only lasting
steps of ~5-10 pp in forward TLDs (not even 10 pp in .nu); ~0.1 pp on the reverse panel.

## 4. Josh's full run (de807063) -- the current results

Coverage (notebook section 0): every forward TLD now runs to **2026-09** (the earlier local run ended
2023-12 because it used an older copy of the main drive). The "spill" drive held only **.fr**
(2022-08..2024-02). Reverse data unchanged (to 2026-09).

Adoption (DS/DNSKEY/RRSIG prevalence), from the notebook text:
- Releases: **5 of 49 program x corpus combinations unusual** (~5.3 expected, p ~0.62). With break months
  masked 4 of 49. BIND 9 cannot be tested on every release (ships nearly every month); on x.y.0 releases 0 of 19.
- Signing-related default changes (7 rows: BIND dnssec-policy default 2020, Knot 2.0 KASP 2015, Knot 2.7.5
  2019, four NSD rows 2004-2010 untestable): **3 of 8** (0.9 expected, p ~0.05) but driven by the .nu
  2018-19 measurement break; masked **1 of 3**. Not robust.
- Signing waves (sudden jumps/drops in signed-domain counts; rule: >=300 domains, >=10% of previous month,
  >=4x the usual monthly change): **3 of 59** came within 3 months after a signing default; expected ~2.5
  (= about 4% of months sit within 3 months after such a default). No link.
- Example of a clean "no software" case: .ch signed share ~7% -> ~40% between mid-2021 and early 2022
  (~700,000 domains); no signing-relevant default shipped near it.

Feature use:
- Releases: **26 of 144** tests unusual vs ~15.6 expected -- above chance, but concentrated: Knot DNS 12 (mostly
  .ch/.li 2021 ECDSA switch, counted via complementary shares), Knot Resolver 5 (NSEC3 iteration thresholds),
  PowerDNS Auth 8 (6 against the expected direction). Needs the same unit correction prevalence got
  (one movement per program x corpus). NOT done.
- Default changes: 11 of 102 vs 10.2 -- at chance.

## 5. THE OPEN PROBLEM (most important): NSEC3 extra iterations, 2024-25

The full-run chart `reporting/charts/software_vs_adoption_full_run/53_rfc9276_iterations.png` shows the share
of NSEC3 owner names with more than 0 iterations staying >90% in every TLD through 2022-2024, then **dropping
abruptly, TLD by TLD, in late 2024 to 2025** (.ee ~100% -> ~3% in one step, .se ~80% -> ~6%, .nu, .ch, .li to
10-15%, .gov to ~50%). The months are read off the chart, NOT from data.

Software/CVE events just before or around it (from `out/analysis/cross_program_defaults_normalised.csv`):
- 2024-01 PowerDNS Recursor nsec3-max-iterations 150 -> 50
- 2024-02 KeyTrap (CVE-2023-50387/50868) fixes in every validator the same week; Knot Resolver 5.7.1/6.0.6
  iterations 150 -> 50; Unbound 1.19.1 NSEC3 hash cap
- 2024-07 BIND 9.20 (`l02-nsec3-max-iterations-50`): validator/signzone limit 150 -> 50 AND dnssec-policy
  refuses any non-zero iteration count (a **direct signer-side push to zero** for dnssec-policy users)

**The gap:** Phase 7 tested all of these only against `iter_gt50` (share of names above 50 iterations) as
"indirect validator caps". None was tested against the series that collapsed (`iter0` / more than 0
iterations). BIND 9.20's dnssec-policy refusal should also map directly to `iter0`. And KeyTrap hit all
programs in one week, which a per-program release-calendar test cannot detect at all. So "no effect of
software on feature use" is **not established** for the largest feature shift in the data, and the NSEC3 case
may be a counterexample (possibly a CVE-driven one -- the owner's original hypothesis included CVEs).
The adoption (prevalence) result is unaffected.

What the full run did show: the early-2024 caps of 50 (PowerDNS Rec, Knot Resolver) were followed by an
unusual but small drop (<1 pp) in .ch/.li names above 50 iterations.

## 6. What to do next, in order

1. **Get Josh's full-run data files** (the local data ends 2023-12 and cannot test 2024-25 at all):
   `out/openintel_full/server/timeline_monthly.parquet`, `out/openintel_full/panel/timeline_monthly.parquet`,
   `out/openintel_full/coverage.json`, `out/analysis/software_vs_adoption.json` (+ the `software_vs_adoption_*.csv`).
   Point the scripts at them with `DNSSEC_SERVER_RUN=<dir> DNSSEC_PANEL_RUN=<dir>`.
2. **Date each TLD's NSEC3 drop exactly** from the `nsec3_iterations` dimension (owner NAMES, not zones; shares
   use `domain_days`, never `domains_peak`).
3. **Fix the mapping** in `scripts/software_vs_adoption.py`: map `l02-nsec3-max-iterations-50` (BIND 9.20) also
   to `iter0` as a direct signer change; keep the validator caps on `iter_gt50`; add an **ecosystem-event test**
   for KeyTrap (2024-02): did each TLD's >0-iteration share drop within 12 months more than after other
   months? Report per TLD and with break masking. Keep feature-family headline byte-identical except the new
   rows/keys; deterministic (seed 20260929); tests in `tests/test_software_vs_adoption.py`.
4. **Unit-correct the feature-use release count** (26 of 144): one movement per program x corpus (group
   complementary shares such as ECDSA up / RSA down). Same approach as `unit_program_x_corpus` for prevalence.
5. Have a **fresh agent verify** (the project rule: never skip verification), then rebuild the notebook
   (`python notebooks/build_software_vs_adoption_notebook.py` with the env vars set), commit, and ask before
   pushing.
6. Then update the Slack message (section 8).

## 7. The owner (how to work with them)

- Writes tersely, often with typos; means precise things. Wants plain language and short messages.
- Rejected wording: "chance band", "luck", "by chance", "chance alone", fractional expected counts like
  "~2.5" (use percentages: "5% of jumps vs 4% of any month"), "49 releases" (they are 49 program x TLD
  combinations), "~1,000 random months" (series have ~100-150 months), RFC 9276 framed as "92-99.9% at
  publication" (trivial for a brand-new RFC; use what happened after), calling RFC 9276 the newest RFC
  (9904/9905, Nov 2025, are newer).
- Explain any statistic for a reader who knows nothing (the "1 in 10" idea), once, in plain words.
- The owner checks claims hard. If a number or framing is selective, they will catch it -- so state the
  inconvenient facts (e.g. the 2024 software changes) up front, not in a footnote.

## 8. The Slack message (current state)

Structure the owner asked for: "Hi, an update ... there isn't any measurable effect of updates because
1. 2. 3. ... an example ... paths to photos". Context and rules: `docs/handoff/09_slack_message_brief.md`.
The 3 points (releases 5 of 49; signing defaults 1 of 3 after removing the .nu break; signing waves 3 of 59,
5% vs 4%) are solid **for adoption**. The NSEC3 example must NOT claim "not software" -- the honest version
says the switch came in 2024-25, the year of KeyTrap and BIND 9.20, and that this is being checked. Safest
clean example: the .ch 2021 signing jump. Chart paths must point to
`reporting/charts/software_vs_adoption_full_run/` (e.g. 03_forward_ds_dnskey_rrsig.png,
06_adoption_release_tests.png, 07_adoption_default_changes.png, 53_rfc9276_iterations.png).

## 9. Mistakes not to repeat (all happened this session)

- Writing numbers into a message from memory instead of from the data (1,000 months; "49 releases";
  "~2.5" without saying it is an expected count).
- Presenting an example with a conclusion ("not software") while knowing contrary facts, and moving those
  facts to a caveat.
- Claiming coverage the data does not have (the local run ends 2023-12; anything about 2024-26 needs the
  full-run files).
- Mixing adoption (prevalence) and feature use under the word "adoption".
- Counting correlated tests (DS/DNSKEY/RRSIG; ECDSA up vs RSA down) as independent evidence.
