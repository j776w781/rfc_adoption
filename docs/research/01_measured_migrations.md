# Measured DNSSEC migrations and parameter changes: literature review

Scope: academic and operator measurement studies of DNSSEC algorithm rollovers, DS digest changes,
NSEC3 parameter changes, key rollover practice, and longitudinal configuration evolution.
Question driving this: how easy is it for an operator to migrate / become "up to spec", per zone
and per environment, and how long does it take?

Verification legend: [PDF] = full text read; [ABS] = abstract/landing page or summary only;
[BLOG] = operator/lab blog post read.

---

## 1. Chung et al., "A Longitudinal, End-to-End View of the DNSSEC Ecosystem" [PDF]

- Authors: Taejoong Chung, Roland van Rijswijk-Deij, Balakrishnan Chandrasekaran, David Choffnes,
  Dave Levin, Bruce M. Maggs, Alan Mislove, Christo Wilson
- Venue: 26th USENIX Security Symposium (USENIX Security 17), Aug 2017, pp. 1307-1322. Distinguished Paper.
- URL: https://www.usenix.org/conference/usenixsecurity17/technical-sessions/presentation/chung
  (PDF: https://www.usenix.org/system/files/conference/usenixsecurity17/sec17-chung.pdf)
- Data/period: all signed second-level domains under .com/.net/.org, 21 months (Mar 2015 - Dec 2016),
  daily snapshots + 3 months hourly snapshots; plus 59,513 resolvers via Luminati.
- Key quantitative findings:
  - ~30% of signed domains have no DS record in the parent; mostly attributable to a few large hosting
    providers/registrars that sign zones but never upload DS. Spikes in the time series are caused by
    single providers bulk-signing tens of thousands of domains at once (e.g. Domain Monster signed
    >37,000 domains in Dec 2016 without DS; hyp.net added 11,026 signed domains with DS in Aug 2016).
  - 39% of domains use weak KSKs, 91.7% weak ZSKs (mostly RSA-1024); only "a small trend" toward
    stronger keys over 21 months.
  - Key sharing: four large providers sign all their customer zones with the same key (one key shared by
    >132K domains).
  - Key rollovers: >70% of domains did ZERO KSK rollovers in 21 months; ~45% did zero ZSK rollovers.
    Of domains that rolled a KSK, ~7% did an "Abrupt" rollover (risk of validation failure); for ZSKs
    only 1.5% abrupt. The authors attribute the lower ZSK error rate to ZSK rolls being unilateral,
    whereas KSK rolls require coordination with the parent (registrar).
  - 46-50% of domains that never rolled their KSK had weak keys -> keys don't get upgraded because
    rollovers don't happen.
  - Cites a report that 55% of TLDs had not rolled their KSK for 22 months.
- What makes migration hard/easy: the registrar/DS-upload channel is the bottleneck (manual DS
  submission; no TLDs then supported CDS/CDNSKEY automation). Configuration is set by the
  hosting provider, not the zone owner: changes appear as provider-wide steps.
- Relation to our data: strongly supports "sudden steps" — configuration changes are provider-level
  bulk operations. Also suggests that parameters baked into a provider's signer (key size, algorithm)
  persist until the provider changes them, regardless of RFCs.

---

## 2. Chung et al., "Understanding the Role of Registrars in DNSSEC Deployment" [PDF]

- Authors: Taejoong Chung, Roland van Rijswijk-Deij, David Choffnes, Dave Levin, Bruce M. Maggs,
  Alan Mislove, Christo Wilson
- Venue: ACM Internet Measurement Conference (IMC '17), London, Nov 2017. DOI 10.1145/3131365.3131373.
  IRTF Applied Networking Research Prize 2019.
- URL: https://ssl-research.ccs.neu.edu/paper/imc17.pdf
- Data/period: daily .com/.net/.org snapshots from Mar 2015, .nl from Feb 2016, .se (open zone file)
  ~7 months from mid-2016, to Dec 2016; plus hands-on purchase of domains at top-20 registrars and
  resellers to test DNSSEC/DS-upload procedures.
- Key quantitative findings:
  - Deployment is extremely concentrated: 26 operators cover 50% of all .com/.net/.org domains, but only
    4 cover 50% of partially-deployed and 2 cover 50% of fully-deployed DNSSEC domains. Of the 25 largest
    registrars overall and the 25 largest DNSSEC registrars, only 3 overlap.
  - Of registrars that let owners run their own DNS, 8 offered web forms for DS upload and 3 required email;
    only 2 validated the DS submitted; 2 of 3 email-based registrars didn't authenticate the email; one chat
    agent installed the DS on someone else's domain.
  - With third-party DNS operators (Cloudflare) the owner must copy the DS to the registrar: ~40% never
    complete that step.
  - CDS/CDNSKEY (RFC 7344/8078) automation essentially not supported by registries/registrars at the time.
  - Top DNSSEC registrars are disproportionately Dutch and Swedish; .nl and .se paid financial
    incentives (with compliance audits), and many registrars support DNSSEC properly for .nl/.se but not
    for other TLDs.
- Hard/easy: Easy when the registrar is also the DNS operator and signs by default (one operator flips a
  switch for its whole portfolio). Hard when owner, DNS operator and registrar are different parties
  (manual DS transfer). Incentive-driven ccTLD registries (.se, .nl) change registrar behaviour.
- Relation to our data: KSK/algorithm changes that need a new DS are gated by the same registrar
  channel. For .se/.nu (and .ch/.li) where a handful of registrar-operators hold most signed zones, a
  single operator's change produces a visible step. Also suggests registry incentive programmes as a
  candidate explanation for step-timed changes in .se/.nu/.ch/.li.

---

## 3. Müller, Hardaker, Thomas, Wessels, Chung, Toorop, van Rijswijk-Deij, "Roll, Roll, Roll your Root: A Comprehensive Analysis of the First Ever DNSSEC Root KSK Rollover" [PDF]

- Venue: ACM IMC 2019, Amsterdam. DOI 10.1145/3355369.3355570. Distinguished Paper.
- URL: https://par.nsf.gov/servlets/purl/10170347 ; bib: https://ant.isi.edu/bib/Muller_2019_RRR_3355369.3355570.html
- Data/period: 2017 (postponement) to 2019 (removal of KSK-2010); RFC 8145 trust-anchor signals at
  A/B/J root, RIPE Atlas (~35k upstream resolvers), root server query data (RSSAC002), Root Sentinel.
- Key quantitative findings:
  - The root KSK roll was planned for Oct 2017 and delayed one year after RFC 8145 telemetry showed
    many resolvers lacking the new key; the signal turned out to be heavily distorted by a single
    end-user application (a VPN client) shipping an old trust anchor.
  - After the roll: 7% of vantage points had the new DNSKEY RRset within 1 h, >50% after 16 h (faster than
    the 48 h TTL because >20% of resolvers cap TTL below 1 day), 99.5% after 48 h, stragglers 11 days later.
    Uptake came in "jumps" when big resolver operators (Cloudflare, a German ISP, Google) flushed caches.
  - Hundreds of resolvers failed validation at some point; <0.01% had problems lasting beyond the window;
    1% of Atlas probes relied solely on a bogus resolver, most fixed within ~1 h.
  - Biggest unforeseen issue: a large increase in DNSKEY queries to the root after KSK-2010 revocation,
    attributable partly to resolver software bugs. KSK-2010 signals re-rose to ~39% of signalers by
    July 2019 - trust anchors shipped with software have long-lasting effects.
- Hard/easy: RFC 5011 automated trust-anchor update worked for most, but software-shipped trust anchors,
  containerised/old resolver images and lack of telemetry made the roll hard to plan; preparation took
  years and one postponement.
- Relation to our data: the archetype of a planned, centrally-coordinated, single-step change preceded
  by long preparation. Large operators' actions produce visible discrete jumps.

---

## 4. Müller, Chung, Mislove, van Rijswijk-Deij, "Rolling With Confidence: Managing the Complexity of DNSSEC Operations" [ABS + BLOG]

- Venue: IEEE Transactions on Network and Service Management, vol. 16, no. 3, pp. 1199-1211, 2019.
  DOI 10.1109/TNSM.2019.2916176.
- URL: https://research.utwente.nl/en/publications/9c59904d-82c4-479c-b06e-781b7765a673
  Companion blog: https://www.sidnlabs.nl/a/weblog/keep-m-rolling-monitoring-ses-dnssec-algorithm-rollover
- Data/period: the .se algorithm rollover RSASHA1 (alg 5) -> RSASHA256 (alg 8), Dec 2017; monitored from
  >46,000 vantage points in >12,000 ASes (RIPE Atlas + Luminati).
- Key findings: .se had used RSA/SHA-1 since 2005. DS swap in the root on 14 Dec 2017; ~10 minutes to
  reach all root servers; 99% of resolvers had the new DS within 24 h, max 48 h. No increase in failing
  resolvers at any stage. Main risk is cache timing (a resolver holding a signature from the old key but
  not the key). The paper contributes a monitoring methodology + open-source tooling for operators so
  each rollover step can be advanced only when caches have converged.
- Hard/easy: For a TLD, an algorithm roll is a multi-stage, multi-week operation whose safety depends on
  TTL-based waiting and monitoring; the authors note .nl previously broke validation by withdrawing a key
  too early. Operators lacked visibility - hence the tool.
- Relation to our data: directly about .se. An algorithm roll for a TLD is a deliberate, scheduled,
  one-off project (not drift). The same multi-stage complexity applies to every child zone changing
  algorithm, which explains why such changes are batched by operators.

---

## 5. Müller, Toorop, Chung, Jansen, van Rijswijk-Deij, "The Reality of Algorithm Agility: Studying the DNSSEC Algorithm Life-Cycle" [SLIDES + ABS]

- Venue: ACM IMC 2020 (DOI 10.1145/3419394.3423638). Presented also at ICANN69 DNSSEC & Security Workshop, 21 Oct 2020.
- URL (slides read): https://69.schedule.icann.org/files/content=t_attachment,f_%22Moritz%20Mueller_slide_deck_icann_69_final.pdf%22/Moritz%20Mueller_slide_deck_icann_69_final.pdf
  (Full paper PDF not retrievable from my environment; findings below from the slides and abstract-level summaries.)
- Data/period: .com/.net/.org/.nl/.se zone data ~2012-2020; resolver measurements (RIPE Atlas);
  registry and registrar support survey; library/OS/DNS-software support timelines.
- Key findings:
  - "Standardization, support and widespread deployment takes a decade."
  - Ed25519: ~2.5 years after RFC until library + OS (Ubuntu 18.04/OpenSSL) support made it deployable.
  - ECDSA P-256: >4.5 years from standardisation until the first 100k signed domains; adoption driven by
    single big operators (Cloudflare as driver) and by registry financial incentives (.nl support for
    ECDSA in its incentive scheme).
  - Deprecation of RSASHA1-NSEC3-SHA1 (alg 7) at domains: attacks (SHAttered 2017, SHA-1 chosen-prefix
    work) had only minor impact; "RFC recommendations have some impact" (RFC 8624, 2019).
  - Resolvers: RFC recommendations speed up validator-side deprecation; deployment driven by large
    resolver operators.
  - "DNSSEC is rarely the problem, but lack of support in software and in the registration channel,
    and the complexity of algorithm rollovers" are the barriers. The root has not rolled its algorithm.
- Relation to our data: closest prior work to our question. Their "steps driven by a few large
  operators/incentives" matches our observation of TLD-wise steps (.ch/.li ECDSA in 2021). Their finding
  that RFCs have "some" but delayed impact on deprecation is consistent with the 3-4 year SHA-1 DS lag.

---

## 6. Osterweil, Fotouhi Tehrani, Schmidt, Wählisch, "From the Beginning: Key Transitions in the First 15 Years of DNSSEC" [PDF]

- Venue: IEEE Transactions on Network and Service Management, vol. 19, no. 4, pp. 5265-5283, Dec 2022.
  DOI 10.1109/TNSM.2022.3195406. arXiv: https://arxiv.org/abs/2109.08783
- Data/period: SecSpider corpus, 1 Oct 2005 - 31 Aug 2020; 30.8 billion measurements of 9.5M
  DNSSEC-enabled zones, 35.9M distinct DNSKEYs, ~18-19 million key transitions.
- Key findings:
  - Large gap between RFC-prescribed rollover procedures (RFC 6781 Pre-Publish / Double-Signature /
    Double-DS; RFC 5011) and practice: from 2007-2020 (except 2009) the majority of ZSK transitions
    conformed to neither prescribed scheme; many KSK transitions are also "noncompliant".
  - Noncompliant != broken: e.g. root and .com perform transitions that are neither Pre-Publish nor
    Double-Signature yet remain verifiable at all times. Authors argue some noncompliant transitions are
    operationally needed and that standards may not reflect practice.
  - Error rates spiked when many new zones were deploying DNSSEC (2007, 2012), interpreted as
    operators learning; behaviour trend over 15 years is from Multi-Signature towards clean Cutover.
  - Contradicts Chung et al. 2017 on Double-DS: they find 17,126 .com zones doing Double-DS in the same window.
  - Notes tool automation is more comprehensive for ZSK than KSK transitions because KSKs need parent coordination.
  - Explicitly excludes algorithm rollovers (cites Müller et al. for those).
- Relation to our data: "how to be up to spec" is itself ambiguous for rollovers - spec compliance is
  low even when operations are safe. Supports measuring outcomes (validity) rather than procedure.

---

## 7. Daniluk, Nosyk, Duda, Korczyński, "Zeros Are Heroes: NSEC3 Parameter Settings in the Wild" [ABS + BLOG]

- Venue: ACM Internet Measurement Conference (IMC 2024), Madrid, Nov 2024.
- URLs: https://hal.inrae.fr/LIG_SRCPR_DRAKKAR/hal-04694771v1 ;
  summary: https://labs.ripe.net/author/cordian-daniluk/zeros-are-heroes-nsec3-parameter-settings-in-the-wild/
- Data/period: single large snapshot (2024): 302M registered domains in 1,449 TLDs; 26.6M signed,
  15.5M NSEC3; 1.9M open + 2.5K closed resolvers (114K validating).
- Key findings:
  - 87.8% of NSEC3 domains do not follow RFC 9276 (published Aug 2022) ~2 years later.
  - Only 12.2% use 0 extra iterations; only 8.6% use no salt; most use <=25 iterations, a dozen use 500.
  - 6.4% set opt-out improperly.
  - Top 10 nameserver operators serve >=77.7% of NSEC3-enabled domains -> compliance is a handful of
    operators' decision.
  - Resolvers: 78.3% of validating resolvers enforce RFC 9276-style iteration limits; 59.9% downgrade to
    insecure, 18.4% return SERVFAIL above thresholds (i.e. non-compliant zones risk unreachability);
    <18% emit EDE 27.
- Hard/easy: technically trivial (change NSEC3PARAM + re-sign), but it's set once by the operator's
  signer default and nobody revisits it; concentrated among few operators.
- Relation to our data: matches our ">90% with extra iterations two years after RFC 9276". Their
  concentration figure explains why the later drop is abrupt: when one of a few operators switches, a
  large share of a TLD switches.

---

## 8. SIDN, "Updating NSEC3 parameters prevents problems with validating resolvers" (registry advisory, not academic) [BLOG]

- Date: 7 Jan 2025. URL: https://sidn.nl/en/news-and-blogs/updating-nsec3-parameters-prevents-problems-with-validating-resolvers
- Finding: 46% of signed .nl NSEC3 domains used >=1 extra iteration (3 per 1,000 used 100). SIDN asked
  registrars/DNS operators to set iterations 0 and salt '-', and announced it may adapt its DNSSEC
  incentive scheme to require compliant settings.
- Relation to our data: concrete example of the registry lever (outreach + incentive scheme) that
  produces TLD-specific, abrupt transitions in late 2024-2025 - the same timing as our observed drops.
  Worth checking whether Internetstiftelsen (.se/.nu) and SWITCH (.ch/.li) ran similar campaigns
  (not checked in academic literature; not found here).

---

## 9. Ashiq, Hureau, Deccio, Chung, "Decoding DNSSEC Errors at Scale: An Automated DNSSEC Error Resolution Framework using Insights from DNSViz Logs" [ABS]

- Venue: ACM IMC 2025 (VTechWorks record lists ACM, 2025); also presented at DNS-OARC 45 (Stockholm,
  7 Oct 2025) as "From Diagnosis to Repair: A Large-Scale Study of DNSSEC Misconfigurations and an
  Automated Error Resolution Framework".
- URLs: https://vtechworks.lib.vt.edu/items/2706f3d9-5b27-4b8e-a903-f0fce9bd1715 ;
  https://indico.dns-oarc.net/event/55/contributions/1184/
- Data/period: 1.1M (OARC talk: 1.4M) DNSViz diagnostic snapshots, 319K SLDs and subdomains, 2020-2024.
- Key findings: NSEC3 misconfigurations (incl. nonzero iteration counts flagged as errors), delegation
  failures (DS/DNSKEY mismatch) and missing/expired signatures account for >70% of bogus states; 18% of
  such domains remain broken. DFixer auto-generates BIND command sequences that fixed 99.99% of
  replicated bogus zones.
- Relation to our data: shows the dominant failure modes are exactly the parameters we track (NSEC3,
  DS/KSK consistency). Sample is biased (people using DNSViz are debugging).

---

## 10. Schacher (SWITCH), "Support for and adoption of CDS in .CH and .LI" (registry talk, ICANN68, 22 Jun 2020) [SLIDES]

- URL: https://68.schedule.icann.org/files/content=t_attachment,f_%22Schacher%2020200622-icann-cds-implementation-adoption-chli%20(1).pdf%22/Schacher%2020200622-icann-cds-implementation-adoption-chli%20(1).pdf
- Findings: .ch/.li registry scans CDS for all ~2.3M domains daily (~6 h) and activates DS changes after a
  3-day hold. Domains publishing CDS grew 650 (2018) -> 13,000 (2020); 12,000 domains bootstrapped via CDS,
  "most of these from a small amount of hosting companies publishing CDS for all their domains"; 75
  domains did key rollovers via CDS; 27 removed DS via CDS DELETE. Open items in 2020: SHAmbles
  mitigation needing "coordination with hosting providers running old signers"; algorithms 15/16
  supported over EPP but not by all components of the CDS chain.
- Relation to our data: in .ch/.li, the parent-side automation that removes the registrar bottleneck for
  KSK/algorithm changes was live from ~2019. Combined with "a small amount of hosting companies" doing
  everything, this is a plausible enabler of the 2021 step-wise ECDSA migration we see in .ch/.li
  (hypothesis; not shown by the source).

---

## 11. van Beijnum (Univ. Twente BSc research project), "The State of DNSSEC Automated Provisioning" (ICANN71, 14 Jun 2021) [SLIDES]

- URL: https://71.schedule.icann.org/files/content=t_attachment,f_%223.3%20Beijnum%20State%20of%20DNSSEC%20Provisioning%20ao%202021-06-11.pdf%22/3.3%20Beijnum%20State%20of%20DNSSEC%20Provisioning%20ao%202021-06-11.pdf
- Data: OpenINTEL .ch (~2.1M domains) and Alexa 1M, 2021.
- Findings: .ch ~7.2% DNSSEC, ~0.75% with CDS. CDS-publishing nameservers are almost all Swiss hosters;
  PowerDNS runs on 67% of domains with CDS. Among .ch domains with CDS: ~95% ECDSAP256SHA256, ~2% RSASHA256,
  1.7% RSASHA1-NSEC3-SHA1; CDS digests 53.6% SHA-256, 32.1% SHA-384, 13.2% SHA-1. .se/.nu CDS support listed
  as "planned" (2021); barriers at TLDs: "lack of demand, priority and resources".
- Relation to our data: uses the same OpenINTEL source we use; suggests software (PowerDNS) + Swiss
  hosters as the unit of change for .ch.

---

## 12. van Rijswijk-Deij, Jonker, Sperotto, "On the Adoption of the Elliptic Curve Digital Signature Algorithm (ECDSA) in DNSSEC" [PDF]

- Venue: 12th International Conference on Network and Service Management (CNSM 2016), IFIP.
- URL: https://dl.ifip.org/db/conf/cnsm/cnsm2016/1570287767.pdf ;
  https://research.utwente.nl/en/publications/on-the-adoption-of-the-elliptic-curve-digital-signature-algorithm/
- Data/period: OpenINTEL, .com/.net/.org ~18 months (2015-2016), .nl Mar-Aug 2016, one-day .gov snapshot.
- Key findings:
  - ECDSA P-256 essentially zero until Cloudflare launched DNSSEC (10 Nov 2015); 2.3% of signed .com used
    ECDSA by end of data; almost all non-Cloudflare ECDSA in .com came from one company.
  - ~39% (.com/.net) to ~42% (.org) of ECDSA-signed domains had no DS (partial deployment) - because
    the registrant-registrar-registry channel did not carry the DS or did not accept algorithm 13.
  - .nl enabled ECDSA DS on 1 Mar 2016; non-Cloudflare ECDSA appeared in two step jumps (16 Jun and
    18 Aug 2016) from two hosting companies, coinciding with PowerDNS 4.0 changing its default signing
    algorithm to ECDSA P-256. Of 192 Cloudflare-ECDSA .nl domains signed before .nl accepted alg 13, only 37
    obtained a DS months later (registrants "simply forgot").
  - .gov: 88.9% signed, ZERO domains on ECDSA despite NIST guidance recommending a switch by 2015.
  - Authors predict RSA -> ECDSA rollovers for existing zones will be "hard and potentially costly",
    likely manual, because only one recent implementation supported automated algorithm rollovers;
    especially for .nl's >2.5M RSA-signed domains ("law of the handicap of a head start").
- Hard/easy: new zones pick up whatever the signer default is (easy, step-like); existing zones need
  a double-signed algorithm rollover plus DS change via registrar (hard). Registry acceptance of the
  algorithm is a hard prerequisite.
- Relation to our data: very direct. Step changes tied to (a) a big operator launching/switching, (b)
  a software default change being picked up by a hoster, (c) registry policy dates. .gov zero ECDSA
  in 2016 is a baseline for our .gov series.

---

## 13. Wander, "Measurement Survey of Server-Side DNSSEC Adoption" [PDF]

- Venue: Network Traffic Measurement and Analysis Conference (TMA 2017).
- URL: https://dl.ifip.org/db/conf/tma/tma2017/tma2017_paper58.pdf
- Data/period: probing all TLDs for DNSSEC parameters Apr 2013 - Jan 2017; zone enumeration of all
  TLDs (Jan 2017) -> 6.4M signed SLDs.
- Key findings:
  - TLD key practice: 88% of long-signed TLDs rolled the ZSK every 30-120 days, but only 55% rolled
    their KSK even once in ~4 years; among newer TLDs 34% rolled the KSK at least once; 6 old TLDs never
    replaced a 1024-bit ZSK. Bulk of TLDs used 2048-bit KSK / 1024-bit ZSK and "this did not change"
    over the period.
  - Signed SLDs concentrate in nl, se, cz, com because of registry incentives: SIDN 8% fee discount
    for 2 years; IIS (.se) discount on signed domains subsidised by the Swedish government; CZ.NIC
    marketing support. A registrar that adapts for one TLD then extends to others cheaply.
  - 512-bit keys still common; ECDSA ~8% of signed SLDs after two years; 0.45% fail validation.
  - Reports NSEC3 iteration counts per top TLD (Table III).
- Relation to our data: shows TLD-level parameters are sticky (ZSK size unchanged over 4 years) and
  that registry incentives explain where deployment sits. Supports explaining .se/.nu steps via
  registry policy rather than software.

---

## 14. SIDN / SIDN Labs, .nl TLD algorithm rollover 8 -> 13 (July 2023) and algorithm-adoption blogs [BLOG]

- "Looking back at .nl's algorithm rollover" (29 Aug 2023): https://www.sidn.nl/en/news-and-blogs/looking-back-at-nls-algorithm-rollover
- Talk: "KSK algorithm rollover for .nl", DNS-OARC 42 (Feb 2024): https://indico.dns-oarc.net/event/48/contributions/1044/ ; FOSDEM 2024 "Algo-rollover for .nl".
- Müller, Jansen, Toorop, Chung, van Rijswijk-Deij, "DNSSEC: The long and bumpy road of algorithm deployment"
  (SIDN Labs blog, 1 Dec 2020, companion to the IMC 2020 paper): https://www.sidnlabs.nl/en/news-and-blogs/dnssec-the-long-and-bumpy-road-of-algorithm-deployment
- Müller, "Increasing use of algorithm 13 for DNSSEC signing" (25 Jun 2019): https://www.sidnlabs.nl/en/news-and-blogs/increasing-use-of-algorithm-13-for-dnssec-signing
- Findings:
  - .nl (TLD itself) rolled RSA/SHA-256 -> ECDSA P-256 in July 2023 after a "very cautious" long preparation
    with dry runs (shortened OpenDNSSEC timings, dummy root). New keys in resolver caches within 2 h;
    some resolvers slow to pick up the new root DS; slow zone propagation when removing RSA keys gave
    transient validation warnings; an OpenDNSSEC bug was found and fixed (2.1.13). Zone size 4.5 GB ->
    6.4 GB during (double-signed) -> 3.7 GB after.
  - Algorithm-13 share among signed .nl SLDs: ~3.5% (mid-2018) -> ~7% (mid-2019); 32% of these were
    algorithm rollovers of existing domains, 68% newly signed domains.
  - "The big drivers were large DNS operators that started signing all their domain names with
    ECDSAP256, resulting in jumps in adoption"; ECDSA took >4.5 years after standardisation to reach
    100k domains; CDS/CDNSKEY under-used as an enabler of rollovers.
- Relation to our data: confirms that (i) new zones adopt new defaults far faster than existing zones
  roll, and (ii) jumps = operators. A careful TLD-level algorithm roll is a months-long project.

---

## 15. RIPE NCC algorithm rollovers of its zones (incl. reverse DNS) [BLOG + mailing list]

- Buddhdev & Ortiz De Urbina Cazenave, "DNSSEC Algorithm Roll-over", RIPE Labs, 6 Nov 2015:
  https://labs.ripe.net/author/anandb/dnssec-algorithm-roll-over/
- Buddhdev, "Algorithm Upgrade for RIPE NCC DNS Zones", dns-wg, 26 Nov 2015:
  https://lists.ripe.net/pipermail/dns-wg/2015-November/003172.html
- "DNSSEC algorithm roll-over of all RIPE NCC zones", dns-wg, June 2021:
  https://lists.ripe.net/pipermail/dns-wg/2021-June/003836.html
- Findings: 2015 roll of all RIPE NCC zones RSASHA1 -> RSASHA256 starting 30 Nov 2015, in batches starting
  with RIPE Meeting reverse zones. In testing, strict validators (Unbound, Verisign) failed when the old
  ZSK was withdrawn before the KSK/DS roll completed (they require every algorithm in the DS set to sign
  all RRsets); fix required an undocumented signer option; lesson "KSK and ZSK should be rolled at the
  same time" and the old ZSK kept until the DS update is done. 15 Jun 2021: second roll of all zones to
  ECDSAP256SHA256 (Knot DNS, conservative RFC 6781 s4.1.4 method), no incidents observed.
- Relation to our data: our RIR reverse-DNS series should show RIPE NCC's own zones stepping
  alg 5 -> 8 (late 2015/2016) and 8 -> 13 (mid-2021). Shows that even a well-resourced operator in
  2015 hit signer limitations (algorithm rollovers poorly supported by signer software then).

---

## 16. ICANN, Root Zone DNSSEC Algorithm Rollover Study - Final Report (23 May 2024) [ABS]

- URL: https://www.icann.org/en/announcements/details/root-zone-dnssec-algorithm-rollover-study-issues-final-report-23-05-2024-en ;
  https://www.iana.org/news/2024/algorithm-rollover-final-report
- Design-team report with recommendations on algorithm choice and procedure for a future root algorithm
  roll; not expected to affect the ongoing KSK roll; ICANN aims for a KSK roll every three years, next key
  generation ~2027. (Root still RSA/SHA-256 - no algorithm roll yet.)
- Relation: the root's multi-year deliberation is the extreme case of "how long does an algorithm migration take".

---

## 17. Registry-driven parameter clean-ups (not academic; examples of the registry lever) [BLOG/LIST]

- DNS Belgium, "DS SHA-1 removal": https://dnsbelgium.be/en/ds-sha-1-removal - after SHAmbles, in 2020
  DNS Belgium itself removed SHA-1 DS records from the .be zone in phases (names starting A, then A-G,
  then all), and told registrars to submit SHA-256 for .vlaanderen/.brussels.
- Wisser (Internetstiftelsen), ".NU NSEC3 to NSEC roll over", dns-operations, 11 Nov 2020:
  https://lists.dns-oarc.net/pipermail/dns-operations/2020-November/020686.html - .nu TLD switched NSEC3 ->
  NSEC in under an hour after years of intent (since the 2013 takeover / 2017 zone-file publication),
  after RIPE Atlas testing.
- ICANN GDD letter to registrars, "DNSSEC algorithm recommendations/best practices" (May 2026):
  https://itp.cdn.icann.org/en/files/communications/registrars-dnssec-algorithm-recommendations-best-practices-20-05-2026-en.pdf -
  cites RFC 9904/9905/9906; RSASHA1/alg 7/DSA/GOST/RSAMD5 MUST NOT be used for new keys; SHA-1 MUST NOT
  be used for DS; gTLD registries contractually bound, so registrar systems may need updates.
- Relation to our data: the DS digest is ultimately in the registry's zone; a registry can convert
  in one sweep (Belgium) or wait for registrars/operators (slow tail). Phase-wise registry action
  produces step changes. Worth checking whether .se/.nu/.ch/.li/.fr/.ee did similar sweeps.

---

## 18. TLD rollover incidents (operator reports) [BLOG + secondary]

- DENIC, "Final Report: DNS Outage of 5 May 2026": https://blog.denic.de/en/final-report-dns-outage-of-5-may-2026/
  - Routine ZSK rollover during deployment of a 3rd-generation signer; in-house rollover agent created a
    separate key pair per HSM (3 HSMs) so only ~1/3 of signatures validated; ~3 h outage of .de for
    validating resolvers; test environment had one HSM; validation monitoring alerted but notifications
    were not processed. Further ZSK rollovers suspended pending fixes.
- Secondary list of incidents (.nz May 2023 ~13 h after DS TTL change broke rollover timing; .ru 30 Jan
  2024 key-generation software problem): Shahzaib, "The Case for Longitudinal DNSSEC Data", CircleID,
  22 Sep 2026: https://circleid.com/posts/the-case-for-longitudinal-dnssec-data (primary reports not opened).
- Relation: even routine, automated rollovers at well-resourced TLDs fail when the signing platform
  changes - one reason operators batch changes into rare, planned migrations rather than continuous drift.

---

## 19. Lewis (ICANN OCTO), "TLD Choice of DNSSEC Security Algorithms" (ICANN72 ccNSO TechDay, 25 Oct 2021) [SLIDES]

- URL: https://72.schedule.icann.org/files/content=t_attachment,f_%226.%20TLD%20Choice%20of%20DNSSEC%20Security%20Algorithms.pdf%22/6.%20TLD%20Choice%20of%20DNSSEC%20Security%20Algorithms.pdf
- Findings (TLD-level algorithm use over time, all TLDs, gTLD vs ccTLD by ICANN region):
  - Algorithm choice is often "the tool's default"; an algorithm roll is "possible-but-not-trivial"
    (cost: period of large responses, disruption risk).
  - Algorithm series show "spiky peaks": sharp rise of new, sharp fall of old. "The magnitude of the rise
    and fall is determined by how many TLDs are operated by the same back-end platform. Operators like
    consistency across their work, so they will often change many at a time (after testing a few)."
  - Worked example (an IDN ccTLD): new algorithm appears mid-March, both active late-March to
    late-April, old removed by late-May - i.e. ~2-2.5 months per zone roll.
- Relation to our data: the cleanest statement of our "steps, not drift" observation from another
  dataset: steps are back-end platforms rolling portfolios after a pilot.

---

## 20. Heftrig, Shulman, Waidner, "Poster: The Unintended Consequences of Algorithm Agility in DNSSEC" [ABS]

- Venue: ACM CCS 2022, pp. 3363-3365. arXiv: https://arxiv.org/abs/2205.10608
- Finding: resolvers that see unsupported/new algorithms listed in signed responses may skip validation,
  enabling downgrade; 45% of resolvers used by web clients vulnerable.
- Relation: one of the risks operators weigh when migrating algorithm (validator support heterogeneity);
  marginal relevance to migration duration.

---

# Synthesis

## What makes migration easy or hard (per zone / environment)

| Change | Who must act | Needs parent/DS change? | Evidence of difficulty |
|---|---|---|---|
| ZSK roll (same alg) | DNS operator only | No | Mostly automated; 1.5% abrupt (Chung 2017); TLDs every 30-120 d (Wander 2017) |
| KSK roll (same alg) | DNS operator + registrar/registry | Yes (DS) | >70% of SLDs never rolled in 21 mo; 7% abrupt (Chung 2017); 55% of old TLDs rolled KSK once in 4 yr (Wander 2017) |
| Algorithm roll | DNS operator (signer must support double-alg) + registrar/registry accepting new alg | Yes | Multi-week staged process; strict validators break if ZSK/KSK not coordinated (RIPE NCC 2015); TLD rolls take ~2-3 months each and years of preparation (.se 2017, .nl 2023, root still pending) |
| DS digest SHA-1 -> SHA-256 | Whoever submits DS (owner/registrar/CDS) or registry itself | Is the parent change | Registry can sweep (DNS Belgium 2020) or wait for registrars; no academic longitudinal study found |
| NSEC3 params -> 0 iter / no salt | DNS operator only | No | Trivial (NSEC3PARAM + resign), yet 87.8% non-compliant 2 yrs after RFC 9276 (Daniluk 2024); top-10 operators hold >=77.7% |

Environment factors repeatedly found to matter:
1. **Who the operator is.** Large hosters/registrar-operators sign portfolios with one config; changes are
   portfolio-wide steps (Chung 2017; van Rijswijk-Deij 2016; Lewis 2021; Müller 2020).
2. **Signer software defaults** propagate when an operator upgrades/re-provisions, mostly to newly signed
   zones (PowerDNS 4.0 ECDSA default -> Dutch hosters' steps in 2016).
3. **The registration channel (RRR)** gates anything touching DS: manual web forms/email, no validation,
   ~40% of Cloudflare users never uploaded DS (Chung IMC 2017); registry support for new algorithms is a
   prerequisite (.nl alg 13 only from Mar 2016). CDS/CDNSKEY (.ch/.li from ~2019, .cz) removes this.
4. **Registry incentives/policy** (.nl, .se, .cz discounts; SIDN 2025 NSEC3 incentive change; DNS
   Belgium SHA-1 sweep) set timing for whole TLDs.
5. **Validator heterogeneity** forces conservative, slow procedures for algorithm rolls (RIPE NCC 2015;
   Heftrig 2022) and turns non-compliant NSEC3 into an outage risk (18.4% SERVFAIL, Daniluk 2024).

## How long it takes (measured)
- Standard -> widespread deployment of a new algorithm: ~a decade (Müller IMC 2020); ECDSA >4.5 yr to 100k domains.
- Library/OS readiness for a new algorithm: ~2.5 yr (Ed25519).
- A single careful TLD algorithm roll: weeks-months of execution (.se Dec 2017; .nl Jul 2023; IDN ccTLD
  ~2.5 months), after months-years of preparation; root KSK roll: years incl. 1-year postponement.
- Propagation once a change is published: hours to 2 days (99% of resolvers within 24 h for .se DS;
  root DNSKEY 99.5% in 48 h).
- Recommendation -> majority compliance for a trivial operator-only parameter (NSEC3): >2 years and
  counting as of 2024 (Daniluk 2024) - consistent with our late 2024-2025 drop.

## Gaps (not found in the literature)
- No longitudinal per-zone study of **DS digest-type migration (SHA-1 -> SHA-256)** after RFC 8624; only
  registry anecdotes (DNS Belgium) and 2012 TLD counts.
- No longitudinal study of **NSEC3 parameter change over time** after RFC 9276 - Daniluk et al. is a
  single snapshot. The timing/causes of the late-2024/2025 drops (registry campaigns? signer defaults?
  CVE-2023-50868 / KeyTrap patches in Feb 2024?) are unstudied.
- No measurement of **per-zone time-to-migrate** (time from operator-capable to zone-migrated), nor of
  migrations of **already-signed** zones vs newly-signed zones, except the .nl 32%/68% split (2019).
- No study links **CVE patch releases** (resolver/signer) to authoritative configuration changes.
- Little on **.ch/.li, .fr, .ee, .gov and RIR reverse DNS** specifically; nothing explaining the 2021
  .ch/.li ECDSA steps (CDS automation since 2019 is a plausible enabler; operator identity unknown).
- No systematic data on **failure rates during algorithm/digest migrations** for SLDs (only TLD case
  studies and DNSViz-biased samples).
