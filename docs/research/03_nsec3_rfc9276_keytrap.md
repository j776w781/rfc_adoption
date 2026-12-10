# NSEC3 iterations, RFC 9276 and KeyTrap: literature and documented events

Status: complete (research agent, 2026-10-04). Only sources that were actually opened are cited unless explicitly marked "unverified search snippet".

## 1. Measurement studies of NSEC3 parameters

### 1.1 Daniluk, Nosyk, Duda, Korczyński: "Zeros Are Heroes: NSEC3 Parameter Settings in the Wild" (ACM IMC 2024) — MOST RELEVANT
- Proceedings of the 2024 ACM Internet Measurement Conference (IMC '24), 4–6 Nov 2024, Madrid. DOI 10.1145/3646547.3689017. Full PDF read from HAL mirror: https://hal.univ-grenoble-alpes.fr/hal-04694771/document (HAL id hal-04694771, deposited 11 Sep 2024).
- Blog summaries: RIPE Labs, 11 Dec 2024, https://labs.ripe.net/author/cordian-daniluk/zeros-are-heroes-nsec3-parameter-settings-in-the-wild/ ; APNIC Blog, 12 Dec 2024, https://blog.apnic.net/2024/12/12/zeros-are-heroes-nsec3-parameter-settings-in-the-wild/
- Data: gTLD zones from CZDS, **ccTLD zone files obtained by AXFR for .ch, .nu, .se and .li** (i.e. the same open-zone TLDs as our study), CT logs and SIE passive DNS; 302M registered domains; DNSKEY/NSEC3 queried with zdns **in March 2024** (i.e. one month after KeyTrap disclosure).
- Domain results: 26.6M DNSSEC-enabled, 15.5M NSEC3-enabled (58.9% of signed). Only 12.2% use 0 additional iterations; 8.6% no salt; 87.8% non-compliant with RFC 9276; 99.9% have <= 25 iterations; 43 domains > 150, max 500.
- **Table 2, top 10 operators by exclusively served NSEC3 domains (iterations/salt bytes), March 2024**:
  - Squarespace (ex-Google Domains): 6,130,794 (39.4%), 1/8
  - **one.com: 1,472,149 (9.5%), 5/5, 5/4, 1/2, 1/4**
  - OVHcloud: 1,304,505 (8.4%), 8/8
  - Wix.com: 783,790 (5.0%), 1/8
  - TransIP: 647,792 (4.2%), 0/8 and 100/8 (TransIP moved 100 -> 0 "around 2021")
  - **Loopia: 561,717 (3.6%), 1/1**
  - domainname.shop: 420,129 (2.7%), 0/0
  - TimeWeb: 319,773 (2.1%), 3/0
  - Hostnet: 225,431 (1.5%), 1/4 and 0/0
  - **Hostpoint: 205,330 (1.3%), 1/40**
  - Top 10 serve 77.7% of NSEC3 domains; only TransIP, domainname.shop, Hostnet mapped to 0 iterations.
- Notes that BIND9, PowerDNS Auth and Knot DNS changed signer defaults to 0 iterations/no salt "in the end of 2021" (Knot keeping an 8-byte default salt) — "in contrast to these measured values".
- TLDs: 1,302 of 1,354 signed TLDs use NSEC3; 688 use 0 iterations; 447 used 100 iterations, all run by Identity Digital (which went 1 -> 100 in Sept 2020); **"Since the initial measurements were performed in March 2024, the additional iterations for all 447 TLDs have been reduced from 100 to 0"** (exact date not given in the paper). 47.2% of TLDs non-compliant.
- Resolvers: 78.3% of 114K validators limit iterations; most commonly at 150; the KeyTrap-era limit of 50 seen 12.5x less often ("these patches have not been widely applied yet"); Google Public DNS limit 100; 418 resolvers SERVFAIL at 1 iteration.
- Conclusion: "a high concentration of non-compliance among a few DNS name server operators and one TLD registry services provider. This indicates that a few organizations could improve the adoption of RFC 9276". Explicitly lists as future work examining NSEC3 parameters over time to "assess the impact of RFC 9276 and the CVE on the decisions made by DNS administrators" — i.e. **the paper does not date when operators changed; our longitudinal study fills that gap.**
- Relevance: directly shows that, as of March 2024 (after RFC 9276 and after KeyTrap disclosure), the large hosters serving .se/.nu (Loopia, one.com) and .ch/.li (Hostpoint) were still using 1–5 iterations. So neither RFC 9276 (2022) nor the Feb 2024 KeyTrap disclosure had triggered a change at these operators by March 2024.

### 1.2 Gruza, Heftrig, Jacobsen, Schulmann, Vogel, Waidner: "Attacking with Something That Does Not Exist: 'Proof of Non-Existence' Can Exhaust DNS Resolver CPU" (USENIX WOOT '24)
- arXiv:2403.15233, submitted 22 Mar 2024, revised 17 Jun 2024. https://arxiv.org/abs/2403.15233 (PDF read).
- This is the paper behind CVE-2023-50868 (NSEC3 closest-encloser attack, disclosed alongside KeyTrap).
- Table 1 "limits introduced across resolvers over time" (patched versions introducing a limit of 50 vs. older limit of 150):
  - Unbound: 150 limit from 1.13.2; KeyTrap/NSEC3 patch 1.19.1 (no "50" entry listed for Unbound).
  - BIND 9: 150 from 9.16.16 / 9.17.13; patch + limit 50 in 9.16.48, 9.18.24, 9.19.19 (limit 50 in 9.18.24/9.19.19).
  - PowerDNS Recursor: 150 from 4.5.2; patch + 50 in 5.0.0.
  - Knot Resolver: 150 from 5.3.1; patch + 50 in 5.7.1.
- Measurement (Section 5): week following 2024-03-10, Tranco Top-1M. 66,339 (6.63%) signed; 27,761 (41.85%) of signed use NSEC3; 21,522 (77.53%) of NSEC3 domains use iterations > 0 (median 5, max 500); 76.54% use a salt (median 8 bytes, max 64).
- Relevance: one month after the KeyTrap disclosure, three quarters of NSEC3 popular domains still used non-zero iterations. No measurement of change over time.

### 1.3 Viktor Dukhovni, dns-operations mailing list surveys (2017–2021)
- "IMPORTANT: Please ensure your NSEC3 iteration count is sufficiently low", V. Dukhovni, dns-operations (DNS-OARC), 1 Apr 2021, https://lists.dns-oarc.net/pipermail/dns-operations/2021-April/021075.html — advisory to TLD operators; table of 16 TLDs that had already reduced iterations from 100–150 to 1–10 (e.g. .la and xn--q7ce6a 150 -> 1). Says Knot Resolver became the first to cap NSEC3 iterations at 150 "but this will likely be reduced further". Recommends "Reduce the iteration count to 10 or less" and considering NSEC for small zones. Does not mention .se/.nu.
- Follow-up, V. Dukhovni, 16 Apr 2021, https://lists.dns-oarc.net/pipermail/dns-operations/2021-April/021102.html — survey of ~10.9M NSEC3 domains (from his DANE/SMTP survey): 47.9% use 1 iteration, 12.5% use 5, 11.0% use 10; ~90% <= 20; only 279 zones > 150; max 4,096.
- W. Kumari reply, 17 Apr 2021, https://lists.dns-oarc.net/pipermail/dns-operations/2021-April/021104.html — notes Google Public DNS planned to cap iterations; asks for the list of 279 zones for outreach.
- C. Deccio, "nsec vs nsec3 use", 15 Apr 2021, https://lists.dns-oarc.net/pipermail/dns-operations/2021-April/021098.html — NSEC3 83% vs NSEC 13% of signed zones (NSEC3 53% traditional, 30% white lies); ~90% of NSEC3 zones have < 10 names.
- Search snippets (not opened in full) indicate earlier Dukhovni posts "NSEC3PARAM iteration count update" (Dec 2017 / Jan 2018) covering 5.147M signed domains in .com/.net/.org/.se/.nu and new gTLDs: https://lists.dns-oarc.net/pipermail/dns-operations/2017-December/017127.html — NOT verified by opening.
- Relevance: in 2021 the problem was framed as "> 150" being harmful. Values of 1–20 were considered fine. That explains why >90% of .se/.nu domains could stay at small non-zero values (e.g. 1, 5, 10) through the 2021 caps without any breakage.

### 1.4 dns-operations thread "Evaluation of NSEC3-encloser attack" (March 2024)
- Started by Haya Shulman (WOOT paper authors), replies by V. Dukhovni, O. Surý, M. Richardson, J. Reid, J. Levine. https://lists.dns-oarc.net/pipermail/dns-operations/2024-March/022500.html (Dukhovni) and https://lists.dns-oarc.net/pipermail/dns-operations/2024-March/022502.html (Surý, 27 Mar 2024).
- Dukhovni hopes "as a community, we'll continue to steadily streamline acceptable NSEC3 parameters (per RFC9276) down to 0 additional iterations"; Surý: "Amen to that!". No operator reports of changes in the thread.

### 1.5 Swedish national recommendation: NSEC3 with 10 iterations (historical baseline for .se)
- "Rekommendationer för införande av DNSSEC i kommuner och motsvarande verksamheter", Kirei AB (c) 2014, published by Internetstiftelsen, https://internetstiftelsen.se/app/uploads/2019/02/rekommendationer-for-inforande-av-dnssec-kommuner.pdf (PDF read).
- Section 3: "Det är en rekommendation att använda NSEC3 för samtliga zoner på nivån under toppdomänen" (NSEC3 recommended for all zones below the TLD); "Negativa svar autentiseras enligt NSEC3 med 10 iterationer"; "Byte av NSEC3-salt årligen" (rotate salt yearly). Appendix A.6.2: NSEC3 with 10 iterations "om inte omständigheterna tydligt talar för något annat".
- Relevance: explains why non-zero iterations were the norm in .se (public sector and hosters following registry-sponsored guidance). No later Internetstiftelsen document superseding this with "0 iterations" was found.

### 1.6 Internetstiftelsen: .nu switched from NSEC3 to NSEC (TLD zone itself), Nov 2020
- "First large top-level domain to transition from NSEC3 to NSEC", Mikael Karlsson, Internetstiftelsen (DNS Labs), 23 Nov 2020, https://internetstiftelsen.se/dns-labs/tech/first-large-top-level-domain-to-transition-from-nsec3-to-nsec/ (opened via https://internetstiftelsen.se/?p=114111).
- .nu went NSEC3 -> NSEC in Nov 2020 after testing from Aug 2020; zone files published since 2017 make NSEC3 redundant. (.se's TLD zone already used NSEC.)
- Relevance: the .se/.nu TLD zones themselves are NSEC; therefore the NSEC3 iteration shares we observe in .se/.nu must come from second-level domains' own zones (hosting operators), not from the registry's signer. The registry-level decision cannot explain the 2024–25 drop in .se/.nu.

### 1.7 .gov TLD zone: Verisign (RSA/SHA-256 + NSEC3) -> Cloudflare (NSEC compact denial)
- "GOV multi-signer transition with NSEC/NSEC3", Christian Elmerot (Cloudflare), DNS-OARC 42 (Feb 2024), slides https://indico.dns-oarc.net/event/48/contributions/1038/attachments/1005/1948/gov-transition-nsec-nsec3.pdf (read). Includes Verisign test results.
- Verisign signed .gov with algorithm 8 + NSEC3; Cloudflare uses live signing with NSEC + Compact Denial of Existence. During the multi-signer transition both NSEC and NSEC3 were served at once (RFC 8901). Transition completed (slides say .gov "currently fully served by Cloudflare's platform using live signing with algorithm 8 and NSEC Compact Denial of Existence"; algorithm roll to 13 planned Q1 2024).
- Relevance: the .gov TLD zone stopped using NSEC3 entirely around end-2023/early-2024, driven by a registry back-end operator change (CISA contract), not by RFC 9276 or KeyTrap. This affects any metric that includes the TLD's own NSEC3 chain; for SLD-level metrics, it is unrelated. Exact cutover date is not given in the slides.

### 1.8 AFNIC (.fr)
- "RFC 9276, Afnic adopts the no-salt diet", Afnic, 25 Oct 2022, https://www.afnic.fr/en/observatory-and-resources/expert-papers/rfc-9276-afnic-adopts-the-no-salt-diet/ (read).
  - .fr TLD zone moved from 1 additional iteration + 4-byte salt to 0 iterations + no salt, announced "in the next few weeks" (i.e. late 2022; exact switch date not given). NSEC3 + opt-out kept: without opt-out the .fr zone would grow from 650 MB to 1.4 GB (+10M records).
  - Advises operators with parameters "far removed from the usages of the majority" to review them.
- "Best practices: keeping your DNSSEC infrastructure secure and reliable", Vincent Levigneron (Afnic), 12 Dec 2024, https://www.afnic.fr/en/observatory-and-resources/expert-papers/best-practices-keeping-your-dnssec-infrastructure-secure-and-reliable/ (read).
  - Verbatim: "whereas in 2022 fewer than 2% of the signed zones that had chosen NSEC3 complied with these rules, now the percentage is close to 90." Population/method not stated (presumably .fr signed zones). References CVE-2023-50868.
  - Relevance: an independent registry-side statement that compliance (0 iterations, no salt) in its signed zones went from <2% (2022) to ~90% by Dec 2024 — consistent with a 2023–2024 shift among the .fr hosting operators, earlier than our .se/.ee/.ch drops. No date for when the shift happened.

### 1.9 SWITCH (.ch / .li): TLD zone switched NSEC3 (opt-out) -> NSEC on 10 Nov 2023; DNS resilience programme
- "Report 2023 of the .ch Registry", Switch, https://www.nic.ch/export/shared/.content/files/Switch_Report_Registry_2023.pdf (PDF read):
  - Operations: zone generation redesigned in 2023; "the method used to create DNSSEC signatures for non-existent names has also been changed: Previous: NSEC3 with opt-out / New: NSEC".
  - Developments: "The change on 10 November 2023 did not affect the functioning of the name servers or resolvers. The zone file is slightly larger after the change, but the name servers and resolvers require fewer computing resources." Rationale: zone file public since 2020 and ~50% signing rate. ICANN technical community and DNS-OARC were consulted beforehand.
  - Resilience programme: refund criterion for 2024 = DMARC + SPF (determined with OFCOM and registrars).
- "Rechenschaftsbericht 2024 der Registerbetreiberin für die ccTLDs .ch und .li", Switch, https://www.nic.ch/export/shared/.content/files/Switch_Rechenschaftsbericht_Registry_2024.pdf (PDF read): no zone-generation changes since the 2023 NSEC3->NSEC switch; resilience programme measurements are run with the "externen Messdienstleister OpenIntel" (DANE dashboard); DANE error reports to registrars since Sept 2024 (criterion for 2025).
- "Report 2025 of the registry for the ccTLDs .ch and .li", Switch, https://www.nic.ch/export/shared/.content/files/Switch_Report_Registry_2025.pdf (PDF read): DANE criterion 21.1% -> 24.7%; IPv6-on-nameservers criterion for 2026 (error reports since Oct 2025). No mention of NSEC3 parameters as a criterion.
- nic.ch DNSSEC statistics page, https://nic.ch/statistics/dnssec (read): sharp rise in signed domains 2021–2022 because "many registrars have signed their entire domain name inventory with DNSSEC" under the resilience programme.
- Relevance: (a) the .ch TLD's own chain left NSEC3 in Nov 2023 — a year BEFORE our observed .ch/.li drop, so the TLD signer change is not the explanation for an SLD-level drop in late 2024/2025; (b) no SWITCH criterion on NSEC3 parameters found for 2022–2026 ("not found"); (c) the mass-signing of 2021–22 by registrars (Hostpoint etc.) froze whatever NSEC3 defaults those registrars' signers had at the time (Hostpoint 1 iteration / 40-byte salt in March 2024 per the IMC paper).

### 1.10 Yoneya (JPRS), "Are we ready for nsec3-guidance?", DNS-OARC 38, 30 Jul 2022
- Slides: https://indico.dns-oarc.net/event/43/contributions/923/attachments/880/1610/20220730-Are-we-ready-for-nsec3-guidance-01.pdf (read).
- "1149 TLDs in total" used NSEC3 iterations > 0 "As of 9 July 2022" (source: "TLD Apex History"); the list includes FR, GOV and NL (SE/NU/CH/LI/EE not found in the extracted list text — but extraction is a garbled multi-column table, so absence is not conclusive).
- Proposes TLDs change to 0/empty salt within half a year of the BCP, and that validators allow a half-year grace period and move insecure-first then SERVFAIL. Suggests a DNS-Flag-Day-like global target date (none was ever set, as far as found).

### 1.11 Huque, "A Survey of Authenticated Denial of Existence in DNSSEC", DNS-OARC 44, 7 Feb 2025
- Slides: https://indico.dns-oarc.net/event/52/contributions/1147/attachments/1103/2287/AuthenticatedDenial.pdf (read).
- Tranco top 1M on 2024-12-20: 87,733 signed; of 72,656 valid: NSEC 59.5% (74.7% of NSEC is Compact Denial, mostly Cloudflare), NSEC3 40.5% (99.98% classic). TLDs on 2025-01-25: 1,296 of 1,354 signed TLDs use NSEC3 (85% opt-out); GOV is the only TLD with online signing + compact denial (Cloudflare).
- Does NOT report iteration counts. Useful for the provider map: Cloudflare, NS1, Route53 use NSEC compact denial (no iterations at all); Google Cloud DNS uses NSEC3 (on-the-fly).

## 2. KeyTrap

### 2.1 Heftrig, Schulmann, Vogel, Waidner: "The Harder You Try, The Harder You Fail: The KeyTrap Denial-of-Service Algorithmic Complexity Attacks on DNSSEC" (ACM CCS 2024)
- arXiv:2406.03133, submitted 5 Jun 2024. https://arxiv.org/abs/2406.03133 (abstract read). ACM CCS 2024, Salt Lake City, Oct 2024.
- Disclosed to vendors November 2023; CVE-2023-50387; public disclosure 13 Feb 2024 (see Knot Resolver 5.7.1 release note below). Abstract does not discuss NSEC3; NSEC3 variant is the separate WOOT paper (1.2).

## 3. Software: vendor changes (validators and signers)

### 3.1 ISC BIND
- ISC KB "DNSSEC signed zones - best practice guidance relating to NSEC3 signing and validation", updated 25 Nov 2025, https://kb.isc.org/docs/dnssec-signed-zones-best-practice-guidance-for-nsec3-iterations (read): BIND 9.11.32/9.16.19/9.17.13+ treat > 150 iterations as insecure; "BIND 9.20 and newer" lowered the validator limit to 50; recommended config `nsec3param iterations 0 optout no salt-length 0;` (defaults now RFC 9276).
- BIND 9.19 release notes (development branch leading to 9.20), https://ftp.u-strasbg.fr/unix/isc/bind/9.19.19/doc/arm/html/notes.html (read):
  - 9.19.3: `dnssec-signzone -H` default changed to 0 additional iterations.
  - 9.19.8: `auto-dnssec` deprecated; 9.19.16: `auto-dnssec` removed ("use dnssec-policy or manual signing instead").
  - 9.19.19: validator limit lowered 150 -> 50; "`dnssec-policy` now only allows an NSEC3 iteration count of 0 for DNSSEC-signed zones using NSEC3" [GL #4363]. Issue: "Enforce NSEC3 parameter guidance according to RFC 9276", https://gitlab.isc.org/isc-projects/bind9/-/issues/4363 (opened; only excerpt readable).
- BIND 9.20.0 released ~25 Jul 2024: "DNSSEC Policy is now the only option for managing signed zones" (auto-dnssec removed). Help Net Security, 25 Jul 2024, https://www.helpnetsecurity.com/2024/07/25/bind-9-20-released-enhanced-dnssec-support/ (read).
  - Implication: a BIND operator who upgrades to 9.20 and keeps automatic signing MUST move to dnssec-policy, and dnssec-policy accepts only 0 iterations. Manual signing (dnssec-signzone) can still use other values.
- ISC blog "BIND 9 Security Release and Multi-Vendor Vulnerability Handling, CVE-2023-50387 and CVE-2023-50868", Petr Špaček, 14 Feb 2024, https://www.isc.org/blogs/2024-bind-security-release/ (read): BIND versions from 2023 already capped at 150; tells zone operators "Please read and follow RFC 9276 section 3.1!" — noting that if operators had followed it, resolvers "could have enforced stricter limits".

### 3.2 Knot Resolver
- "Knot Resolver 5.7.1 released", CZ.NIC, 13 Feb 2024, https://knot-resolver.cz/2024-02-13-knot-resolver-5.7.1.html (read): CVE-2023-50868 fix "validator: lower the NSEC3 iteration limit (150 -> 50)", salt length limited, refuses > 8 NSEC3 records; CVE-2023-50387 fixed by limiting crypto-validations per packet.

### 3.3 PowerDNS Authoritative (live signer, used by many hosters and by cPanel)
- PowerDNS Upgrade Notes, "4.5.x to 4.6.0", https://doc.powerdns.com/authoritative/upgrading.html (read): "Following draft-ietf-dnsop-nsec3-guidance ... the default NSEC3PARAM settings ... in pdnsutil are now `1 0 0 -` instead of `1 0 1 ab`."
- Debian 11 pdnsutil(1) man page (pdns 4.4), https://dokk.org/manpages/debian/11/pdns-server/pdnsutil.1.en (read): "If only the zone is provided as argument, the 4-parameter quoted string defaults to '1 0 1 ab'" (1 additional iteration, 1-byte salt 0xAB). Debian 12 man page, https://dokk.org/manpages/debian/12/pdns-server/pdnsutil.1.en: default '1 0 0 -'.
- **Observation linking to the IMC paper**: Loopia's March-2024 parameters "1/1" (1 iteration, 1-byte salt) are exactly the old PowerDNS pdnsutil default `1 0 1 ab`. This is consistent with (but does not prove) Loopia running PowerDNS with zones configured under the old default. The default change only affects new `set-nsec3` invocations: NSEC3PARAM is stored per-zone as metadata, so existing zones keep their old parameters until an operator explicitly re-runs set-nsec3 (the upgrade note does not say existing zones change).
- PowerDNS DNSSEC operational doc, https://doc.powerdns.com/authoritative/dnssec/operational.html (read): `pdnsutil zone set-nsec3 ZONE [PARAMETERS]`; PowerDNS signs live (on the fly), so a parameter change does not require an offline full re-sign.

### 3.4 Knot DNS (signer)
- Knot DNS 3.2 migration guide, https://www.knot-dns.cz/docs/3.2/html/migration.html (read), "Upgrade 3.1.x to 3.2.x": "nsec3-iterations was lowered to 0. This change may trigger complete NSEC3 chain reconstruction!" — i.e. in Knot, unlike PowerDNS/BIND, a default change silently applies to zones that relied on the default, on upgrade.
- knot-dns-users thread, Erwan David, 10 Dec 2024, https://lists.nic.cz/hyperkitty/list/knot-dns-users@lists.nic.cz/thread/CK6BZ6CN62LWKU5RIK7VTRCDZBZWJXIA (read; reply by Libor Peltan not readable in the fetch): Knot 3.4.3 warns "policy ... depends on default nsec3-salt-length=8, since version 3.5 the default becomes 0".

### 3.5 OpenDNSSEC
- opendnssec-user, Berry van Halderen (NLnet Labs), 7 Sep 2022, https://lists.opendnssec.org/pipermail/opendnssec-user/2022-September/004707.html (read): RFC 9276 config is `<Iterations>0</Iterations>` and `<Salt length="0"/>`; `<Resalt>` is still mandatory.
- opendnssec-user, Håvard Eidnes, 25 Oct 2024, https://lists.opendnssec.org/pipermail/opendnssec-user/2024-October/004765.html (read): working example with Iterations 0 (salt length 8 kept). Shows that users were still asking how to reach RFC 9276 compliance in Oct 2024.
- Search-result snippets (NOT opened, unverified): a bug when changing salt length to 0 in ODS 2.1.10 fixed in 2.1.11-rc3; OpenDNSSEC default 5 iterations vs BIND 10.

### 3.6 Hosting control panels (where many small operators get their NSEC3 parameters)
- Virtualmin forum, "DNSSEC An iterations count of 0 must be used in NSEC3 records ...", reported 31 Jul 2024, https://forum.virtualmin.com/t/dnssec-an-iterations-count-of-0-must-be-used-in-nsec3-records-to-alleviate-computational-burdens-see-rfc-9276-sec-3-1/128263 (read): Virtualmin (on BIND 9.18) produced non-zero iterations; on 25 Aug 2024 a user reported the UI rejected 0 ("Missing or non-numeric number of iterations"). No fix date found in thread.
- cPanel API doc "Update domain to use NSEC3" (set_nsec3), https://api.docs.cpanel.net/openapi/cpanel/operation/set_nsec3/ (read): example nsec3_iterations = 7; "In cPanel & WHM version 132 and later, this parameter [nsec3_salt] also accepts the literal value - to indicate no salt value". cPanel community post "DNSSEC RFC 9276" (https://support.cpanel.net/hc/en-us/community/posts/23995488919703-DNSSEC-RFC-9276) returned 403; search snippet (unverified) says the API rejected 0 iterations ("must be a positive integer") and case CPANEL-45613 was opened.
- Relevance: for operators who use a panel, becoming "up to spec" depended on the panel vendor, not on the DNS server version.

### 3.7 KeyTrap-era resolver patches (13 Feb 2024 coordinated release)
- Unbound 1.19.1 (13 Feb 2024): NLnet Labs advisory https://www.nlnetlabs.nl/downloads/unbound/CVE-2023-50387_CVE-2023-50868.txt (read) — mitigation is suspension of expensive validations; **no change of the iteration limit**, no advice to zone operators. (WOOT paper Table 1 likewise shows no "50" entry for Unbound.)
- PowerDNS Recursor 4.8.6 / 4.9.3 / 5.0.2 (13 Feb 2024): advisory https://blog.powerdns.com/2024/02/13/powerdns-recursor-4-8-6-4-9-3-5-0-2-released (read) — does not itself state a limit; WOOT paper Table 1 attributes the 150 -> 50 limit to Recursor 5.0.0.
- Knot Resolver 5.7.1 (13 Feb 2024): 150 -> 50 (see 3.2).
- BIND 9.16.48 / 9.18.24 / 9.19.21 (Feb 2024; WOOT Table 1 lists 9.18.24 and 9.19.19 for the 50 limit): see 3.1.
- Measured uptake: IMC paper (1.1) found, in 2024, the 50 limit 12.5x less often than 150 among validating resolvers — "these patches have not been widely applied yet".
- Implication: **no validator vendor began rejecting or downgrading 1–50 iterations**. The iteration values actually used by .se/.nu/.ch/.li hosters (1, 5, 8, 10) remained below every KeyTrap-era limit (50) and below Google's 100. So KeyTrap patches created no breakage pressure on these operators; any KeyTrap influence on operators would have to be via awareness/advice (e.g. ISC's "Please read and follow RFC 9276 section 3.1!"), not via failures.

## 4. How hard is it for an operator to change NSEC3 parameters?

Evidence by tool (sources opened as noted above):

| Signer | How to change | Re-signing | Default changed | Automatic for existing zones? |
|---|---|---|---|---|
| BIND (dnssec-policy) | edit `nsec3param iterations 0 optout no salt-length 0;` and reload ("Just reload the server" — Mark Andrews, ISC, bind-users, 19 Oct 2022, https://lists.isc.org/pipermail/bind-users/2022-October/106787.html) | new NSEC3 chain built automatically in background; DS/KSK unaffected | `dnssec-signzone -H` 0 in 9.19.3; dnssec-policy only allows 0 in 9.19.19 / 9.20 | Only if the zone uses dnssec-policy defaults; in 9.20 auto-dnssec is removed, so upgrading to 9.20 forces migration to dnssec-policy, which forces 0 iterations |
| BIND (auto-dnssec / inline, ≤ 9.18) | `rndc signing -nsec3param 1 0 0 - zone` | incremental background chain rebuild | — | No: per-zone NSEC3PARAM persists |
| PowerDNS Auth | `pdnsutil set-nsec3 zone '1 0 0 -'` (+ rectify for some backends) | live signing, no offline re-sign | `1 0 1 ab` -> `1 0 0 -` in 4.6.0 | No: per-zone metadata persists; must be scripted across all zones |
| Knot DNS | change `nsec3-iterations` / `nsec3-salt-length` in policy | "may trigger complete NSEC3 chain reconstruction" | iterations 0 in 3.2; salt length 0 in 3.5 | **Yes** for zones on the default policy, on upgrade |
| OpenDNSSEC | edit kasp.xml `<Iterations>0</Iterations>`, `<Salt length="0"/>` (Resalt still mandatory) | signer rebuilds chain | not found | No: KASP is explicit |
| cPanel / Virtualmin panels | UI/API | via PowerDNS / BIND | cPanel 132+ accepts "-" salt; Virtualmin UI rejected 0 in Aug 2024 | Depends on panel vendor |

Other cost/risk statements found:
- RFC 9276 (Hardaker & Dukhovni, Aug 2022, https://www.rfc-editor.org/rfc/rfc9276.html, read): changing a salt requires "construction of a complete new NSEC3 chain", costing CPU, memory and bandwidth. No migration guidance for existing zones.
- AFNIC (2022): .fr kept opt-out because dropping it would grow the zone from 650 MB to 1.4 GB; parameters changed "in the next few weeks" after deciding — i.e. for a registry with in-house signer, a matter of weeks.
- SWITCH (2023): a full NSEC3 -> NSEC switch for .ch needed "detailed technical clarifications in advance" with ICANN and DNS-OARC; executed 10 Nov 2023 without incident.
- InternetNZ (Jan 2025): change done in a planned window with zone distribution paused for validation (Felipe Agnelli Barbosa, NZNOG list, 7 Jan 2025, https://lists.nznog.org/archives/list/nznog@lists.nznog.org/thread/EERQ4MCZKFWOFXT3V66WAHARV3SPLQT3).
- SIDN (7 Jan 2025): "the new settings will not take effect until you re-sign your zone."
- Synthesis: technically the change is a one-line config change for any modern signer and needs no parent (DS) interaction. The practical barriers are (a) per-zone parameters persisting through software upgrades in BIND (pre-9.20), PowerDNS and OpenDNSSEC, so a hoster must run a bulk migration across hundreds of thousands of zones; (b) control-panel software that did not accept 0 or "-"; (c) no breakage signal, since 1–10 iterations validate fine everywhere. Only Knot (on default policy) and BIND 9.20 (via forced dnssec-policy) turn a software upgrade into an automatic parameter change.

## 5. .gov specifics (CISA)
- "Infrastructure as a (public) service", Cameron Dixon (CISA .gov program), get.gov, 6 Sep 2023, https://get.gov/posts/2023-09-06-coming-soon-gov-changes (read): registry/DNS of the .gov zone moved to a new provider (Cloudflare per the OARC 42 slides) with a pause "from October 2023 until January 2024"; DNS hosting for .gov domains planned "by the end of 2024".
- get.gov "Setting up" page, https://get.gov/domains/setting-up/ (read, Oct 2026): "Coming in late 2026: DNS hosting" — i.e. CISA has NOT yet hosted SLD zones, so CISA cannot have changed SLD NSEC3 parameters directly. No CISA guidance on NSEC3 parameters found ("not found").
- DISA STIG, Infoblox 8.x DNS, V-233862 "NSEC3 must be used for all DNSSEC signed zones" (stigviewer, 2025-03-11, https://www.stigviewer.com/stigs/infoblox_8x_dns_v1r2/2025-03-11/finding/V-233862, read): US federal hardening baselines REQUIRE NSEC3 (no iteration value stated). This explains why .gov SLDs keep NSEC3 rather than moving to NSEC.
- Infoblox NIOS 8.5 docs, "NSEC3PARAM Resource Records", https://docs.infoblox.com/space/nios85/35384885.md (read): "The number of NSEC3 iterations is set to 10"; random salt 1–15 octets, regenerated at each ZSK rollover.
- Infoblox blog "NIOS 9.1.0: What's New in Enterprise DDI", Manash Kirtania, 10 Mar 2026, https://www.infoblox.com/blog/company/nios-9-1-0-more-value-more-automation-more-resilience-for-enterprise-ddi/ (read): "Easier DNSSEC configuration aligned with ... (RFC 9276)" — first Infoblox release found that addresses RFC 9276, i.e. 2026.
- Relevance: .gov SLDs are run largely by agencies on enterprise appliances/BIND under STIG rules. An appliance vendor with a fixed 10-iteration default until 2026 is a plausible reason why .gov only reached ~50% zero-iteration share, versus near-total moves in hoster-dominated ccTLDs. (Inference, not a documented measurement.)

## 6. Zonemaster: non-zero iterations flagged as ERROR from March 2024 to June 2025 (relevant to .se/.nu/.fr operators)
Zonemaster is the DNS-quality checker jointly developed by Internetstiftelsen (.se) and Afnic (.fr) (public instances zonemaster.se / zonemaster.fr).
- Spec rewrite: zonemaster/zonemaster PR #1189 "Rewrite of the specification of DNSSEC03", opened 28 Jul 2023, merged 22 Nov 2023, https://github.com/zonemaster/zonemaster/pull/1189 (read via GitHub API): "Updated to match new RFC" (RFC 9276), checks iterations and the other NSEC3 parameters.
- Implementation: zonemaster-engine PR #1304 "Update implementation of DNSSEC03", merged 23 Nov 2023, https://github.com/zonemaster/zonemaster-engine/pull/1304 (read via API).
- Released in **zonemaster-engine v5.0.0, 18 Mar 2024** (Changes file, https://raw.githubusercontent.com/zonemaster/zonemaster-engine/master/Changes, read: "Updates implementation of test case DNSSEC03 (#1304)"). In the v5.0.0 profile (https://raw.githubusercontent.com/zonemaster/zonemaster-engine/v5.0.0/share/profile.json, read): `"DS03_ILLEGAL_ITERATION_VALUE" : "ERROR"`, `"DS03_ILLEGAL_SALT_LENGTH" : "WARNING"`.
- Downgrade: zonemaster/zonemaster issue #1352 "DS03_ILLEGAL_ITERATION_VALUE should be WARNING and not ERROR (DNSSEC03)", opened 20 Feb 2025 by jtalir, https://github.com/zonemaster/zonemaster/issues/1352 (read via API): "we are not aware about any resolver that would be so strict ... non zero iterations will not cause immediate operational problem. Reporting non zero iterations as ERROR ... is too strict". Implemented by zonemaster-engine PR #1452 (merged 15 May 2025) and released in engine v8.0.0, 26 Jun 2025 (Zonemaster v2025.1): "Downgrades ERROR to WARNING in test case DNSSEC03 #1452".
- Relevance: **from 18 Mar 2024 (plus deployment lag at zonemaster.se/.fr) until mid-2025, every zone with iterations > 0 tested in Zonemaster received a red ERROR.** This is a concrete, dated, registry-sponsored pressure signal aimed at exactly the operators of .se/.nu (and .fr), and it falls in the window just before the observed late-2024/2025 drops. Whether Internetstiftelsen used Zonemaster results in registrar outreach/incentives during 2024–25 was NOT found. The CZ.NIC complaint also shows that some operators perceived the ERROR as pressure without operational justification.

## 7. Other registry items checked
- SIDN (.nl): "Disable advanced features of NSEC3 security technology for DNSSEC", SIDN, 15 Nov 2021, https://sidn.nl/en/news-and-blogs/disable-advanced-features-of-nsec3-security-technology-for-dnssec (read) — advises 0/0; notes TransIP had already gone to 0. "Updating NSEC3 parameters prevents problems with validating resolvers", SIDN, 7 Jan 2025, https://www.sidn.nl/en/news-and-blogs/updating-nsec3-parameters-prevents-problems-with-validating-resolvers (read) — .nl zone moved to 0/'-' "at the end of 2022"; still 46% of NSEC3 .nl names with >= 1 iteration in Jan 2025, 0.3% at 100.
- InternetNZ (.nz): change of NSEC3PARAM to 0 iterations / 0 salt, announced 7 Jan 2025 (see section 4).
- Identity Digital: 447 TLDs 100 -> 0 iterations some time after March 2024 (IMC paper, 1.1).
- Internetstiftelsen (.se): Thomas Ido, "Mapping the DNSSEC Quality of DNSSEC Secured .se Domains", Internetstiftelsen DNS Labs, 28 Jun 2023, https://internetstiftelsen.se/?p=123008 (read) — 100k sample of 950k signed .se domains; algorithms, key sizes, CDS etc.; no NSEC3-parameter results reported in the summary. Mentions concern that large operators might deploy weak DNSSEC to collect registry signing discounts.
- Estonian Internet Foundation (.ee): ".EE annual report 2025", https://meedia.internet.ee/files/2025%20EE%20ANNUAL%20REPORT.pdf (read) — 25.1% of .ee domains DNSSEC-protected; no NSEC3 statements. internet.ee DNSSEC page https://www.internet.ee/dnssec/dnssec-eisis (read) — .ee zone uses NSEC3, RSA KSK 2048 / ZSK 1024, quarterly ZSK rollover; iterations/salt not stated. **Any .ee registry or .ee hoster announcement about NSEC3 parameters: not found.**
- Loopia, one.com, Hostpoint, Infomaniak: no public announcement of an NSEC3 parameter change found ("not found"). Found only: Hostpoint auto-signed .ch/.li domains on its nameservers from July 2021 (~800k domains managed) — presseportal, Hostpoint press release, 28 Jul 2021, https://www.presseportal.ch/de/pm/100055584/100874924 (read); Loopia's DNSSEC page has no technical details (https://www.loopia.se/dnssec/, read).
- GoDaddy, Cloudflare: Cloudflare uses NSEC compact denial (no iterations; Huque OARC 44). GoDaddy NSEC3 change: not found.

## 8. Synthesis: documented dates vs. our observed drops

| TLD | Our observed drop (non-zero share) | Documented events found | Timing match? |
|---|---|---|---|
| .se / .nu | .se ~80% -> ~6%; .nu -> 10–15%; late 2024–2025 | TLD zones use NSEC (.nu since Nov 2020) so registry signer irrelevant; 2014 national recommendation "NSEC3 with 10 iterations"; March 2024 Loopia 1/1-byte salt (= old PowerDNS default), one.com 5/5, 5/4, 1/2, 1/4 (IMC'24); Zonemaster (Internetstiftelsen/Afnic) flags iterations > 0 as ERROR from engine v5.0.0 (18 Mar 2024) to v8.0.0 (26 Jun 2025). No operator announcement found. | Drop is after March 2024 (IMC snapshot still non-zero) and during the Zonemaster-ERROR window; consistent with a few big hosters (Loopia, one.com) bulk-changing. The change date per hoster is not documented. |
| .ch / .li | -> 10–15%; late 2024–2025 | .ch TLD zone NSEC3 -> NSEC on 10 Nov 2023 (Switch report 2023); Hostpoint 1 iteration / 40-byte salt in March 2024; resilience-programme criteria 2024 DMARC/SPF, 2025 DANE, 2026 IPv6 — none on NSEC3; no Hostpoint/Infomaniak announcement. | TLD change is a year too early; no documented registry trigger for SLDs. |
| .ee | ~100% -> ~3% in one step | Nothing documented (registry, hosters). | No documented match; one-step pattern implies one dominant operator/signer change. |
| .fr | (not in drop list; earlier?) | .fr TLD 1 iteration/4-byte salt -> 0/none, announced 25 Oct 2022; Afnic Dec 2024: "<2% [compliant] in 2022 ... close to 90 [%]" now. | Implies the .fr transition largely completed before Dec 2024, i.e. earlier than .se/.ee/.ch. |
| .gov | -> ~50% | .gov TLD Verisign NSEC3 -> Cloudflare NSEC (Oct 2023–Jan 2024 transition); CISA DNS hosting not launched (late 2026); DISA STIG requires NSEC3; Infoblox NIOS default 10 iterations until RFC 9276 support in NIOS 9.1.0 (Mar 2026). | Partial drop consistent with heterogeneous agency operators; appliance defaults likely keep a residual non-zero share. |

### What this implies
1. **RFC 9276 (Aug 2022) and the 2021–22 signer default changes did not move the hosters** that dominate .se/.nu/.ch/.li: the IMC paper documents them still at 1–5 iterations in March 2024. Reason documented in vendor notes: BIND (≤9.18), PowerDNS and OpenDNSSEC keep per-zone parameters; default changes only affect newly configured zones.
2. **KeyTrap (Feb 2024) did not create a breakage signal** for these values: the patches lowered the validator limit from 150 to 50 (BIND, Knot, PowerDNS) or did not change it (Unbound), and 1–10 iterations remained valid everywhere. The IMC paper's March 2024 snapshot (one month after KeyTrap) shows no change at the big hosters. KeyTrap plausibly raised awareness (ISC's "Please read and follow RFC 9276 section 3.1!", the WOOT paper, the dns-operations thread), but no source documents an operator citing KeyTrap as its reason.
3. **BIND 9.20 (July 2024)** is a mechanism that would convert a software upgrade into a parameter change (auto-dnssec removed; dnssec-policy only allows 0). It fits the timing of a late-2024/2025 drop for BIND-based operators, but no operator was found documenting this; and the strongest evidence (Loopia's 1/1 salt) points to PowerDNS rather than BIND for at least one large .se hoster. Knot DNS 3.2 (iterations default 0) is the other "upgrade = change" mechanism.
4. **Registry-side pressure that is documented and dated in the window:** Zonemaster (co-owned by Internetstiftelsen and Afnic) reporting non-zero iterations as ERROR from 18 Mar 2024 until 26 Jun 2025. This is the only dated registry-linked signal found that targets SLD operators in .se/.nu/.fr exactly before the observed drops. Registry TLD-zone changes (.fr 2022, .ch Nov 2023, .gov 2023–24, .nl 2022, .nz 2025, Identity Digital after Mar 2024) do not line up with the SLD drops and cannot explain them.
5. Overall: the literature supports "a few large hosting operators made bulk, operator-level decisions in late 2024–2025", with the most likely enablers being registry tooling feedback (Zonemaster ERROR) and software lifecycle events (BIND 9.20 / Knot upgrades), rather than KeyTrap breakage or the RFC itself. Dates for individual hosters are undocumented, so our OpenINTEL data are the primary evidence for when they changed.

## 9. Gaps
- No public announcement (blog, status page, list post) found from Loopia, one.com, Hostpoint, Infomaniak, Zone.ee or any .ee/.ch/.se hoster about changing NSEC3 parameters.
- No longitudinal study of NSEC3 parameters per operator exists; the IMC'24 paper explicitly lists this as future work. The only multi-year statement is Afnic's "<2% (2022) -> ~90% (Dec 2024)" without method.
- Whether Internetstiftelsen used Zonemaster DNSSEC03 results in registrar outreach or its DNSSEC discount model in 2024–25: not found.
- When zonemaster.se / zonemaster.fr actually deployed engine v5.0.0 (vs. the release date) is not documented in sources found.
- One.com's and Loopia's signer software is inferred (Loopia's 1/1 matches the old PowerDNS default) — not confirmed by any source.
- The Libor Peltan (CZ.NIC) reply on risks of changing Knot NSEC3 policy and the cPanel CPANEL-45613 case could not be opened (only search snippets).
- Dukhovni's 2017–2018 .se/.nu NSEC3PARAM surveys on dns-operations were seen only as search snippets, not opened.
