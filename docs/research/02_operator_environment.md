# 02 — Operator and environment factors in DNSSEC "feature migration"

Research question (owner): how easy is it for an operator to migrate / become "up to spec" with current RFC
recommendations (algorithms, DS digests, NSEC3 parameters, CVE-driven settings), per zone and per environment,
and what makes it hard or easy?

Angle of this note: **who operates the zone** (managed DNS vs self-hosted), **who controls the DS** (registrar),
**what the registry does** (incentives, policy, re-signing), **automation** (CDS/CDNSKEY), **operator attitudes**,
and **environment** (government, enterprise, SMB, ISP).

Rules followed: only sources that were actually opened (full text, slides or at least the abstract) are cited.
"Not found" is stated where a claim could not be confirmed. Status of each source is marked
[full text], [slides], or [abstract].

Link to our observation: per-TLD **sudden steps** (e.g. .ch/.li to ECDSA in 2021; TLD-by-TLD drop of NSEC3
extra iterations late 2024–2025) rather than gradual drift.

---

## A. Academic sources

### A1. Chung et al., "Understanding the Role of Registrars in DNSSEC Deployment" — ACM IMC 2017 [full text]
- Authors: Taejoong Chung, Roland van Rijswijk-Deij, David Choffnes, Dave Levin, Bruce M. Maggs, Alan Mislove, Christo Wilson.
- URL: https://ssl-research.ccs.neu.edu/paper/imc17.pdf (also https://research.utwente.nl/en/publications/understanding-the-role-of-registrars-in-dnssec-deployment/)
- Data: .com/.net/.org zone files, ~daily .nl and .se snapshots (.se from open data); hands-on purchase of domains from top-20 registrars.
- Key findings relevant to "ease of migration":
  - Deployment is **concentrated in very few registrars/operators**: covering 50% of all .com/.net/.org domains needs the top 26 registrars, but 50% of the *properly DNSSEC-signed* domains are covered by **just two registrars**; four DNS operators cover 57% of partially deployed domains and two cover 54% of fully deployed domains.
  - Of the top 20 registrars, only 3 sign when they are the DNS operator; only NameCheap by default (and only on pricier plans); OVH opt-in; GoDaddy charged $35/yr.
  - DS upload for self-hosted / third-party-operator domains: 12 registrars offer a web form (10 of 12 do **no validation**), 7 need human contact (email/chat); 4 of 7 email channels didn't authenticate the sender; one chat agent installed the DS on someone else's domain.
  - Third-party DNS operator (Cloudflare) + separate registrar: only **~60%** of domain owners complete the DS upload step.
  - **Financial incentives**: .nl (EUR 0.28/domain/yr discount) and .se (10 SEK/yr) with daily registry validation. Registrars like Antagonist (95.4% of its .nl signed vs 52.7% elsewhere) and Binero (92.9% of .se vs 37.8% elsewhere) sign heavily *only where paid*. Loopia and KPN signed .com zones but did **not** upload DS unless asked — capability existed, incentive did not. The .se registry reported that raising the discount from 2.5% to 5% made signed domains jump "literally overnight".
- Ease of migration: easy (and invisible) when the registrar is also the DNS operator and has automated signing; hard for owners with split registrar/operator, because DS changes go through weak manual channels.
- Relation to our "sudden steps": direct support. A handful of registrar-operators control most signed zones per ccTLD, and they change behaviour in bulk in response to registry-specific policy/money, producing **TLD-specific** step changes (the same registrar behaves differently in different TLDs).

### A2. Chung et al., "A Longitudinal, End-to-End View of the DNSSEC Ecosystem" — USENIX Security 2017 [abstract]
- Authors: Taejoong Chung, Roland van Rijswijk-Deij, Balakrishnan Chandrasekaran, David Choffnes, Dave Levin, Bruce M. Maggs, Alan Mislove, Christo Wilson. Distinguished Paper.
- URL: https://www.usenix.org/node/203653
- Findings: 31% of DNSSEC-supporting domains fail to publish all records needed for validation (mostly missing DS); 39% use insufficiently strong KSKs; 82% of resolvers request DNSSEC records but only 12% validate.
- Ease: shows the DS/registrar step as the main failure point and weak keys persisting (i.e. operators don't migrate key parameters on their own).
- Relation: weak/legacy parameters persist until the *operator* changes defaults — consistent with change happening in bulk per operator rather than per zone.

### A3. Müller, Toorop, Chung, Jansen, van Rijswijk-Deij, "The Reality of Algorithm Agility: Studying the DNSSEC Algorithm Life-Cycle" — ACM IMC 2020 [slides from ICANN69 DNSSEC & Security Workshop, 21 Oct 2020; venue confirmed only via secondary page]
- URL (slides): https://archive.icann.org/meetings/icann69/files/content=t_attachment,f_%22Moritz%20Mueller_slide_deck_icann_69_final.pdf%22/Moritz%20Mueller_slide_deck_icann_69_final.pdf
- Findings:
  - Standardisation -> support -> widespread deployment of a DNSSEC algorithm takes **about a decade**.
  - "DNSSEC is rarely the problem", but **lack of support in software and in the registration channel** (registries/registrars accepting the algorithm in DS/DNSKEY via EPP/web forms), plus the **complexity of algorithm rollovers**, are the barriers.
  - Software path: e.g. Ed25519 needed ~2.5 years to be usable (OS + OpenSSL, Ubuntu 18.04).
  - ECDSA P-256 deployment at domains: >4.5 years until the first 100k domains; **Cloudflare as a driver**; **.nl financial incentives drive adoption** (slide annotations "CloudFlare as a driver", "Financial incentives drive adoption").
  - Deprecation (RSASHA1-NSEC3-SHA1): SHAttered/birthday attacks had "only minor impact"; RFC 8624 recommendations "have some impact". Resolver-side deployment driven by large resolver operators.
- Relation: very strong. Algorithm adoption curves are dominated by single large operators (Cloudflare) and registry incentives — i.e. **steps**, not drift. Supports our finding that software release dates don't explain timing.

### A4. Müller, Chung, Mislove, van Rijswijk-Deij, "Rolling With Confidence: Managing the Complexity of DNSSEC Operations" — IEEE TNSM, 2019 [abstract]
- URL: https://doi.org/10.1109/TNSM.2019.2916176 (metadata via https://api.openalex.org/works/doi:10.1109%2FTNSM.2019.2916176)
- Findings: operators must replace keys, upgrade algorithms, respond to breaches; timing errors can make zones unavailable; industry guidelines exist but concrete guidance on executing rollovers in live environments is scarce. Method/tool to compute safe rollover timing, validated on **.se** (algorithm rollover of the .se TLD).
- Ease: rollovers are risky because timing depends on TTLs and resolver caches; a well-resourced registry can engineer it, a small operator generally cannot.
- Relation: explains why a TLD-level operator plans a single, carefully timed switch (step) rather than gradual change.

### A5. Osterweil, Fotouhi Tehrani, Schmidt, Wählisch, "From the Beginning: Key Transitions in the First 15 Years of DNSSEC" — IEEE TNSM 19(4), 2022 [abstract]
- URL: https://arxiv.org/abs/2109.08783
- Findings: anatomy/classification of key transitions over 2005–2020; **measurable gaps between prescribed key-management processes and transitions in the wild**; evidence that *non-compliant transitions are needed in operations*.
- Ease: RFC-prescribed rollover procedures (RFC 6781/7583) are not what operators actually do; practice diverges.
- Relation: transitions observed are operator-specific procedures — consistent with abrupt, operator-chosen events.

### A6. Shulman & Waidner, "One Key to Sign Them All Considered Vulnerable: Evaluation of DNSSEC in the Internet" — USENIX NSDI 2017 [abstract]
- URL: https://www.usenix.org/conference/nsdi17/technical-sessions/presentation/shulman
- Findings: 2.1M DNSSEC keys from popular signed domains (1.9M RSA): 35% of signed domains use RSA keys that **share moduli** with other domains; 66% use keys ≤1024 bit or with shared GCD. Operators reuse one key across many zones (one key shared by >132,000 domains, per secondary summary).
- Ease: hosting providers sign many zones with the same tooling/keys — so a change of key policy at one provider flips huge numbers of zones at once.
- Relation: mechanism for sudden steps: one provider = one configuration = many zones.

### A7. Daniluk, Nosyk, Duda, Korczyński, "Zeros Are Heroes: NSEC3 Parameter Settings in the Wild" — ACM IMC 2024 (Madrid) [abstract + APNIC/RIPE Labs summaries; ACM PDF returned 403]
- URLs: https://dl.acm.org/doi/10.1145/3646547.3689017 ; https://blog.apnic.net/2024/12/12/zeros-are-heroes-nsec3-parameter-settings-in-the-wild/ ; https://labs.ripe.net/author/cordian-daniluk/zeros-are-heroes-nsec3-parameter-settings-in-the-wild/ ; HAL: https://hal-lara.archives-ouvertes.fr/LIG_SRCPR_DRAKKAR/hal-04694771v1
- Findings: of 302M registered domains, 15.5M use NSEC3; **87.8% do not comply with RFC 9276**; only 12.2% use 0 extra iterations; ~8.6% use no salt; a dozen use 500 iterations. **Top 10 name-server operators serve at least 77.7% of NSEC3-enabled domains, and only 3 of those 10 comply** for a fair share of their domains (operators not named in the blog summaries). TLDs themselves mostly already use 0 iterations; 85.4% of TLDs set opt-out. Resolvers: 78.3% of 114k validating resolvers enforce RFC 9276 limits (59.9% treat as insecure), 18.4% return SERVFAIL (often from 151, 1 or 101 extra iterations) — so non-compliance can make zones unreachable.
- RIPE Labs comment thread: S. Bortzmeyer pointed to an AFNIC announcement of moving to RFC 9276-compliant settings (registry-level change; AFNIC page itself not opened — see B-section if found).
- Ease: NSEC3 parameters are a **signer default**, so compliance is a function of the ~10 operators' configurations, not of individual zone owners. Fixing it is cheap technically (a re-sign) but only happens when the operator changes its template.
- Relation: very strong match to our **TLD-by-TLD drop of extra iterations in late 2024–2025**: measurement baseline (data 2024) shows heavy operator concentration, CVE-2023-50868 (Feb 2024) and resolver enforcement create pressure; change then appears as step changes when each large operator/registry re-signs.

---

## B. Registry and grey literature

### B1. SWITCH (.ch/.li registry), "Report 2021 of the .ch Registry" [full text]
- URL: https://www.nic.ch/export/shared/.content/files/SWITCH_Report_Registry_2021.pdf
- Findings:
  - **DNS resilience programme** (financial incentive, 2022–2026), announced to registrars on **3 March 2021** (25 registrars attended). Target: ≥60% of .ch signed by end-2026.
  - Mechanism: non-"secure" domains cost **CHF 1 more** at renewal; the surplus is refunded to registrars by "resilience points" for secure domains; criteria measured **daily by an independent monitor**; criteria set by a DNS Advisory Board (OFCOM, registrar rep, SWITCH).
  - Signed .ch rose from **6% (start 2021) to 35% (1 Jan 2022), >820,000 domains**: "The announcement of the programme has already prompted several Registrars to **sign their entire inventory** of domain names with DNSSEC."
  - Algorithm mix end-2021: **89% ECDSA** (alg 13: 731,004 domains, 88.95%), 11% RSA; ECDSA share +4 points vs 2020.
  - DNSSEC Day 22 Nov 2021 for registrars/operators to share experience signing large numbers of domains.
- Ease: once a registrar has a signing pipeline, it signs its *whole book* in one go; the registry's price signal is what triggers it.
- Relation: **directly explains the .ch/.li 2021 step**. Caution for our interpretation: part of the 2021 "switch to ECDSA" in .ch may be a **composition effect** — hundreds of thousands of *newly* signed zones entering with ECDSA (registrars' default) — not existing zones rolling algorithm. Worth checking in our data (zones signed before 2021 vs new entrants).

### B2. Jan-Piet Mens, "DNSSEC provisioning automation with CDS/CDNSKEY in the real world" — blog 5 Oct 2021, republished APNIC blog 2 Nov 2021 [full text]
- URLs: https://jpmens.net/2021/10/05/dnssec-cds-cdnskey-in-the-real-world/ ; https://blog.apnic.net/2021/11/02/dnssec-provisioning-automation-with-cds-cdnskey-in-the-real-world/
- Findings: CDS/CDNSKEY processed by .ch/.li (SWITCH, by 2018), .cz (before 2017), .se (from Oct 2021), .fo (CentralNIC). SWITCH acceptance rules: CDS consistently published for **3 consecutive days** on all nameservers (reachable over TCP); any change resets the counter (72h as compromise against hijack). No adoption numbers. "CDS and CDNSKEY have thus far seen very little adoption by registries."
- Ease: with CDS, DS rollover for algorithm change no longer needs the registrar's web form — removes the main bottleneck for self-hosted operators in those TLDs (.ch/.li/.se/.cz), but not in gTLDs.
- Relation: .ch/.li/.se are exactly the TLDs in our dataset that support CDS early → algorithm/DS-digest rollovers by DNS operators are cheaper there.

### B3. Barbara Jantzen & Peter Thomassen, "Towards an industry best practice for DNSSEC automation" — APNIC Blog, 25 Feb 2026 [full text]
- URL: https://blog.apnic.net/2026/02/25/towards-an-industry-best-practice-for-dnssec-automation/
- Findings: validation ~36%, secure delegation ~7% (2025). Automation via authenticated CDS/CDNSKEY: RFC 7344 (old signs new), RFC 9615 (bootstrapping via existing trust chain), RFC 9859 (child-to-parent NOTIFY). Working implementations at **.ch, .cr, .cz, .li, .se, .uz, .za** ("they work!"). Main obstacle: **.com and other gTLDs need ICANN approval** to automate; .com ≈42% of all domains. IETF DNSOP guidelines cover acceptance checks, reporting, registration locks, concurrent updates.
- Ease: in ccTLDs with CDS, DS maintenance is automatic; gTLD-registered zones still depend on registrar APIs.
- Relation: supports that the registry's choice of automation is a TLD-level factor; consistent with TLD-specific timing.

### B4. Afnic, "RFC 9276: Afnic adopts the no-salt diet" — Afnic expert paper, 25 Oct 2022 [full text]
- URL: https://www.afnic.fr/en/observatory-and-resources/expert-papers/rfc-9276-afnic-adopts-the-no-salt-diet/
- Findings: Afnic changed NSEC3 for the zones **it operates** (no salt, 0 extra iterations; kept NSEC3 + opt-out) in the weeks after Oct 2022, **triggered by an ICANN alert** that its NSEC3 settings no longer conformed. Of 1,487 TLDs, 97% of NSEC3 TLDs already used recommended parameters. In **.fr, among ~750,000 domains (per the fetched summary; probably the signed .fr SLDs — not verified), only 1.5% used zero iterations**; several hundred used >150 iterations. Afnic urged operators far from majority practice to review settings.
- Ease: the registry changed its own zone in weeks (one actor, external nudge). Second-level zones remained far behind because the change sits with each DNS operator's signer defaults.
- Relation: explains a **registry-level step (late 2022)** for the TLD apex vs. the much later **second-level** steps we see (2024–2025) — two different actors, two different times.

### B5. SIDN, "Updating NSEC3 parameters prevents problems with validating resolvers" — SIDN news, 7 Jan 2025 [full text] and "Disable advanced features of NSEC3 security technology for DNSSEC" — SIDN, 15 Nov 2021, updated after end-2022 [full text]
- URLs: https://sidn.nl/en/news-and-blogs/updating-nsec3-parameters-prevents-problems-with-validating-resolvers ; https://www.sidn.nl/en/news-and-blogs/disable-advanced-features-of-nsec3-security-technology-for-dnssec
- Findings: .nl zone itself moved to 0 iterations/empty salt at **end of 2022**. In Jan 2025, **46% of signed .nl domains using NSEC3 still used ≥1 extra iteration** (3 per 1,000 used 100). TransIP had already set 0 before the guidance (an early large operator). SIDN said it would examine making compliant NSEC3 parameters a **condition of its DNSSEC incentive scheme** (consult stakeholders first).
- Ease: two years after the BCP, half of zones not compliant: the operator (not the registry) is the bottleneck. The registry's lever is the incentive criteria.
- Relation: registries converting guidance into **incentive criteria** is a plausible trigger for the TLD-by-TLD 2024–2025 steps (compare .ch's daily-measured "secure" criteria, B1). Our dataset lacks .nl, but the mechanism generalises.

### B6. Internetstiftelsen (Mikael Karlsson), "First large top-level domain to transition from NSEC3 to NSEC" — 23 Nov 2020 [full text]
- URL: https://internetstiftelsen.se/?p=114111
- Findings: .nu migrated **from NSEC3 to NSEC** in Nov 2020 after testing since Aug 2020 ("no larger TLD has ever successfully completed a shift from NSEC3 to NSEC"). Rationale: zone file public since 2017, so NSEC3's anti-enumeration was redundant; reliability problems with NSEC3 chains at other European TLDs. Plans to implement CDS/CDNSKEY for .se and .nu.
- Ease: even for an expert registry, a denial-of-existence change took ~3 months of testing — signals the perceived risk.
- Relation: TLD apex change in our dataset (.nu, Nov 2020) is a single deliberate registry event — a step.

### B7. Le, van Rijswijk-Deij, Allodi, Zannone, "Economic incentives on DNSSEC deployment: Time to move from quantity to quality" — IEEE/IFIP NOMS 2018 [abstract]
- URL: https://research.utwente.nl/en/publications/economic-incentives-on-dnssec-deployment-time-to-move-from-quanti/ (DOI 10.1109/NOMS.2018.8406223)
- Findings: per-domain incentives "may have the collateral effect of encouraging **large operators to massively deploy unsecure implementations** of DNSSEC"; large operators deploy weak configurations more often than small ones. Recommends registries tie incentives to security quality.
- Ease: large operators optimise for the incentive criterion; anything not in the criteria (key size, algorithm, NSEC3 params) is left at defaults.
- Relation: predicts our pattern — features change in bulk **when** the registry's criteria change, not when RFCs/software change.

### B8. Scott Rose (NIST), "Progress of DNS Security Deployment in the Federal Government" — USENIX LISA 2012 [full text]
- URL: https://www.usenix.org/system/files/conference/lisa12/lisa12-final-27_0.pdf
- Findings:
  - OMB M-08-23 (Aug 2008) required .gov signed by Jan 2009 and all federal second-level zones by Dec 2009. .gov signed Feb 2009; agencies lagged badly.
  - Reason: agencies "very independent" in running DNS; operations range from in-house staff/contractors to commercial hosting — "no one-size-fits-all approach".
  - Federal CIO Council **DNSSEC Tiger Team** (from Apr 2011): training, mailing list, **DHS weekly monitoring reports to admins and monthly reports to agency CIOs** -> 910 federal zones (54%) signed by 26 Mar 2012.
  - Most common errors: **ExpiredSigs and BadKeyRollover** — manual operations, or needing a human to interact with the registrar. NASA.gov bad rollover (Jan 2012) broke resolution for Comcast users.
  - Hardest lesson: finding who actually runs DNS, especially where operations were outsourced. Errors fell to <10 zones/day (1–2% of signed federal zones) once monitoring + automation (scripts, appliances, outsourcing) were in place.
- Ease (government environment): mandate alone was insufficient; mandate + central monitoring + named accountability (CIO reports) + automation worked. Rollovers remain the risky step.
- Relation: government zones move when a central body measures and reports — producing institution-wide steps (fits .gov in our data). Note: M-08-23 was rescinded in 2018 per secondary sources; requirement now via OMB Circular A-130 and NIST SP 800-53 rev 5 (per https://fedsecpol.com/glossary/dnssec-federal-requirements/ — secondary, not verified against primary text).

### A8. Matthäus Wander, "Measurement Survey of Server-Side DNSSEC Adoption" — TMA 2017 [full text]
- URL: https://dl.ifip.org/index.html/db/conf/tma/tma2017/tma2017_paper58.pdf
- Data: NSEC/NSEC3 zone enumeration of all TLDs, Jan 2017: 6.4M signed second-level domains.
- Findings: **10 TLDs hold 92% of all signed SLDs**; "This uneven distribution is caused by the effort of a few TLD operators to promote DNSSEC and provide deployment incentives" (.nl 8% registry-fee discount for two years; CZ.NIC technical support + co-funded registrar marketing; IIS/.se discount subsidised by the Swedish government). Incentive-driven registrars then also signed in .com. Key sizes: 512-bit ZSKs jumped from 14k (0.3%) to **275k (4%)**, "the majority of them can be attributed to a **hosting provider below cz**" — a single operator's default changes several percent of the global signed population.
- Ease: per-zone parameters are the operator's template; one hoster's choice moves hundreds of thousands of zones.
- Relation: textbook example of operator-driven steps (here in the wrong direction). Also shows TLD-level adoption is policy-driven.

### B9. SIDN, "Looking back at .nl's algorithm rollover" — 29 Aug 2023 [full text]
- URL: https://www.sidn.nl/en/news-and-blogs/looking-back-at-nls-algorithm-rollover
- Findings: .nl rolled RSA (8) -> ECDSA (13) in **July 2023** (also .amsterdam, .aw, .politie). Extensive dry runs with a dummy root zone; hundreds of validating resolvers monitored via RIPE Atlas; DS propagation slower than TTLs suggested; found an OpenDNSSEC bug (fixed in 2.1.13). Chose RFC 6840 behaviour over the RFC 6781 staged approach based on tests.
- Ease: for a well-resourced registry, a single algorithm roll is a months-long engineering project with bespoke monitoring; software bugs surface only at scale.
- Relation: TLD apex rolls are discrete, planned events — steps.

### B10. Afnic (Vincent Levigneron), "DNSSEC: change of algorithm for the .fr zone" — 17 Aug 2021 [full text]
- URL: https://www.afnic.fr/en/observatory-and-resources/expert-papers/dnssec-change-of-algorithm-for-the-fr-zone/
- Findings: .fr rolled RSASHA256 -> ECDSAP256SHA256 **13–22 July 2021** (new keys 14 Jul, DS at root switched 19 Jul, RSA removed 22 Jul). Blocking issue: HSM (AEP Keyper Plus) ECDSA signing took ~6 h vs ~30 min for RSA; fixed with ISC/OpenSC/libp11 work (3–5x speedup). Zone 1.1 GB -> 1.3 GB (dual-signed) -> <800 MB; DNSKEY responses -65%, NXDOMAIN responses -50%. No action needed from registrars/SLDs.
- Ease: the hardest part was **environment-specific** (HSM + PKCS#11 performance), not the protocol. Organisations with HSMs depend on vendors.
- Relation: .fr apex step in July 2021; our data on .fr SLDs should not move with it (SLDs are separate operators).

### B11. Taejoong Chung, "Why DNSSEC deployment remains so low" — APNIC Blog, 6 Dec 2017 [full text]
- URL: https://blog.apnic.net/2017/12/06/dnssec-deployment-remains-low/
- Findings (summary of A1 for practitioners): ~1% of .com/.net/.org properly signed; >30% of DNSKEY-publishing domains miss DS. **OVH's free opt-in DNSSEC reached >25% of its domains vs GoDaddy's paid ($35/yr) at 0.02%.** 40% of Cloudflare-operated domains that attempt DNSSEC fail to finish (DS step).
- Relation: price/default at the operator decides outcome — environment = "who is your registrar/hoster".

### B12. Sergi Isasi (Cloudflare), "Expanding DNSSEC Adoption" — Cloudflare blog, 18 Sep 2018 [full text]
- URL: https://blog.cloudflare.com/automatically-provision-and-maintain-dnssec/
- Findings: Cloudflare GA support for publishing CDS/CDNSKEY (RFC 8078) for all signed zones. Then only **.ch and .cz** consumed CDS; Gandi and several TLDs announced support. Only ~**50%** of Cloudflare customers who enable signing complete DS upload in the last 90 days (40% in earlier APNIC/IMC data); **.be and .nl >70%**.
- Ease: DS hand-off is the dominant failure point for managed-DNS customers whose registrar is a different company; TLD matters (registrar UX/incentives in .nl/.be).
- Relation: managed-DNS providers can switch algorithm for all customers only where DS can be updated automatically (CDS TLDs) or the provider is also registrar — otherwise an algorithm roll needs every customer to touch their registrar, so providers avoid it. Predicts that **algorithm changes in signed SLDs happen first/mostly in CDS-capable TLDs (.ch/.li/.se/.cz)** or within registrar-operators.

### B13. DNS Belgium, "DS SHA-1 removal" — project page, project carried out 2020 [full text]
- URL: https://www.dnsbelgium.be/en/ds-sha-1-removal
- Findings: after the Jan 2020 SHA-1 chosen-prefix collision ("SHA-mbles"), DNS Belgium (which **computes DS hashes itself** from DNSKEYs submitted via EPP for .be) removed SHA-1 DS records from .be in phased batches (by first letter A, A–G, all) and from the root for .be/.vlaanderen/.brussels; registrars for .vlaanderen/.brussels asked to replace SHA-1 DS and stop submitting them. No counts given.
- Ease: where the **registry** generates or controls the DS, a DS-digest migration is a registry-side batch job requiring nothing from operators — trivially easy for registrants and produces a **step in a few batches**. Where registrars submit DS, it requires every registrar.
- Relation: strong mechanism for TLD-wide DS-digest steps. Worth checking whether .se/.nu/.ch/.li/.ee/.fr compute DS registry-side (DNSKEY via EPP) vs accept DS — not determined here (not found).

### B14. ICANN Global Domains Division (Technical Services Team), letter to registrars on DNSSEC algorithm recommendations — 20 May 2026 [full text]
- URL: https://itp.cdn.icann.org/en/files/communications/registrars-dnssec-algorithm-recommendations-best-practices-20-05-2026-en.pdf
- Content: cites RFC 9904/9905/9906. Deprecated (MUST NOT for new keys/signing): RSASHA1, RSASHA1-NSEC3-SHA1, DSA, ECC-GOST, RSAMD5; **SHA-1 MUST NOT be used as DS digest**; recommended RSASHA256, ECDSAP256, ECDSAP384, Ed25519; SHA-256 the only MUST digest. "All **gTLD registry operators are contractually bound** to follow this new guidance. Therefore, your systems may require updates..." Points to OCTO-029 DNSSEC deployment guidebook for ccTLDs.
- Ease: for gTLDs, policy flows ICANN -> registry contract -> registrar systems -> customers; ccTLDs are outside this, so each ccTLD moves on its own schedule.
- Relation: explains why gTLD changes may be synchronised by contract while ccTLDs (our dataset) show **independent per-TLD timing**.

### B15. CISA, Emergency Directive 19-01 "Mitigate DNS Infrastructure Tampering" — 22 Jan 2019 [page seen via search; primary PDF https://www.cisa.gov/sites/default/files/ed-19-01%20(1).pdf]
- URL: https://www.cisa.gov/emergency-directive-19-01
- Content (from search snippets/press, not the full PDF): audit DNS records, change DNS account passwords, add MFA, monitor CT logs. **Does not itself mandate DNSSEC parameters.** No CISA directive specifically on DNSSEC algorithms/NSEC3 was found (not found).

### B16. SIDN, "DNSSEC adoption heavily dependent on incentives and active promotion" — 25 Mar 2020 [full text]
- URL: https://www.sidn.nl/en/news-and-blogs/dnssec-adoption-heavily-dependent-on-incentives-and-active-promotion
- Findings: .nl, .se, .cz, .no all >50% signed; "little happens when no such scheme is in place"; .se/.cz/.no pioneered discount schemes that inspired SIDN's (2015). In **.no the ten registrars with most signed domains held 98.4% of all signed domains**.
- Relation: extreme concentration -> each TLD's signed population is effectively governed by ~10 registrar-operators, so a feature change is a handful of discrete decisions.

### B17. SIDN, "Registrar Scorecard has a positive impact on all fronts" — 25 Jan 2021 [full text]
- URL: https://www.sidn.nl/en/news-and-blogs/registrar-scorecard-has-a-positive-impact-on-all-fronts
- Findings: Registrar Scorecard (since 2015, >EUR 1M/yr) rewards DNSSEC, DMARC+DKIM/SPF, STARTTLS+DANE, IPv6. DNSSEC 54.82% (Jan 2020) -> 55.93% (Jan 2021) — saturated; other standards grew 4–6 pts. Search snippet (SIDN page on scorecard) also states that from summer 2023 a minimum share of a registrar's .nl domains must be DNSSEC-enabled to qualify for any scorecard incentive (not opened separately).
- Relation: once a criterion is met, incentive programmes plateau; new feature changes need **new criteria** (cf. B5 NSEC3 criteria discussion).

### B18. Roland van Rijswijk-Deij (with T. Le, L. Allodi, N. Zannone), "DNSSEC Operational Practices: The Good, The Bad and The Ugly" — Nordic Domain Days, 19 Nov 2018 [slides]
- URL: https://igor.nlnetlabs.nl/downloads/presentations/20181119-ind18-rijswijk-dnssec-incentives.pdf
- Data: **OpenINTEL** daily RRSIG/DNSKEY for .com/.net/.org/.nl/.se, 2015–2017 (same data family as ours).
- Findings: .no 58%, .se 54%, .nl 53% vs .com 0.7% — "Incentives, incentives, incentives!" Incentives are "a few percent discount" so they "only pay off financially if you deploy DNSSEC for **100,000s of domains**" -> only large operators are economically motivated. Slides state "Just 14 operators responsible for over 80% of signed domains" and "Just 3 operators responsible for over 80% of signed domains" (slide layout does not let me attribute these to .nl vs .se with certainty). Uptake among large operators is **an order of magnitude higher under an incentive**. Large .nl operators: TransIP, Metaregistrar, Hostnet, Cyso, Argeweb, Openprovider, Village Media, Hosting2GO, Flexwebhosting, Internedservices, Neostrada, One.com, PCextreme, AXC; .se: **Loopia (282,604 signed .se domains)**, One.com, etc. Large operators: algorithm and key size mostly OK, but ZSKs mostly 1024-bit and **never rolled** in 18 months.
- Ease: large operators automate signing once and then leave parameters frozen; they change only when an external trigger forces it.
- Relation: the closest prior work to our method/data. Supports "a few operators move many zones at once" and that parameters are otherwise static (no drift).

### B19. Lennart Bonnevier (Internetstiftelsen), "Easier handling of records with automated DNSSEC provisioning" — 13 Oct 2021 [full text]
- URL: https://internetstiftelsen.se/dns-labs/tech/easier-handling-of-records-with-automated-dnssec-provisioning/
- Findings: .se/.nu accept CDS from Oct 2021; daily scans from **three** separated vantage points over TCP, all must agree; enabling needs 3 consecutive matching days; Registry Lock respected; status dashboard cds.registry.se. Handles enable, KSK roll, disable (RFC 8078). Motivation: ~50% of .se signed, fewer in .nu — "DNSSEC needs to be more accessible". States **.cz manages ~50,000 signed domains via CDS**.
- Relation: since Oct 2021 a .se/.nu DNS operator can do an algorithm/KSK roll without the registrar — lowers the barrier for operators in our TLDs from that date.

### B20. Jaromír Talíř (CZ.NIC), "Recent DNSSEC Automation Developments in .CZ" — ICANN72 DNSSEC & Security Workshop, 27 Oct 2021 [slides]
- URL: https://archive.icann.org/meetings/icann72/ (file "6.2 Talíř Recent DNSSEC Automation Developments in .CZ_v2.pdf")
- Findings: .cz Automated Keyset Management launched **2017**; single-site CDNSKEY scan; **7 identical daily scans** required for bootstrapping; chart shows growth of automated domains 2017–2021 (y-axis to 60,000; consistent with ~50k cited in B19). Issues: 7 days too long, users confused by notification e-mails, conflict with Registry Lock undecided. Registry's own signer moved BIND+scripts -> Knot DNS (signing 23 -> 5 min) in 6 phases.
- Ease: automation exists but bootstrapping friction (days of waiting, e-mails) and lock policies remain.

### B21. ENISA (Panagiotis Saragiotis), "The costs of DNSSEC deployment — survey results" — ccNSO meeting, ICANN 38 Brussels, 2010 (survey Jun–Sep 2009) [slides]
- URL: https://brussels38.icann.org/bitcache/ENISA%20Study%20on%20Costs%20of%20DNSSEC%20Deployment%20-%20Panagiotis%20Saragiotis,%20ENISA-vid=13215&disposition=attachment&op=download.pdf (report page: https://ccnso.icann.org/en/node/11307)
- Findings: questionnaires+interviews with registries, registrars, zone operators, resolver operators. "Big savers" invest ~EUR 27k, "big spenders" ~EUR 608k; **pure-play registrars <EUR 5k**. 83% use open source; early adopters paid for in-house development — "**Leaders pay the bill, followers can limit their investments**." HSMs rare (poor open-source HSM support), EUR 500–25k. Barriers (survey summary via search): lack of customer demand, deployment/ongoing cost, immaturity, no regulatory requirement.
- Ease by environment: cost dominated by governance/key-management process, not hardware — organisations with formal processes (registries, enterprises with HSM) pay more per change; small registrars piggy-back on open-source tooling.
- Relation: follower operators adopt a feature once tooling makes it default — another reason for operator-level steps.

### B22. Internet Society (Chip Sharp, with Dan York), "State of DNSSEC Deployment 2016" — Dec 2016 [summary page]
- URL: https://www.internetsociety.org/resources/doc/2016/state-of-dnssec-deployment-2016/
- Findings: 89% of TLDs signed but only 47% ccTLDs; SLD signing ~45% .nl, **88% .gov** (mandate), 0.5% .com. ECDSA ~5% then. Barriers: inconsistent registrar APIs, difficulty automating DS updates, uneven hosting-provider support, algorithm-migration difficulty.

### B23. ICANN OCTO (Yazid Akanho & Paul Muchene), "DNSSEC Deployment Guidebook for ccTLDs" — OCTO-029, 12 Nov 2021 [full text]
- URL: https://www.icann.org/en/system/files/files/octo-029-12nov21-en.pdf
- Content: recommends involving registrars early; registrars need interfaces to collect DS/DNSKEY; "an automated solution of publishing the DS into the parent zone is recommended instead of manual intervention"; CDS/CDNSKEY per RFC 8078; recommends algorithm 13 for new signing (alg 8 otherwise).
- Relation: grey-literature confirmation that ccTLD policy (3R vs 2R model, DS channel) is chosen per registry.

### A9. Septiadi, Lyu, Habibi Gharakheili, Sivaraman, "Assessing Resilience in Authoritative DNS Infrastructure Supporting Government Services" — ACM SIGMETRICS 2026 (arXiv 2512.13946) [full text HTML, skimmed]
- URL: https://arxiv.org/abs/2512.13946
- Findings: 7,307 government service domains in Australia, Brazil, France, Indonesia, UK, US. DNSSEC deployment "shows substantial variation between **hosting-enterprise categories**" (state-owned vs commercial vs in-house); some domains use **not-recommended algorithms**; the US shows the strongest record-dispatch resilience "driven by broader DNSSEC deployment" while **France shows the weakest due to low DNSSEC adoption**; DNSSEC limited even among technically sophisticated providers.
- Relation: in government, *who hosts* (and whether a national mandate exists — US) matters more than technical capacity. Supports per-environment differences in our .gov vs ccTLD series.

### B24. Geoff Huston, "RSA vs ECDSA for DNSSEC" — APNIC Blog, 10 Nov 2021 [full text]
- URL: https://blog.apnic.net/2021/11/10/rsa-vs-ecdsa-for-dnssec/
- Findings: validation support: 29.8% of users behind RSA-validating resolvers vs 26.8% ECDSA-P256 (3-point gap unchanged since 2018; e.g. Claro Brazil, Wind Tre Italy). ~45 TLDs on ECDSA by then; **TransIP rolling its .nl customer domains to ECDSA** (a single operator rolling its whole book).
- Ease: a residual risk (some resolvers not validating ECDSA => treated as insecure, not broken) slowed conservative operators; but large operators did roll in bulk.

### A10. CISA / OMB (US government environment) — primary documents
- OMB M-08-23 (22 Aug 2008): https://obamawhitehouse.archives.gov/sites/default/files/omb/memoranda/fy2008/m08-23.pdf — mandate .gov signed by Jan 2009, all federal SLDs by Dec 2009 (as described in Rose LISA'12, B8; PDF link found but not opened in full).
- Later: requirement continued via OMB Circular A-130 and NIST SP 800-53 rev 5 (secondary source only). NIST SP 800-81-2 deployment guide: https://nvlpubs.nist.gov/nistpubs/specialpublications/nist.sp.800-81-2.pdf (seen in search, not opened).
- Not found: any CISA directive that sets DNSSEC algorithm / NSEC3 / DS-digest parameters for .gov; any measurement study of .gov parameter migration after 2012.

### B25. SWINOG mailing list thread "DNSSEC auto-disabled by SWITCH on some .ch domains?" — 30 Apr–1 May 2023 (Franco Hug, reply by "Marcus", Daniel Stirnimann of SWITCH, Benoît Panizzon) [full text]
- URLs: https://lists.swinog.ch/hyperkitty/list/swinog@lists.swinog.ch/thread/HUMBUWW6F7WL7XPCURAW47U7F3OVXNCO/ ; https://lists.swinog.ch/hyperkitty/list/swinog@lists.swinog.ch/message/O4I4Y4HKWDPJ5X2TWKFSQPFOANTDIJUA/
- Findings: SWITCH told registrars in **Oct 2022** that DS with **digest type 1** and/or key **algorithm 5 or 7** were no longer supported and would be deleted; from **Nov 2022** new DNSSEC set-ups could not use alg 5/7, from **end of Jan 2023** they could not be used at all; the actual **deletion of such DS records happened in the last week of April 2023**, silently making affected zones (e.g. a cantonal bank's zone on alg 7) insecure. Registrar data still showed "DNSSEC enabled". End-2022 .ch: ECDSAP256SHA256 = 91.22% of signed domains, RSASHA256 8.96% (Stirnimann, citing SWITCH Registry Report 2022).
- Ease: for the laggard operators (here an enterprise/bank hoster), the registry *forced* the outcome — the zone dropped to insecure rather than being migrated. Communication went to registrars, not to DNS operators.
- Relation: **a registry-driven, dated step in .ch/.li** (DS digest 1 and alg 5/7 disappearing ~end Apr 2023) — check our .ch/.li series for this exact date. Also illustrates that "migration" may appear in our data as zones *leaving* the signed population.
- Search snippet (nic.ch, not opened as a document): signed .ch rose from 6% (2020) to 52% at end of 2025.

---

## C. Synthesis

### C1. Who finds migration easy, who finds it hard
| Environment | Who controls params | Who controls DS | Typical migration trigger | Ease |
|---|---|---|---|---|
| Registrar-as-DNS-operator (bulk hosters: TransIP, Loopia, One.com, OVH...) | operator template | same company, via EPP | registry incentive/criteria; registry enforcement; one engineering decision | **Easy per zone, all-at-once** (A1, B1, B18, B24) |
| Large managed DNS (Cloudflare etc.) with separate registrar | provider | customer at registrar (unless CDS TLD) | provider product change; CDS availability | Easy for signing params, **hard for anything touching DS** (B12, A3) |
| Self-hosted enterprise / bank / agency | in-house signer (often HSM/appliance) | staff via registrar web form/e-mail | mandate, audit, registry enforcement | **Hard**: manual rollovers, HSM vendor limits, fear of outage; often left on legacy until forced (B8, B10, B25, A4) |
| Government with central mandate+monitoring (US .gov) | mixed in-house/outsourced | dotgov registrar | mandate + DHS reporting to CIOs | Medium; works only with central monitoring (B8, A9) |
| Registry itself (TLD apex) | registry | IANA/root | ICANN alert, CVE, internal plan | Engineered, months of prep, single dated event (B4, B9, B10, B6) |
| Registry-controlled DS (.be computes DS) | — | registry | registry decision | Trivial for registrants, batch steps (B13) |

### C2. Mechanisms that produce *sudden per-TLD steps*
1. **Concentration**: ~10 operators hold 77–98% of signed zones (A1, A7, B16, B18, A8).
2. **Registry money/criteria**: incentive announcement => registrars sign whole inventories "overnight" (A1 .se quote; B1 .ch 6%→35% in 2021); criteria determine *which* features change (B7, B5).
3. **Registry enforcement**: .ch deleting alg 5/7 + SHA-1 DS (Apr 2023, B25); .be removing SHA-1 DS (2020, B13).
4. **Automation availability**: CDS in .cz (2017), .ch/.li (≤2018), .se/.nu (Oct 2021) removes registrar bottleneck for DS-touching changes (B2, B19, B20).
5. **External pressure on large operators**: CVE-2023-50868 / RFC 9276 / resolver enforcement for NSEC3 (A7), ICANN letters (B4, B14).

### C3. Gaps (not found)
- No peer-reviewed **interview/survey study** of DNS operators on *why they don't migrate parameters* (algorithm, NSEC3, DS digest). Only ENISA 2009 cost survey and Rose 2012 (.gov) are close.
- No public SWITCH criteria document showing whether NSEC3 parameters or algorithm were added to the .ch resilience criteria in 2024–2025; no Internetstiftelsen announcement of an NSEC3 push for .se/.nu SLDs found; no .ee (EIS) source found.
- No study measuring **time from RFC/CVE to change per operator** (closest: A3 algorithm life-cycle, A7 snapshot).
- No measurement of CDS **usage share** among signed zones per ccTLD beyond .cz (~50k, B19/B20) — kalfeher.com CDS analysis exists but returned HTTP 403.
- No study of .gov **parameter** migration (algorithm/NSEC3) after 2012; no CISA directive on DNSSEC parameters found.
- Whether .se/.nu/.ch/.li/.ee/.fr compute DS registry-side from DNSKEY (like .be) — not determined.
