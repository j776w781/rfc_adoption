# How easily can operators bring DNSSEC zones up to spec? Synthesis of existing research

Question: how easy is it for an operator to migrate an existing signed zone to the latest RFC and
CVE-patch recommendations (algorithm, DS digest, NSEC3 parameters, KeyTrap-era limits), per zone and per
environment, and how long does it take?

Sources: four research reports written 2026-10-04, each citing only sources the agent opened:
- `01_measured_migrations.md` -- academic measurement studies (20 entries)
- `02_operator_environment.md` -- operators, registrars, registries, automation (~30 sources)
- `03_nsec3_rfc9276_keytrap.md` -- NSEC3 / RFC 9276 / KeyTrap and dated registry changes
- `04_software_migration_effort.md` -- what each program needs from the operator; field patch studies

Verification markers in those files: full text read, abstract only, slides/blog, or "unverified" (seen
only as a search snippet). Claims below marked (snippet) or (inference) are not confirmed.

## 1. The short answer

How hard a migration is depends on three things, in this order:

1. **Whether the parent has to act.** Changes that touch the DS (algorithm roll, KSK roll, DS digest)
   need the registrar and registry: manual web forms or e-mail, often unvalidated, and 40-50% of
   customers fail even the first DS upload when DNS operator and registrar are different companies
   (Chung et al., IMC 2017; Cloudflare 2018). Changes that stay inside the zone (NSEC3 parameters, ZSK
   rolls) are a one-line config change or one command per zone, with no parent involved.
2. **Who operates the zone.** A handful of operators hold most signed zones: the top 10 serve at least
   77.7% of NSEC3 domains (Daniluk et al., IMC 2024); 2 registrars cover 50% of properly signed
   .com/.net/.org (Chung et al., IMC 2017). A bulk hoster that is also the registrar changes one template
   and its own registry channel, so one decision migrates hundreds of thousands of zones at once. A
   self-hosted enterprise, bank or agency rolls keys by hand, depends on appliance or HSM vendors (e.g.
   Infoblox defaulted to 10 NSEC3 iterations until 2026; the DISA STIG mandates NSEC3), and fears outages.
3. **Whether anything forces or rewards the change.** Without a push, even trivial changes wait for years:
   87.8% of NSEC3 domains still broke RFC 9276 two years after it (Daniluk et al.). Pushes that worked:
   registry incentives (.se, .nl, .ch), registry-enforced removals on a fixed date (.be SHA-1 DS 2020; .ch
   algorithm 5/7 and SHA-1 DS in April 2023), validators rejecting old settings, compliance checkers
   (Zonemaster), government mandates with central monitoring (US federal, Rose 2012).

## 2. Per environment

| environment | DS-touching changes (algorithm, KSK, digest) | in-zone changes (NSEC3, ZSK) | what moves them |
|---|---|---|---|
| bulk hoster that is also the registrar | easy, in bulk | easy, in bulk | registry incentives, checkers, platform upgrades; one decision = a step in the data |
| managed DNS provider, separate registrar | hard: customer must upload the DS; ~half never do | easy for the provider | provider decision |
| registry that computes the DS itself (e.g. .be) | the registry can migrate everyone without owner action | n/a | registry decision |
| ccTLDs with CDS/CDNSKEY automation (.cz since 2017, .ch/.li by 2018, .se/.nu from Oct 2021) | DS bottleneck removed (3-7 days of consistent scans) | n/a | operator publishes CDS |
| gTLDs (.com etc.) | CDS automation blocked pending ICANN approval | -- | -- |
| self-hosted enterprise / bank / agency | hardest: manual, vendor-bound, outage-averse | one command, but often appliance defaults | mandates + monitoring; registry enforcement |

## 3. Software side (from `04`)

- BIND 9 with dnssec-policy and Knot DNS: an algorithm roll or NSEC3 change is a config edit; the software
  runs the RFC 6781 timing. The DS step at the parent still needs the operator (or CDS + parental agents).
- PowerDNS Authoritative: algorithm roll is a six-phase manual procedure; NSEC3 is one `pdnsutil
  set-nsec3` per zone. NSD: signing is external (manual). OpenDNSSEC: policy change is possible but timing
  is opaque, and how NSEC3 parameters transition on an existing zone is undocumented.
- **A new default does not migrate existing zones** -- parameters stay with the zone. The documented
  exception: Knot DNS 3.2 (2022) re-signs zones that rely on the default to 0 iterations on upgrade, and
  3.5 (2025) does the same for the salt. BIND 9.20 (July 2024) removed auto-dnssec and its dnssec-policy
  accepts only 0 iterations, so BIND-based operators upgrading to 9.20 had to move.
- KeyTrap limits are automatic on validator upgrade, but upgrades are slow: field studies show 8-25% of
  servers unpatched months later, and 150 (2021) was still the most common NSEC3 limit in 2024. No study
  gives a time-to-patch curve for any DNS CVE, and no version census of authoritative servers after 2020.
- Hosting control panels lagged: Virtualmin rejected 0 iterations (2024); cPanel accepts the empty salt "-"
  only from version 132.

## 4. Durations measured in the literature

| change | duration | source |
|---|---|---|
| new algorithm, standard to wide deployment | about a decade (ECDSA: >4.5 years to 100k domains) | Müller et al., IMC 2020 |
| one TLD algorithm roll | weeks to months of execution after months or years of preparation | ICANN72; SIDN; RIPE NCC |
| resolvers picking up a published DS change | hours, at most 48 h | Müller et al., TNSM 2019 (.se roll) |
| KSK roll, second-level domains | >70% never rolled in 21 months | Chung et al., USENIX Sec 2017 |
| NSEC3 to RFC 9276 | 87.8% non-compliant 2 years after the RFC | Daniluk et al., IMC 2024 |
| registry-enforced removal | a single date | .be 2020; .ch April 2023 |

## 5. What this says about our own observations

- **Sudden steps per TLD = operator or registry decisions.** Every source agrees the operator, not the
  zone, is the unit of change.
- **.ch/.li 2021: the signing jump was a registry incentive.** SWITCH announced its resilience incentive on
  3 March 2021; signed .ch went from 6% to 35% within a year as registrars signed whole portfolios, 89%
  with ECDSA; Hostpoint auto-signed ~800k domains (28 July 2021). This matches our ~7% -> ~40% .ch jump.
  Part of the ".ch switch to ECDSA" is therefore new zones arriving with ECDSA, not old zones rolling
  over -- separate newly signed zones from re-signed ones before calling it a migration.
- **NSEC3 2024-25 drops: no registry or hoster announcement found** for .se, .nu, .ee, .ch or .li. The
  TLD zones themselves had already moved (.nu to NSEC in Nov 2020, .ch to NSEC in Nov 2023, .fr to 0
  iterations in Oct 2022, .gov to NSEC in Oct 2023-Jan 2024), so registry signers do not explain the
  drop. The big hosters were still non-zero in March 2024 (Loopia 1/1, one.com 5, Hostpoint 1 with a
  40-byte salt). The one dated pressure in the window: **Zonemaster** (run by Internetstiftelsen and Afnic)
  flagged any iterations above 0 as ERROR from 18 March 2024 to 26 June 2025. Plausible drivers, in
  order of support: bulk hoster decisions nudged by Zonemaster and by software upgrades (BIND 9.20; Knot
  3.2/3.5 upgrades). KeyTrap created no breakage pressure (1-10 iterations still validate everywhere) and
  no operator is documented citing it. **Our OpenINTEL data are the primary evidence for when each change
  happened** -- no published study dates them.
- **.gov residual ~50%** fits the DISA STIG requiring NSEC3 on Infoblox and Infoblox defaulting to 10
  iterations until NIOS 9.1.0 (March 2026).
- **SHA-1 DS in .ch/.li: confirmed in our data (checked 2026-10-04, local server run, mean daily share
  of DS-carrying zones).** .ch SHA-1 DS 6.6% (2022-09) -> 5.1% (2023-03) -> 2.7% (2023-04, removal
  mid-month) -> 0.0% from 2023-05; .li 8.8% -> 5.4% -> 2.9% -> 0.0%. Algorithm 5/7 DS (already <0.3%)
  also hit 0 in 2023-05. The registry's enforced removal shows as a one-month step to zero; the October
  2022 notice alone moved only about a quarter of the remaining SHA-1 zones in six months. The clearest
  single example of "what actually makes zones change": registry enforcement, not software or RFCs.

## 6. Gaps the literature leaves (where this project can contribute)

1. No longitudinal study of NSEC3 parameters after RFC 9276 -- Daniluk et al. is one snapshot (March 2024).
2. No longitudinal study of the SHA-1 -> SHA-256 DS migration after RFC 8624.
3. No per-zone or per-operator time-to-migrate measure, and almost nothing separating already-signed
   zones from newly signed ones.
4. Nothing links CVE or resolver-patch releases (KeyTrap) to authoritative configuration changes.
5. No time-to-patch curve for any DNS CVE; no authoritative-server version census after 2020.
6. No peer-reviewed operator interview or survey on why parameters are not migrated.
7. Nothing specific to .ee; nothing naming the operators behind the .ch/.li and .se/.nu steps.

## 7. Next analyses this suggests (with our data)

1. Date each TLD's NSEC3 drop exactly (needs the full-run timeline from the server) and compare with the
   Zonemaster ERROR window (2024-03-18 to 2025-06-26), BIND 9.20 (2024-07) and Knot 3.5 (2025-09).
2. ~~Check for a step in .ch/.li SHA-1 DS and algorithm 5/7 in April 2023.~~ Done: confirmed (section 5).
3. Split the .ch/.li ECDSA rise into newly signed vs re-signed zones (needs per-zone data; the monthly
   timeline cannot separate them).
4. Attribute steps to operators via NS records (OpenINTEL measures NS; our timeline does not keep it).

## 8. Claims to double-check before citing

- A ".de outage of May 2026" mentioned in `01` (not verified here).
- "Loopia runs PowerDNS" is an inference from its 1/1 parameters (`03`).
- 52% signed .ch at end-2025 (snippet only, `02`).
- IMC 2020 "Reality of Algorithm Agility": slides and abstract read, not the full paper.
- "Zeros Are Heroes": `03` read the full PDF; `02` saw only the abstract -- prefer `03`'s figures.
