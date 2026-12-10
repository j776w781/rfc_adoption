# Brief: phrase the team Slack update on DNS software vs. DNSSEC adoption

For an agent with no other context. Your job is only to **phrase** a short Slack message to the research
team. Every fact you may use is below; do not add numbers that are not here, and do not soften or
strengthen a finding. The owner (a student, writing to their research group) reviews the text before
posting it by hand.

## The question the message answers

Does DNSSEC adoption follow the release updates of DNS software (BIND 9, Unbound, Knot DNS, Knot Resolver,
NSD, OpenDNSSEC, PowerDNS Authoritative, PowerDNS Recursor) -- new versions, default changes (e.g. "sign
with ECDSA by default"), RFC-driven changes, and CVE security patches? The suspicion was that operators do
not adopt DNSSEC features by hand but get them through automatic software updates.

## Definitions the team uses (use exactly these)

- **Adoption** = the % of unique domains in a month that have at least one DS record, at least one DNSKEY
  record, or at least one RRSIG record (the team calls these the adoption / prevalence metrics).
- **Feature use** (secondary, not "adoption") = which DNSSEC settings the *already signed* zones use:
  algorithm (ECDSA vs RSA), DS digest (SHA-1 vs SHA-256), NSEC3 iterations.
- **Data**: OpenINTEL forward zone files (TLDs .se, .nu, .gov, .ee, .ch, .li, and new .fr) and RIR reverse
  DNS (AFRINIC + ARIN pooled panel; reverse data has DS only).

## The data behind the latest results

Josh ran the full pipeline on the server against the full OpenINTEL cache (commit de807063 on branch
`parallel`, notebook `notebooks/dnssec_software_vs_adoption.ipynb`, executed, 0 errors).
- Forward TLDs now run to **Sept 2026** (the earlier local run stopped at Dec 2023 because it came from an
  older copy of the main drive).
- The "spill" drive added only **.fr** (Aug 2022 to Feb 2024).

## How the test works (explain in plain words, once)

For each release (or default change), measure how much adoption moved away from its existing trend in
the year after it. Do the same for every other month of the same series -- there are only about 100-150
usable months per TLD (2016-2026), so **never write "1,000 months"**. (Technically, for a program's whole
release calendar the calendar is shifted to a random offset 1,000 times, but the distinct shifts are just
the ~100-150 months of the window, so "the other months in the data" is the honest phrasing.) A release
counts as **"unusual"** if adoption moved more after it than after 9 out of 10 of those other months. Adoption wobbles on
its own, so even if software had no effect, about **1 in 10** releases would look unusual just by landing on
a wobble. A real effect would show up as many more than 1 in 10.

The test only detects lasting shifts of roughly 5 to 10 percentage points or more in the forward TLDs
(smaller ones would go unnoticed). Mention only if the owner asks for caveats; their last instruction was
to keep the message short and not over-explain.

## Results on the full data (adoption)

| finding | number | reading |
|---|---|---|
| Releases (counted once per program and TLD) | 5 of 49 **program-and-TLD combinations** unusual (NOT 49 releases: each test is one program's whole release calendar against one TLD's DS series or the reverse panel; 7 programs x 8 places, minus series too short to test; BIND is excluded here because it ships almost every month and is tested separately on its x.y.0 feature releases, 0 of 19 unusual) | about 1 in 10 = same as other months -> no effect |
| Default changes that could change whether a zone is signed (e.g. BIND 9.16 `dnssec-policy` default, Knot's automatic key management) | 3 of 8 unusual, but caused by a 2018-19 change in how .nu was measured; with those months excluded, **1 of 3** | no robust effect |
| Signing waves = months where the number of signed domains jumps or drops sharply (>=300 domains, >=10% of the previous month, >=4x the usual monthly change) | **3 of 59** came right after a relevant default change; other months give ~2.5 | no link |
| Measurement breaks | the scanned zone lists of .se (2017, 2018-19), .nu (2017, 2018-19) and .gov (2018, grew ~4.5x) changed sharply | most big month-to-month moves are measurement, not signing |

Headline: **no measurable effect of software updates on adoption.**

## Other findings that may be mentioned

- **Old practice lingers after new RFCs.** A year after RFC 9276 (Aug 2022) asked for zero NSEC3
  iterations, use of extra iterations was unchanged in 5 of 7 TLDs (it fell only in .ch and .li).
  After RFC 8624 (June 2019) deprecated SHA-1 DS, it took 34-47 months (3-4 years) to fall below half.
  Do NOT phrase this as "92-99.9% still used extra iterations at publication" -- that is trivially true of
  any brand-new RFC; the owner rejected it. Do NOT call RFC 9276 the newest RFC (RFCs 9904/9905, Nov 2025,
  are newer).
- **CVEs.** DNSSEC CVE fixes are almost all in validating resolvers; a validator patch does not change what
  a zone publishes, so it cannot show up in adoption. The programs that do not validate (NSD, OpenDNSSEC,
  PowerDNS Authoritative) have no DNSSEC CVEs. Most fixes ship before the CVE is published (coordinated
  disclosure).
- **Still open (one line, low key):** whether *feature use* (e.g. ECDSA vs RSA among signed zones) shifts
  after releases. Raw count 26 of 144 tests vs ~15.6 expected, but it is concentrated in two 2021
  movements (the .ch/.li switch to ECDSA; the drop in NSEC3 iterations) that are counted several times;
  a corrected count is pending and is not expected to change the picture.

## Style rules from the owner (follow them)

- **Short.** Bullets, no over-explaining. The owner asked repeatedly to shorten.
- **Never use "chance band", "luck", "by chance", or "chance alone".** Compare with "the other months in
  the data" instead ("about the same rate as other months").
- **Express the signing-wave baseline as a percentage** (5% of jumps vs 4% of any month), never as "~2.5":
  a fractional expected count confused the owner.
- **Never claim a thousand months** -- the series have only ~100-150 months each.
- **Never say "49 releases"** -- the 49 are program-and-TLD combinations, each covering many releases.
- Explain "1 in 10" once in plain words, for readers who know no statistics (see "How the test works").
- Define adoption in parentheses at its first mention.
- Say "a measurement change in .nu" rather than statistical jargon; no p-values, no percentiles, no
  "unit", no "program x corpus".
- It is work in progress only for the feature-use point; the adoption conclusion is final for this data.

## Attachments the message announces

- `out/analysis/cross_program_defaults_normalised.csv` -- per-program DNSSEC-related default changes
  (program, release, date, mechanism, linked RFC where recorded, before/after).
- `out/analysis/cross_program_cves_normalised.csv` -- CVE fixes per program (fix release, latency).
- Charts, if any: export from Josh's executed notebook on branch `parallel`; the PNGs in a local
  `reporting/charts/software_vs_adoption/` may be from the old run.

## The owner's last approved draft (start from this)

> Hi all, an update on DNS software vs. DNSSEC adoption (% of domains with a DS, DNSKEY or RRSIG record).
> Josh's full run is in: all TLDs through Sept 2026, plus .fr.
>
> **No measurable effect of software updates on adoption.**
>
> How I checked: for each program and each TLD, I measured how much adoption changed in the year after that
> program's releases, and compared that with the same measurement after every other month of the data
> (about 100-150 months per TLD). A combination counts as "unusual" if adoption moved more after the
> releases than after 9 out of 10 other months. Adoption wobbles on its own, so even if software had no effect, about 1 in 10
> combinations would look unusual just by landing on a wobble. An effect would show up as many more than 1 in 10.
>
> - **Releases:** 5 of 49 program-and-TLD combinations unusual -- about 1 in 10, so no more than other months.
> - **Signing-related defaults:** 1 of 3 once a 2018-19 .nu measurement change is excluded.
> - **Signing waves:** only 3 of 59 sudden jumps or drops in signed domains (5%) came right after a default
>   change, about the same as for any month (4%). So the big waves weren't set off by software.
> - **Old practice lingers after new RFCs:** a year after RFC 9276 (2022) asked for zero NSEC3 iterations,
>   use of extra iterations was unchanged in 5 of 7 TLDs; after RFC 8624 (2019) deprecated SHA-1 DS, it
>   took 3-4 years to fall below half.
> - **CVEs:** the fixes are in validators, which don't change what zones publish.
>
> Still checking whether algorithm choice (e.g. ECDSA vs RSA) shifts after releases, but I don't expect it
> to change the picture.
>
> Attached: per-program timelines with DNSSEC-related defaults and CVE fixes.

## Where the numbers come from (if you must check one)

- Full-run results: the executed notebook on branch `parallel` (commit de807063), sections "The short
  answer", "2b. Adoption", and "6. Successor RFCs".
- Methods and definitions: `docs/handoff/07_software_vs_adoption.md` (Phase 7) and
  `docs/handoff/03_prevalence_metrics.md` (the adoption metrics).
