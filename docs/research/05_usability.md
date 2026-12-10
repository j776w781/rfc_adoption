# How easy is DNSSEC for the people who run it? Existing usability research

Written 2026-10-06. Scope: research that studies how easy or hard DNSSEC is for operators to deploy and
maintain: user/lab studies, interviews, surveys, tool evaluations, measurement studies of
human/operational errors framed as usability, analogous usable-security studies, and "one-click"
provider interventions. Complements `00_synthesis.md` and does not repeat the sources in `01`-`04`
(Chung IMC 2017 registrars, Cloudflare 2018 CDS blog, ENISA 2009 cost survey are cited there).

Verification markers: **[full text]** = I read the relevant sections of the PDF; **[abstract]** =
abstract / landing page only; **[slides/blog]**; **(analogous)** = not about DNSSEC itself but a
neighbouring technology, included because it is directly comparable.

---

## A. Direct evidence about DNSSEC operators

### A1. Ashiq, Hureau, Deccio, Chung, "Decoding DNSSEC Errors at Scale: An Automated DNSSEC Error Resolution Framework using Insights from DNSViz Logs" -- ACM IMC 2025 [full text via dissertation chapter 8-9]
- URLs: https://vtechworks.lib.vt.edu/items/2706f3d9-5b27-4b8e-a903-f0fce9bd1715 (paper record);
  full text read in M. I. Ashiq Khan, PhD dissertation "Improving Internet Security through Empirical
  and Qualitative Studies of Email and DNS Ecosystem", Virginia Tech, Nov 2025, chapters 8-9,
  https://vtechworks.lib.vt.edu/server/api/core/bitstreams/52bf5629-a366-48d9-ae04-3a8c7ad7c59c/content .
  Also presented at DNS-OARC 45 (Stockholm, 7 Oct 2025), "From Diagnosis to Repair: A Large-Scale Study
  of DNSSEC Misconfigurations and an Automated Error Resolution Framework",
  https://indico.dns-oarc.net/event/55/contributions/1184/ [abstract].
- Method: measurement of **operator debugging behaviour** -- the complete DNSViz history (from
  DNS-OARC), 1.1M user-initiated snapshots, March 2020 - Sept 2024, 319,277 second-level-and-below
  domains (84,962 with >= 2 snapshots). Plus a tool (DFixer) that turns DNSViz error codes into root
  causes and BIND commands. Not a user study: no participants, intent is inferred.
- Key findings relevant to ease of use:
  - 25.6% of SLD+ domains (39.7% of snapshots) had at least one DNSSEC error. Most common: NSEC3
    nonzero iterations (19.7% of domains), missing KSK for the DS algorithm (7.9%), missing signature
    (5.7%), missing non-existence proof (5.6%), inconsistent DNSKEY across servers (2%), expired
    signature (1.4%).
  - Of domains that went from valid to bogus (4,064 transitions): **45.2% coincided with a key
    rollover, 30.3% with an algorithm rollover, 6.7% with an NS (operator) change**. Rollovers and
    operator moves together account for ~81% of breakages.
  - DNSViz is used as a debugging aid: 67% of domains first seen bogus later reached valid; 62% of
    first-seen-unsigned domains later signed.
  - Repair speed: bogus -> valid median **0.7 h** between snapshots; valid -> bogus median 238.6 h.
    DS/DNSKEY mismatches fixed within 2-3 days in 80% of cases; inconsistent DNSKEY sets ~4 days;
    expired/invalid signatures ~10 days ("surprising, since re-signing can be automated"); non-fatal
    issues persist: Original-TTL mismatch ~60 days, NSEC3 nonzero iterations ~250 days (80th pct).
  - **18% of domains once bogus stayed bogus; 36.5% of domains that turned DNSSEC off never
    re-enabled it; 610 domains went valid -> bogus -> permanently unsigned.** The authors read this
    as "usability challenges" and "the tendency for domains to abandon signing when errors become
    unmanageable" (they cannot confirm intent).
  - Motivating claim: DNSViz flags dozens of messages but does not isolate the root cause or give a
    remediation path; "many resort to turning off DNSSEC rather than face repeated breakages".
  - DFixer fixes 99.99% of 296K replicated erroneous zones in a sandbox; they also note naive LLM
    suggestions miss error dependencies.
- Limitation: self-selected sample (people who ran DNSViz), so it over-represents operators who were
  already debugging.
- Relevance (`01` section 9 lists this paper from its abstract only; figures here are from the full text): the closest thing to a large-scale study of *how operators struggle and fix* DNSSEC.
  Also independent confirmation that nonzero NSEC3 iterations is the most frequent "error" and the
  slowest to be fixed (ties in with our NSEC3 timeline).

### A2. Lee, Ashiq, Müller, van Rijswijk-Deij, Kwon, Chung, "Under the Hood of DANE Mismanagement in SMTP" -- USENIX Security 2022 [full text]
- URL: https://www.usenix.org/conference/usenixsecurity22/presentation/lee ;
  PDF https://usenix.org/system/files/sec22-lee.pdf
- Method: 20-month longitudinal measurement of TLSA/DNSSEC for SMTP servers + **survey of 39 email
  operators** (early 2021, recruited via .nl and .se registries' registrars and NANOG, DENOG, NLNOG;
  10 hosting providers managing >1,000 domains). Survey answers cross-checked against their scan data.
- Key DNSSEC/usability findings:
  - **DNSSEC is the dominant cause of DANE failure**: 89% / 95.7% of invalid TLSA records (self-managed
    cases) were invalid because of DNSSEC; 99% of those with DNSSEC problems lacked a DS record.
    Conclusion: 92% of mismanagement due to "unsuccessful deployment of DNSSEC".
  - Of 24 DANE-deploying respondents (all run DNSSEC): **12 reported DNSSEC management problems,
    mostly RRSIG-related such as expired signatures**. Of the 12 who said "never had a problem", one
    was observed with wrong RRSIGs for 14 hours -> self-reports understate errors.
  - 19/24 said they never had DANE misconfigurations; of the 10 whose MX could be matched, 3 had
    observed misconfigurations. 4 of 11 who did rollovers update TLSA and certificate simultaneously
    (a known-wrong procedure). 90% of observed SMTP servers mishandled TLSA rollovers.
  - Of 11 non-adopters who gave a reason, **5 cited operational complexity**.
- Label: partly analogous (DANE), but contains a direct operator-reported DNSSEC result.

### A3. Pablo Rodríguez, "Perceptions of IT Decision-makers on the use of DNSSEC" -- doctoral study, 2020 (ProQuest); summary on LACTLD [abstract/summary]
- URL: https://lactld.org/en/perceptions-of-it-decision-makers-on-the-use-of-dnssec/ ; full text
  https://search.proquest.com/docview/2446984935 (not opened)
- Method: qualitative exploratory case study, **semi-structured interviews with 24 ccTLD IT
  decision-makers** (12 DNSSEC adopters, 12 non-adopters) out of 47 Latin American and Caribbean ccTLDs.
- Findings (summary page): need for "dedicated personnel with a high-level skill set to implement it
  and maintain it is a disadvantage"; "lack of technical infrastructure and trained personnel" and
  "lack of budget" impede implementation; reputation and regional bodies (LACTLD, LACNIC, ICANN, IETF)
  drive adoption.
- Relevance: one of very few interview studies of DNSSEC operators -- but of *registries*, not
  ordinary zone operators, and no task-level usability measures.

### A4. van Adrichem, Blenn, Reyes Lúa, Wang, Wasif, Fatturrahman, Kuipers, "A measurement study of DNSSEC misconfigurations" -- Security Informatics 4:8, 2015 [full text]
- URL: https://security-informatics.springeropen.com/articles/10.1186/s13388-015-0023-y ;
  PDF https://fernandokuipers.nl/papers/DNSSECmisconfig.pdf
- Method: active measurement of domains in .bg, .br, .co, .com, .nl, .se; categorises misconfigurations.
- Findings: >4% of DNSSEC-attempting domains misconfigured; **almost 75% of the misconfigured domains
  were unreachable from a validating resolver**; the most frequent misconfigurations concentrate at a
  very limited set of hosting providers. Typical causes: missing DNSKEY (an intention to deploy
  DNSSEC that was never completed or was removed), expired RRSIGs, KSK rollover where signatures were
  not recomputed. Key rollover "can be a tedious" process because of cache timing at the parent.
  Key usability point (abstract): "although the authorities of a domain may think their DNS is
  secured, it is in fact not ... the publisher may remain unaware of the error" -- **errors are silent
  for the operator**, visible only to validating users.

### A5. "Visualizing DNSSEC Configuration and Troubleshooting with DNSViz" -- workshop paper (VizSec per the file name), authors and year not printed in the fetched PDF [full text]
- URL: https://www.kkant.net/papers/dnssec_vizsec.pdf (hosted on Krishna Kant's site; its reference list
  cites earlier Deccio, Sedayao, Kant, Mohapatra papers; DNSViz is attributed to Casey Deccio, then at
  Sandia, in search results only -- treat authorship as unverified).
- Method: tool design paper; **no user evaluation** (no participants, no task study).
- Usability claims: "the protocol and administrative complexity added by DNSSEC has had an impact
  on DNS availability. Troubleshooting DNSSEC issues using traditional methods can be tedious and
  non-intuitive"; troubleshooting gets harder with name/server dependencies (CNAMEs, out-of-bailiwick
  NS). DNSViz was built as the usability fix. A1 above is the first study of how it is actually used.

### A6. Jason Livingood (Comcast), "Responsibility for Authoritative DNS and DNSSEC Mistakes" -- IETF Internet-Draft draft-livingood-dnsop-auth-dnssec-mistakes-04, Feb 2019 (expired) [full text]
- URL: https://datatracker.ietf.org/doc/html/draft-livingood-dnsop-auth-dnssec-mistakes-04
- Operator position paper from a large validating ISP: domain owners, not resolver operators, are
  responsible for DNSSEC failures; "domain signing tools and processes are not yet as mature and
  reliable" as non-DNSSEC administration tools. Case example: a KSK roll done without double-signing
  the KSK and without pre-publishing the ZSK broke the chain of trust. No frequency data.

---

## B. Operator case studies and practitioner evidence (not peer-reviewed)

### B1. Elvira & Nolan (Slack), "The Case of the Recursive Resolvers: What Happened During Slack's DNSSEC Rollout" -- Slack Engineering blog, 29 Nov 2021 [full text]; also DNS-OARC 36 talk
- URL: https://slack.engineering/what-happened-during-slacks-dnssec-rollout/ ; slides
  https://indico.dns-oarc.net/event/40/contributions/896/ (not opened)
- Method: incident post-mortem by a well-resourced engineering team (DNSSEC required for FedRAMP
  Moderate), using a managed provider (Route 53) and Terraform.
- What went wrong: **three failed attempts** (7 Sep, 8 Sep, 30 Sep 2021). Attempt 2: a CNAME at the
  zone apex, never noticed until DNSSEC validation broke it. Attempt 3: a Route 53 NSEC bug for
  wildcards + Google Public DNS aggressive NSEC caching -> ~24 h outage for <1% of users. Rollback
  was slow because the .com DS TTL is 24 h and "non modifiable by zone owners" (the team had assumed
  it would expire immediately); Terraform did not surface warnings about disabling DNSSEC; KMS-held
  ZSKs could not be recovered, so re-signing meant new keys. Recovery needed asking ISPs and public
  resolvers to flush caches.
- Relevance: a vivid illustration that even expert teams on a "managed" platform face hidden
  failure modes; the rollback path (DS TTL at the parent) is outside the operator's control. The post
  says Slack remained "committed" to DNSSEC; whether it re-enabled was not checked here.

### B2. IANIX, "DNSSEC Outages" list -- maintained web page, last updated 29 Aug 2026 [full text]
- URL: https://ianix.com/pub/dnssec-outages.html
- A running catalogue (2009-2026) of hundreds of DNSSEC outages at the root, TLDs and major
  organisations, plus "extended outages" lasting 300+ days (e.g. a .gov zone bogus for 3,116+ days).
  Causes: expired signatures, DS mismatches, algorithm problems, key management failures, software
  bugs. Lists a **.de outage in May 2026 affecting 17.6M domains** (this partly answers the
  "double-check" item in `00_synthesis.md` section 8 -- the event is listed here; cause not read).
- Relevance: the source practitioners cite for "DNSSEC causes outages"; anecdotal, not a sample.

### B3. Geoff Huston (APNIC), "Calling time on DNSSEC?" -- APNIC blog, 28 May 2024 [full text, first ~100k chars]
- URL: https://blog.apnic.net/2024/05/28/calling-time-on-dnssec/
- Argues DNSSEC's slow uptake reflects "inability to automate operational management, too much
  operational complexity and a general inability to sustain a case that the incremental benefits ...
  far outweigh the increased operational costs". Figures: 9.4% of the top 1M names validly signed;
  ~1% of queries actually validated.

### B4. Matt Brown, "Calling time on DNSSEC: The costs exceed the benefits" -- personal blog, 2 June 2023 [full text]
- URL: https://www.mattb.nz/w/2023/06/02/calling-time-on-dnssec/
- Written after the 2023 .nz DNSSEC outage by a former Google engineer: "DNSSEC is complex and risky to deploy"; signing will "almost inevitably mean
  that you will experience lower availability"; recommends spending the effort on TLS instead.
- Relevance: B3/B4 document the practitioner perception that DNSSEC's operational burden is not worth
  it -- which A1 cites as a reason operators turn DNSSEC off.

---

## C. "One-click" DNSSEC as a usability intervention

### C1. Dani Grant (Cloudflare), "Announcing Universal DNSSEC: Secure DNS for Every Domain" -- Cloudflare blog, 10 Nov 2015 [full text]
- URL: https://blog.cloudflare.com/introducing-universal-dnssec/
- Diagnoses the DS copy-paste step as the usability problem: "copying and pasting opens up the
  possibility to human error, and prevents the spread of DNSSEC on the web". Offers one-click signing
  on Cloudflare-hosted zones (ECDSA P-256, online signing) and proposes direct provider-to-registry
  communication. No measured completion rate in this post (the ~40-50% DS-upload failure is in
  `02` via Chung IMC 2017 and Cloudflare 2018).

### C2. Sam Rhea (Cloudflare), "One-Click DNSSEC with Cloudflare Registrar" -- 16 Jan 2019 [full text]; and "Cloudflare Registrar at three months" -- 22 Feb 2019 [full text]
- URLs: https://blog.cloudflare.com/one-click-dnssec-with-cloudflare-registrar/ ;
  https://blog.cloudflare.com/registrar-after-three-months/
- When Cloudflare is both DNS operator and registrar, DS is set automatically (CDS/CDNSKEY), with one
  click, DS live in "24-36 hours". Before: "generate a DS record ..., copy it down, and then save it
  to your registrar".
- Measured effect (vendor-reported, no method): **25% of domains on Cloudflare Registrar used DNSSEC
  after ~5 weeks**, vs ~1% of .com and <0.8% of .net overall (Verisign figures in the post).
  Self-selected customers (technically engaged users who transfer to Cloudflare), so this is an upper
  bound on the effect of removing the DS step, not a controlled comparison.
- Related controlled-ish comparisons already in `02`: OVH free opt-in >25% vs GoDaddy paid 0.02%
  (Chung IMC 2017); .be/.nl DS completion >70% (Cloudflare 2018).

---

## D. The DS-upload step: the best-measured usability problem

### D1. Peter Thomassen (deSEC), "DS in the Wild: Lessons from a Campaign to Configure DS Records" -- ICANN78 Tech Day, Hamburg, 23 Oct 2023 [slides, full]
- URL: https://static.sched.com/hosted_files/icann78/4d/7%202023-10-23%20ICANN78%20Tech%20Day%2C%20DS%20in%20the%20Wild.pdf
- Method: **field experiment with task outcome + support-ticket analysis.** deSEC (free non-profit
  DNS host, all-automatic signing, "Let's Encrypt, but for DNSSEC") e-mailed customers whose zones
  were signed but had no SHA-256 DS at the parent (4 Oct 2023), reminder after 1 week, outcome after
  2 weeks. Sample: 5,974 managed domains from 2,318 customers (21k .dedyn.io domains with automatic DS
  excluded). A technical user base.
- Results:
  - Secure delegation rate 56.6% -> 62.0% -> 66.3% in two weeks; **581 of 2,595 insecure delegations
    (22.4%) secured**, by 325 users; 508 without support.
  - **No reaction for 1,866 insecure delegations (71.9%)** (reaction rate 28.1%).
  - 43 of 325 successful users (13.2%) needed support; 60 more asked for support without success.
    Of the 43 successful tickets, 4 were registrar/reseller UI bugs, **39 were "lack of knowledge"**;
    "1 in 8 reported being unable to perform task (note: technical user base!)". One user: "this is
    too complicated for me".
  - Unsuccessful causes: no DNSSEC support at the registrar (106 domains, 42 users; 5 users
    transferred), no support at the TLD (14 domains), at a non-TLD parent (19), no access to the
    registrant portal ("I'm just the technical contact", 3).
  - Support cost: 180 responses, 14-16 h, ~5 min/message; extrapolated ~0.65 USD per secured
    delegation. Manual provisioning: "high failure rate, unless assisted (30.2%)".
  - **Automated DS maintenance would have avoided 78% of support tickets**; deSEC domains under
    CDS-consuming TLDs (.ch/.cz/.li/.nu/.se) are 100% securely delegated. Conclusion: "manual setup does
    not appear fit for purpose".
- Relevance: the only source found with **task completion and help-seeking numbers** for a DNSSEC
  operator task outside a lab. Strongly supports "the parent step is the hard part" in `00` section 1.

### D2. ICANN SSAC, "SAC126: DNSSEC Delegation Signer (DS) Record Automation" -- 12 Aug 2024 [full text]
- URL: https://itp.cdn.icann.org/en/files/security-and-stability-advisory-committee-ssac-reports/sac-126-16-08-2024-en.pdf
- Method: expert advisory report (no new data; cites D1 and Chung IMC 2017). Appendix C shows
  registrar DS form screenshots.
- Usability analysis: the registrant has to act "as the clerk in service to the child", which
  "necessarily includes delays and uncertainty" and "does not scale well, multiplying the opportunity
  for error"; "registrants often struggle to properly fill the corresponding forms" -- interfaces vary
  (single string vs separate fields vs drop-downs with numbers or mnemonics; extra fields that may be
  left empty), some registries want DNSKEY and others DS, so DNS operators show both and leave the
  registrant "to puzzle out" which goes where. Because an unsigned delegation "already works", owners
  lack motivation; DS has four fields and cannot be reused across a portfolio, unlike NS.
  Key sentence: "while the act of manually copying ... may, in itself, not pose a significant
  challenge, there is a gap between what the average person trying to set up a registration would
  know about DNSSEC and what is necessary to know".
- Also notes key rollovers and re-signing "are handled automatically by many nameserver
  implementations today" -- DS management is the remaining manual step. Recommends CDS/CDNSKEY
  (pull) automation as industry best practice.


### D3. Matthijs Mekking (ISC), "Key & Signing Policy (KASP) in BIND 9.16" -- ICANN69 DNSSEC Workshop, Oct 2020 [slides, full]
- URL: https://www.isc.org/docs/icann69-dnssec-workshop-bind9-kasp.pdf
- Vendor-side usability intervention: replaces the old workflow (auto-dnssec + dnssec-keygen +
  dnssec-settime metadata + the Python dnssec-keymgr) with one line, `dnssec-policy "default";`,
  framed explicitly as "DNSSEC Made Easy: easier for operators -- more intuitive, more automated",
  plus a key-timing state machine; "algorithm rollover -- just a reconfig". **No user evaluation** of
  the claim was found (the software-side details are in `04`).

---

## E. Analogous usable-security studies (not about DNSSEC; label: analogous)

### E1. Krombholz, Mayer, Schmiedecker, Weippl, "'I Have No Idea What I'm Doing' -- On the Usability of Deploying HTTPS" -- USENIX Security 2017 [full text] (analogous)
- URL: https://www.usenix.org/conference/usenixsecurity17/technical-sessions/presentation/krombholz ;
  PDF https://www.usenix.org/system/files/conference/usenixsecurity17/sec17-krombholz.pdf
- Method: lab study, **28 knowledgeable participants** (top security-course students; 17 already
  experienced sysadmins), think-aloud, 2-hour sessions configuring TLS on Apache with a study CA;
  plus interviews with 7 security auditors. No DNSSEC content.
- Findings: **4 of 28 failed to deploy a valid TLS configuration in the time given; only 4 reached
  an A grade**; B most common (15/28); only 5/28 deployed the certificate chain correctly; 2
  encrypted private keys with passphrases "abc123" and "pass". Pain points: finding the right
  information and workflow (outdated or wrong online tutorials), creating the CSR, choosing cipher
  suites, multiple config files, the security/compatibility trade-off; iterative tool-supported
  testing (SSL Labs) was key to hardening. Conclusion: "far too complex even for people with
  proficient knowledge"; secure defaults needed.
- Why analogous: the closest template for the missing DNSSEC lab study. Its pain points map directly
  onto DNSSEC (choosing algorithms/parameters = cipher suites; DS step = CSR/chain; DNSViz =
  SSL Labs as the iterative testing aid).

### E2. Tiefenau, von Zezschwitz, Häring, Krombholz, Smith, "A Usability Evaluation of Let's Encrypt and Certbot: Usable Security Done Right" -- ACM CCS 2019 [abstract]
- URL: https://cispa.de/en/research/publications/53438-a-usability-evaluation-of-let-s-encrypt-and-certbot-usable-security-done-right
- Method: randomized controlled within-subjects **lab study, 31 participants**, Let's Encrypt +
  Certbot vs the traditional CA workflow. Abstract: shows "how usability improvements aimed at
  administrators can have a large impact on security" (numeric results not read).
- Why analogous: the controlled evidence that automation of the certificate step works. Its DNSSEC
  counterpart (automating the DS step via CDS, one-click signing) has only vendor or field numbers
  (C2, D1), no controlled study.

### E3. Tiefenau, Häring, Krombholz, von Zezschwitz, "Security, Availability, and Multiple Information Sources: Exploring Update Behavior of System Administrators" -- SOUPS 2020 [full text, arXiv 2007.08875]
- URL: https://arxiv.org/abs/2007.08875
- Method: **7 semi-structured interviews + online survey with 67 valid answers** of administrators in
  corporate environments. No DNS/DNSSEC content.
- Findings: "even experienced administrators struggle with update processes as the consequences of
  an update are sometimes hard to assess"; obstacles are downtime and lack of information about
  updates; calls for "more usable monitoring and update processes".
- Why analogous: explains the slow validator/authoritative patching noted in `04` (KeyTrap): fear of
  availability loss dominates, as with DNSSEC rollovers.

### E4. Dietrich, Krombholz, Borgolte, Fiebig, "Investigating System Operators' Perspective on Security Misconfigurations" -- ACM CCS 2018 [full text]
- URL: https://softsec.rub.de/publications/ccs2018-security-misconfigurations/ ;
  PDF https://softsec.rub.de/files/pdf/ccs2018-security-misconfigurations.pdf
- Method: 6 qualitative interviews, then a **quantitative survey of 221 system operators**. DNSSEC
  not discussed (only cited).
- Findings: **170/221 (76.9%) admit misconfiguring a system; 68 (30.8%) say a misconfiguration led to
  a security incident.** Most-cited perceived causes: lack of knowledge (78.7%) and lack of experience (75.6%)
  (personal factors), sole responsibility (76.9%) and insufficient quality assurance (73.3%)
  (environmental factors); the authors recommend organisational fixes (e.g. reducing sole
  responsibility).
- Why analogous: base rate for "operators misconfigure things"; DNSSEC differs in that a
  misconfiguration also breaks availability for validating users, and silently for the operator (A4).

---

## F. Does a direct DNSSEC usability study exist?

**No lab/user study of DNSSEC deployment or maintenance by operators was found** -- nothing like
Krombholz et al. (E1) for signing, key rollover, DS upload or troubleshooting, at SOUPS, CHI, USENIX
Security, EuroUSEC, NDSS, IEEE S&P, CCS, IMC, PAM or arXiv (searches: "DNSSEC usability study",
"DNSSEC user study / think-aloud / semi-structured interviews", "usability evaluation DNSSEC tools",
"DNSSEC lab study students"). No usability evaluation of BIND dnssec-policy, Knot, PowerDNS,
OpenDNSSEC, registrar panels, DNSViz or Zonemaster with participants was found either; DNSViz's own
paper (A5) and ISC's KASP (D3) claim usability without evaluating it.

What exists instead, from strongest to weakest evidence on human ease of use:
1. **Field experiment with task completion**: deSEC DS campaign (D1) -- 22.4% of insecure delegations
   fixed after two reminders, 71.9% no reaction, 1 in 8 helped users unable to do it, 78% of support
   tickets avoidable by automation.
2. **Measurement of operator behaviour, framed as usability**: DNSViz logs (A1) -- breakages cluster
   at rollovers and operator changes; critical errors fixed within days, non-fatal ones linger for
   months; 18% stay broken, 36.5% of those who turn DNSSEC off never come back. Also misconfiguration
   measurements (A4; Chung USENIX Sec 2017 and IMC 2017 in `01`/`02`).
3. **Operator surveys/interviews touching DNSSEC**: DANE survey of 39 mail operators (A2) -- half of
   DNSSEC-running respondents reported DNSSEC problems, and self-reports understate observed errors;
   24 ccTLD interviews (A3) -- skills and staff are the barrier; ENISA 2009 cost survey (in `02`).
4. **Expert/policy analyses and incident reports**: SAC126 (D2), Livingood draft (A6), Slack
   post-mortem (B1), IANIX outage list (B2), Huston/Brown essays (B3, B4).
5. **Vendor-reported effect of one-click DNSSEC**: Cloudflare Registrar 25% vs ~1% of .com (C2).

## G. Takeaways: how easy is DNSSEC for operators?

1. **Turning signing on is now easy; the parent (DS) step and rollovers are where people fail.**
   Signing is one click on managed platforms and one line in BIND/Knot, but the DS step defeats a
   large share even of technical users (D1; ~40-50% DS completion in `02`), and DNSViz data put ~75%
   of valid->bogus breakages at key/algorithm rollovers (A1).
2. **Errors are silent for the operator and costly to undo.** Misconfigured zones look fine to the
   operator but fail for validating users (A4); rollback is limited by the parent's DS TTL (B1). Many
   operators then abandon DNSSEC rather than debug it (A1, 36.5% never re-enable; B3/B4 argue it is
   not worth it).
3. **Automation, not training, moves the numbers.** Every measured jump comes from removing the human
   step: CDS TLDs at 100% secure delegation at deSEC (D1), Cloudflare Registrar 25% (C2), registry or
   hoster bulk signing (`00`). The analogous HTTPS evidence (E1 -> E2) shows the same pattern.
4. **Non-breaking "errors" are not fixed without pressure.** Nonzero NSEC3 iterations is the most
   frequent DNSViz error and persists ~250 days (80th percentile) even among operators actively
   debugging (A1) -- consistent with our NSEC3 timelines moving only on operator/registry decisions.

## H. Gaps

- No lab or think-aloud study of DNSSEC signing, rollover, DS upload or troubleshooting.
- No controlled comparison of tools (BIND dnssec-policy vs PowerDNS vs OpenDNSSEC vs control panels).
- No peer-reviewed survey of ordinary zone operators about DNSSEC difficulty (A2 is DANE operators,
  A3 is ccTLD registries).
- No independent measurement of one-click DNSSEC's effect (only vendor numbers, C2).
- Not opened / not cited: Bernhard et al. 2019 HTTPS usability follow-up (seen only as a search
  snippet); Rodríguez 2020 full dissertation (only the LACTLD summary read); Let's Encrypt/Certbot
  numeric results (abstract only); ISOC "State of DNSSEC Deployment 2016" (opened, but no survey of
  barriers in it; a search snippet claiming it ranked "complexity of deployment" as top barrier
  could not be confirmed in the PDF).
