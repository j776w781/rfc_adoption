# Docs: where to start, and what is out of date

**Start here**
- [research_inventory.md](research_inventory.md): what the research has and lacks across all three sub-projects, which numbers are safe to quote, and the next steps.
- [handoff/10_handoff_next_agent.md](handoff/10_handoff_next_agent.md): the latest handoff for the software-vs-adoption work. It covers the full-run results and the open NSEC3 2024–25 question.
- [../scripts/nas/README.md](../scripts/nas/README.md): how to get the full-run numbers off the NAS host. They are not on any laptop.

**Definitions and method**
- [vocabulary.md](vocabulary.md): measurement vocabulary.
- [stages.md](stages.md): first seen, partial and common stages, and how their thresholds were swept.
- [full_run.md](full_run.md) and [running_at_scale.md](running_at_scale.md): running the pipeline on the full corpus.
- [architecture.md](architecture.md), [adding_an_rfc.md](adding_an_rfc.md), [rfc_coverage.md](rfc_coverage.md), [additional_corpora.md](additional_corpora.md).
- [prior_work.md](prior_work.md) and [open_source_tool_survey.md](open_source_tool_survey.md).

**Results**
- Software vs adoption (Phase 7), the current analysis:
  - [handoff/07_software_vs_adoption.md](handoff/07_software_vs_adoption.md);
  - [releases_vs_adoption.md](releases_vs_adoption.md);
  - [release_scan.md](release_scan.md).
- Full-run findings: [full_run_findings.md](full_run_findings.md).
- Why some RFCs are adopted fast and some never (the main question): [rfc_why.md](rfc_why.md).
- Operator ease: the literature review in [research/](research/), starting at [research/00_synthesis.md](research/00_synthesis.md).

**Out of date: read with care** (from the research inventory, §6)

| Doc | Problem |
|---|---|
| `../README.md` | Says three forward zones starting 2018, 8 RFCs, checklist 0.2.1 and 718 tests. |
| [measuring_adoption.md](measuring_adoption.md) | Says a rescan is needed, and still has the withdrawn monotonic claim. |
| [bottom_up.md](bottom_up.md) | Says RFC 5011 and RFC 9276 are not scanned. |
| [software_crossref.md](software_crossref.md), [cve_crossref.md](cve_crossref.md) | Say vendors *caused* the 2021 collapse. Phase 7 shows timing only. |
| [cve_vs_rfc_rates.md](cve_vs_rfc_rates.md), [program_rfc_cases.md](program_rfc_cases.md) | Built before the program timelines were verified. |
| `out/server_run/summary.md` (not in git) | Predates the month-label fix. |

Ed25519's first-seen date differs across six docs. The NAS export's `algorithms/first_seen.csv` gives one table per corpus and threshold, which settles it.

**Phase history:** [handoff/](handoff/) holds the briefs and outputs of phases 1–8, the verification reports in `handoff/verify/`, and [handoff/RESUME.md](handoff/RESUME.md), the long-form history.
