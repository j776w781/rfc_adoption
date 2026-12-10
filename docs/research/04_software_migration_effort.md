# 04 - Software-side migration effort for existing signed zones

Research notes (literature and vendor documentation only, no new data analysis).
Question: what does each DNS program require of an operator to bring an EXISTING
signed zone (or a running resolver) up to current recommendations:

- algorithm rollover RSA -> ECDSA (RFC 6781 / RFC 7583)
- DS digest SHA-1 -> SHA-256 (CDS/CDNSKEY; RFC 8624 digest recommendations)
- NSEC3 iterations 0 + empty salt (RFC 9276)
- KeyTrap-era validator limits (CVE-2023-50387 / CVE-2023-50868)

Plus: how quickly DNS software is updated in the field.

Status: complete as of 2026-10-04. Only sources actually opened are cited; "not found" means searched but not located.

---

## 1. BIND 9 (ISC)

### Sources opened

- [B1] ISC, "DNSSEC Key and Signing Policy", ISC Knowledge Base, page shows
  publication timestamp 2026-09-07 (KB article revised over time).
  https://kb.isc.org/docs/dnssec-key-and-signing-policy
- [B2] ISC, "BIND 9 Administrator Reference Manual - Configuration Reference"
  (latest), bind9.readthedocs.io, accessed 2026-10-04.
  https://bind9.readthedocs.io/en/latest/reference.html
- [B3] ISC, "DNSSEC Guide" (BIND 9 ARM chapter), bind9.readthedocs.io, accessed
  2026-10-04. https://bind9.readthedocs.io/en/latest/dnssec-guide.html
- [B4] ISC, "What causes \"'dnssec-policy;' requires dynamic DNS or inline-signing
  to be configured for the zone\"", ISC KB, 2022-10-17.
  https://kb.isc.org/docs/dnssec-policy-requires-dynamic-dns-or-inline-signing
- [B5] ISC GitLab issue #1706, "Changing from auto-dnssec maintain to
  dnssec-policy x immediately deletes existing keys", reported against BIND
  9.16.1, March 2020. https://gitlab.isc.org/isc-projects/bind9/issues/1706
- [B6] Matthijs Mekking (ISC), reply in thread "Changing the DNSSEC algorithm",
  bind-users mailing list, 2022-04-11.
  https://lists.isc.org/pipermail/bind-users/2022-April/105917.html
- [B7] ISC, "DNSSEC signed zones - best practice guidance relating to NSEC3
  signing and validation", ISC KB (page dated 2025-11-25).
  https://kb.isc.org/docs/dnssec-signed-zones-best-practice-guidance-for-nsec3-iterations
- [B8] Mark Andrews (ISC), reply "procedure for re-signing zones on nsec3param
  change, when using dnssec-policy full automation?", bind-users, 2022-10-19.
  https://lists.isc.org/pipermail/bind-users/2022-October/106787.html
- [B9] Mark Andrews (ISC), "[dns-operations] NSEC3PARAM change strange
  behaviour", DNS-OARC dns-operations list, 2023-10-11.
  https://lists.dns-oarc.net/pipermail/dns-operations/2023-October/022329.html

### Findings

**Precondition: get onto dnssec-policy first.** `auto-dnssec` was removed in
9.19.16 / 9.20 in favour of `dnssec-policy` [B1]. Migration of an already-signed
zone is a manual, one-time step: wait for any rollover in progress to finish,
make sure key files are `Private-key-format: v1.3`, and write a custom policy
that *matches the existing keys* (algorithm and length). If the policy does not
match, "the existing keys will be retired" - i.e. the migration itself becomes a
rollover [B1]. Early 9.16 releases had a bug where switching from
`auto-dnssec maintain` to `dnssec-policy` immediately replaced all keys without
a proper rollover [B5]. 9.16.33/9.18.7 added a check rejecting dnssec-policy
zones without `inline-signing` or dynamic DNS, which broke some configs on
upgrade [B4].

**Algorithm rollover (RSA -> ECDSA): automatic once on dnssec-policy, except the
DS step.** ARM: "if the key algorithm is changed, then a new key is generated
with the new algorithm, and the old algorithm is retired when the existing key's
lifetime ends" [B2]. KB: "After reconfiguring named, the corresponding zones will
introduce a new key and phase out the old keys" [B1]. ISC staff recommend this
over a hand-run multi-step process [B6]. Caveats in [B2]: "Rolling to a new
policy while another key rollover is already in progress is not yet supported,
and may result in unexpected behavior"; and "KSK and CSK rollovers require action
to be taken to submit a DS record to the parent." BIND waits for the operator to
confirm DS publication via `rndc dnssec -checkds ... published|withdrawn`, or
polls the parent itself if `parental-agents` / `checkds` is configured [B1][B3].
The double-signature (RFC 6781 4.1.4) phase timing is computed by the key state
machine; ARM says timings are lengthened if needed to avoid going bogus [B2].

**DS digest SHA-1 -> SHA-256.** `cds-digest-types` in dnssec-policy;
"The default is SHA-256 only" [B2]. BIND only controls the CDS it publishes; the
DS actually in the parent is set by registrar/registry (either manual submission
or a CDS-scanning parent). Not found: an ISC KB article specifically about
replacing an existing SHA-1 DS.

**NSEC3 -> 0 iterations, empty salt: automatic on dnssec-policy.** Defaults are
`nsec3param iterations 0 optout no salt-length 0` with a warning citing RFC 9276
[B2]; zero is the default since 9.17.20 [B7]. To change an existing zone,
"Just reload the server" (Mark Andrews, ISC) - the chain is rebuilt and the DS
is not affected [B8]. BIND builds a full new NSEC3 chain beside the old one,
then switches NSEC3PARAM and removes the old chain [B9]; one operator saw ~3
minutes of monitoring errors during this on a 40k-record zone (same thread).
Safety rails: 9.11.32 / 9.16.19 / 9.17.13+ refuse to sign with >150 iterations,
validators treat >150 as insecure, and 9.20 lowered the resolver threshold to 50
[B7]. Zones signed with old tools (dnssec-signzone) must be re-signed by hand.

**KeyTrap limits (resolver side).** Shipped as code fixes plus new options
`max-validations-per-fetch` (default 16) and
`max-validation-failures-per-fetch` (default 1), both marked "experimental"
[B2]; related `max-records-per-type` / `max-types-per-name` limits also present
[B2]. => automatic on upgrade, no config needed.

---

## 2. Knot DNS (CZ.NIC)

### Sources opened

- [K1] CZ.NIC, "Operation - DNSSEC key rollovers", Knot DNS 3.6.0
  documentation, accessed 2026-10-04.
  https://www.knot-dns.cz/docs/latest/html/operation.html
- [K2] CZ.NIC, "Configuration - Automatic DNSSEC signing / Zone signing",
  Knot DNS 3.6.0 documentation, accessed 2026-10-04.
  https://www.knot-dns.cz/docs/latest/html/configuration.html
- [K3] CZ.NIC, "Reference - policy section", Knot DNS 3.6.0 documentation.
  https://www.knot-dns.cz/docs/latest/html/reference.html
- [K4] CZ.NIC, "Migration" (per-version upgrade notes 2.4 -> 3.6), Knot DNS
  3.6.0 documentation. https://www.knot-dns.cz/docs/latest/html/migration.html

### Findings

**Algorithm rollover: fully automatic except DS confirmation.** "The algorithm
rollover starts when the policy algorithm field is updated to a different
value. ... It's also possible to change the algorithm and signing scheme in one
rollover." Only one rollover runs per zone at a time; a new one queues behind a
running one [K1]. "The ZSK rollover is performed with Pre-publish method, KSK
rollover uses Double-Signature scheme, as described in RFC 6781" [K1]; special
key states exist for algorithm rollover [K1]. Prerequisite: automatic key
management (not `manual: on`); "Enabling automatic key management with already
existing keys requires attention: Any key timers set to future timestamps are
automatically cleared" [K2]. Keys from BIND can be imported with
`keymgr import-bind` [K1].

**DS step.** Knot publishes CDS/CDNSKEY and "the user shall propagate them to the
parent. The server periodically checks for DS at the parent zone and when
positive, finishes the rollover" [K2]. Without a configured parent DS check, the
operator confirms with `knotc zone-ksk-submitted` [K1]. The double-DS method is
"only supported when performed manually" [K3].

**DS digest.** `cds-digest-type: sha256 | sha384`, default `sha256` [K3]; no SHA-1
option for CDS. Replacing an existing SHA-1 DS in the parent is outside Knot.

**NSEC3: automatic, and the one case where an upgrade changes existing zones.**
Defaults `nsec3-iterations: 0`, `nsec3-salt-length: 0` [K3]. The migration notes
say the 3.1 -> 3.2 upgrade lowered default `nsec3-iterations` to 0: "This change
may trigger complete NSEC3 chain reconstruction!"; and 3.4 -> 3.5 lowered default
`nsec3-salt-length` to 0: "If the option value is not explicitly set, zones that
rely on the default will be re-signed upon upgrade" [K4]. So zones that never set
the parameter explicitly follow the new default on upgrade; zones with an
explicit value do not. Re-signing is triggered by reload or salt change [K2]. 3.6:
max `nsec3-iterations` 256, zones with more are not loaded, and NSEC3PARAM can no
longer be changed by DDNS [K4]. Since 3.2 a notice is logged "if algorithm is
deprecated" [K4] - a warning, not an automatic rollover.

**KeyTrap.** Knot DNS is authoritative only; validator limits are in Knot
Resolver (section 6).

---

## 3. PowerDNS Authoritative

### Sources opened

- [P1] PowerDNS, "Algorithm Rollover" (How-to guide), PowerDNS Authoritative
  Server documentation, accessed 2026-10-04.
  https://doc.powerdns.com/authoritative/guides/algoroll.html
- [P2] PowerDNS, "KSK Rollover" (How-to guide), same docs.
  https://doc.powerdns.com/authoritative/guides/kskroll.html
- [P3] PowerDNS, "DNSSEC - Operational instructions", same docs.
  https://doc.powerdns.com/authoritative/dnssec/operational.html
- [P4] PowerDNS, "Settings" (default-ksk-algorithm, max-nsec3-iterations,
  default-publish-cds), same docs.
  https://doc.powerdns.com/authoritative/settings.html
- [P5] PowerDNS, "Upgrade Notes" (4.5.x to 4.6.0 section), same docs.
  https://doc.powerdns.com/authoritative/upgrading.html
- [P6] PowerDNS, "pdnsutil" manual page, same docs.
  https://doc.powerdns.com/authoritative/manpages/pdnsutil.1.html
- [P7] Nicola Tiling, "[Pdns-users] Migrate from zsk/ksk/rsa to csk/ecdsa",
  pdns-users mailing list, 2018-08-02.
  https://mailman.powerdns.com/pipermail/pdns-users/2018-August/025452.html

### Findings

**Algorithm rollover: manual, step by step.** No policy engine; the operator
runs each RFC 6781 phase by hand [P1]: (1) add new KSK+ZSK `active unpublished`
(`pdnsutil zone add-key ... ecdsa384`) so the zone is double-signed; (2) wait for
the max zone TTL, then `pdnsutil zone publish-key`; wait DNSKEY TTL; (3) submit
the new DS to the parent and ask for removal of the old one, wait old DS TTL;
(4) `unpublish-key` old keys, wait; (5) `deactivate-key`/`remove-key`. "For every
mutation to your zone (so, every step except updating DS in the parent), make
sure that your serial is bumped" [P1]. The KSK rollover guide is also manual
(double-signature scheme) [P2]. Users ask on the list how to sequence this
correctly [P7]. PowerDNS signs on the fly, so the double-signature phase is
cheap to produce but increases response size [P1].

**Defaults for new zones.** `default-ksk-algorithm` = `ecdsa256`,
`default-zsk-algorithm` empty (i.e. a single CSK-style key) [P4]. These only
affect `pdnsutil zone secure` / `add-key` - existing zones keep their keys.

**DS digest.** From 4.6.0, "pdnsutil zone show and pdnsutil zone export-ds no
longer emit SHA1 DS records, unless --verbose is in use" [P5]. CDS publication is
opt-in: `default-publish-cds` default empty (since 4.3.0) [P4]; per-zone
`zone set-publish-cds` [P6]. Replacing an existing SHA-1 DS at the parent is a
registrar action.

**NSEC3: one command, but manual per zone.** `pdnsutil zone set-nsec3 ZONE
'1 0 0 -'` [P3]. From 4.6.0 "the default NSEC3PARAM settings ... in pdnsutil are
now 1 0 0 - instead of 1 0 1 ab" - but this is the default for the command, not
applied to existing zones [P5]. `max-nsec3-iterations` default 100 ("Pre 4.5.0
the default was 500") [P4]. Because records are signed on the fly, the new chain
is served as soon as the metadata changes (rectify/serial bump for secondaries);
not found: an explicit PowerDNS statement on rectify needs after `set-nsec3`.
Warning: do not switch NSEC<->NSEC3 for algorithms 5/6/7 [P3][P6].

**KeyTrap.** Not applicable to the authoritative server (see Recursor, section 6).

---

## 4. OpenDNSSEC (NLnet Labs)

### Sources opened

- [O1] OpenDNSSEC, "How-to's" (incl. "Change the signing algorithm"),
  opendnssec.readthedocs.io, accessed 2026-10-04.
  https://opendnssec.readthedocs.io/en/latest/howto/
- [O2] OpenDNSSEC, "kasp.xml" configuration reference, same site.
  https://opendnssec.readthedocs.io/en/latest/configuration/kaspxml/
- [O3] OpenDNSSEC, "conf.xml" configuration reference (DelegationSignerSubmit
  Command), same site.
  https://opendnssec.readthedocs.io/en/latest/configuration/confxml/
- [O4] Håvard Eidnes, "[Opendnssec-user] Changing policy for some domains",
  opendnssec-user list, 2021-04-30.
  https://lists.opendnssec.org/pipermail/opendnssec-user/2021-April/004644.html
- [O5] Berry van Halderen (NLnet Labs), reply in same thread, 2021-04-30.
  https://lists.opendnssec.org/pipermail/opendnssec-user/2021-April/004645.html
- [O6] Berry van Halderen (NLnet Labs), reply in same thread, 2021-04-20.
  https://lists.opendnssec.org/pipermail/opendnssec-user/2021-April/004640.html

### Findings

**Algorithm rollover: policy-driven ("automatic") but slow and opaque.**
"Changing the algorithm is no different than changing other policy parameters.
Change the <Algorithm> field in the KASP (make sure to do this for both KSK and
ZSK) and run policy import": `ods-enforcer policy import; ods-enforcer enforce`
[O1]. Alternative: new policy + `ods-enforcer zone set-policy` per zone [O4].
In practice (operator at Uninett, RSA 8 -> ECDSA 13) the new KSK "sits in the
zone" in publish state and the operator wondered whether a manual
`ods-enforcer key rollover` was needed [O4]; NLnet Labs replied it was "still
waiting for a normal rollover period" governed by TTLs / publish safety, and that
both key sets being present is expected because "an algorithm roll is different
from a normal roll and need to be kept in both until the roll is complete" [O5][O6].
`<ManualRollover/>` in KASP makes rollovers operator-initiated [O2].

**DS step: semi-automatic at best.** `DelegationSignerSubmitCommand` can feed the
new DNSKEYs to a script, but "Remember that the ods-enforcer key ds-seen must be
given in order to complete the rollover. This should only be done when the new
DS RRs are available on the parents public nameservers" [O3]. So every KSK /
algorithm roll needs an operator (or external script) to confirm DS.

**DS digest.** Not found in the OpenDNSSEC docs opened: no setting for DS/CDS
digest type; digest choice is effectively made by whoever creates the DS (script
or registrar).

**NSEC3.** Parameters (`<Iterations>`, `<Salt length>`, `<Resalt>`) live in
kasp.xml; change = edit + `policy import` [O2][O1]. Notably the reference
example in the docs still shows `<Iterations>5</Iterations>`,
`<Salt length="8"/>` and RSA (algorithm 8, 2048/1024) keys [O2] - i.e. the
documentation itself predates RFC 9276. Not found: documentation of how the
signer transitions an existing chain when iterations change.

**KeyTrap.** Not applicable (signer only).

---

## 5. NSD (NLnet Labs)

### Sources opened

- [N1] Jan-Piet Mens, "DNSSEC with NLnetLabs' LDNS and NSD", jpmens.net (blog),
  2022-11-06. https://jpmens.net/2022/11/06/dnssec-with-nlnetlabs-ldns-and-nsd/
- [N2] "NSD and DNSSEC signature refreshing and ZSK rotation", NLnet Labs
  community forum thread (contributors incl. Paul Wouters), 2018-02-15.
  https://community.nlnetlabs.nl/t/nsd-and-dnssec-signature-refreshing-and-zsk-rotation/2071

### Findings

"NSD isn't a signer: it requires other utilities to actually sign zones which it
can then serve" [N1]; "You need opendnssec or another tool that handles key
management and signing. nsd just serves the dns data" [N2]. So for NSD every one
of the four migrations is done in the *external signer* (OpenDNSSEC,
ldns-signzone, dnssec-signzone, Knot/BIND as hidden primary). With plain
`ldns-signzone`, rollovers are fully manual (keys generated and swapped by the
operator / scripts). `ldns-signzone -n` now produces RFC 9276-compliant NSEC3
(SHA-1, 0 extra iterations, empty salt, no opt-out) [N1]. An NSD upgrade alone
changes nothing about an existing zone's DNSSEC parameters. KeyTrap: n/a.

---

## 6. Resolvers: KeyTrap-era limits (BIND, Unbound, Knot Resolver, PowerDNS Recursor)

### Sources opened

- [R1] ISC, "CVE-2023-50387: KeyTrap - Extreme CPU consumption in DNSSEC
  validator", ISC KB, 2024-02-13. https://kb.isc.org/docs/cve-2023-50387
- [R2] NLnet Labs, "Two DNSSEC Validation Vulnerabilities in Unbound
  (CVE-2023-50387 and CVE-2023-50868)", advisory text.
  https://nlnetlabs.nl/downloads/unbound/CVE-2023-50387_CVE-2023-50868.txt
- [R3] PowerDNS, "PowerDNS Security Advisory 2024-01: Crafted DNSSEC records in
  a zone can lead to a denial of service in Recursor", 2024-02-13.
  https://docs.powerdns.com/recursor/security-advisories/powerdns-advisory-2024-01.html
- [R4] CZ.NIC, "Knot Resolver 5.7.1 released", knot-resolver.cz, 2024-02-13.
  https://www.knot-resolver.cz/2024-02-13-knot-resolver-5.7.1.html
- [B2] (BIND ARM, see above) for `max-validations-per-fetch` etc.

### Findings

All four vendors shipped KeyTrap / NSEC3-CPU fixes on the coordinated date
(2024-02-13) as **code changes that take effect on upgrade with no configuration**:

| Resolver | Fixed versions | Operator action | Source |
|---|---|---|---|
| BIND 9 | 9.16.48, 9.18.24, 9.19.21 | upgrade only; workaround = disable validation (discouraged). Later tunables `max-validations-per-fetch` (16) / `max-validation-failures-per-fetch` (1), experimental | [R1][B2] |
| Unbound | 1.19.1 | upgrade only; "suspension on DNSSEC response validations that seem to require more attempts than Unbound is willing to make" | [R2] |
| Knot Resolver | 5.7.1 (6.0.6 early-access also announced, per release listing; not re-verified) | upgrade only; limits crypto-validations per packet; NSEC3 iteration limit 150 -> 50, salt-length limit, max 8 NSEC3 records per answer | [R4] |
| PowerDNS Recursor | 4.8.6, 4.9.3, 5.0.2 | upgrade only; workaround `dnssec=off` / `process-no-validate` | [R3] |

So the KeyTrap migration is entirely a *patch-deployment* problem, not a
configuration problem; the relevant question becomes field patch latency
(section 7).

---

## 7. How fast DNS software is updated in the field

### Sources opened

- [F1] Marc Kührer, Thomas Hupperich, Jonas Bushart, Christian Rossow,
  Thorsten Holz, "Going Wild: Large-Scale Classification of Open DNS
  Resolvers", ACM Internet Measurement Conference (IMC) 2015.
  https://christian-rossow.de/publications/goingwild-imc2015.pdf

### Findings

**[F1] CHAOS version.bind / version.server scan, 2014-12-17, IPv4 open
resolvers.** 19,925,818 responders; 42.7% returned REFUSED/SERVFAIL, 4.6% empty,
18.8% a fake string - "two thirds of the DNS resolvers did not leak software
details". For the 6,753,748 (33.9%) that did, 60.2% were BIND. The top version
was BIND 9.8.2 at 19.8% (released Apr 2012, deprecated May 2012, i.e. ~2.5 years
past deprecation at scan time); BIND 9.3.6 (released 2008, deprecated Jan 2009)
was 8.9%. "all Top 10 software versions are susceptible to DoS attacks that can
crash the operated DNS server software". Caveat: open resolvers skew to CPE /
embedded devices (>60% routers/modems/gateways per the paper), so this is the
long tail, not managed authoritative servers. It cites Takano et al. 2013
("A Measurement Study of Open Resolvers and DNS Server Version", Internet
Conference) as earlier CHAOS work - not opened.

- [F2] Bryan Bretts, "Survey: One DNS server in 10 is 'trivially vulnerable'",
  Computerworld, 2008-11-10 (reporting Infoblox's annual DNS survey by Cricket
  Liu). https://www.computerworld.com/article/1361271/survey-one-dns-server-in-10-is-trivially-vulnerable.html
- [F3] Frederic Cambus, "Fingerprinting DNS servers authoritative for the top 1
  million domains", cambus.net (blog), 2014-11-27.
  https://www.cambus.net/fingerprinting-dns-servers-authoritative-for-the-top-1-million-domains/
- [F4] Sam Bowne, "DNS Version Scan", samsclass.info (course project page),
  2013-10-06. https://samsclass.info/40/proj/bind-versions.htm
- [F5] Cordian A. Daniluk, Yevheniya Nosyk, Andrzej Duda, Maciej Korczyński,
  "Zeros Are Heroes: NSEC3 Parameter Settings in the Wild", APNIC Blog,
  2024-12-12 (summary of their peer-reviewed paper; also on RIPE Labs).
  https://blog.apnic.net/2024/12/12/zeros-are-heroes-nsec3-parameter-settings-in-the-wild/
  and https://labs.ripe.net/author/cordian-daniluk/zeros-are-heroes-nsec3-parameter-settings-in-the-wild/
- [F6] Xiang Li, Yuqi Qiu (Nankai University), "Heads-up Talk: Measurement of
  Systemic DNS Resolver Vulnerabilities (Informing Six DNSOP I-Ds)", IETF 125
  MAPRG slides, March 2026.
  https://datatracker.ietf.org/meeting/125/materials/slides-125-maprg-heads-up-talk-measurement-of-systemic-dns-resolver-vulnerabilities-informing-six-dnsop-i-ds

**[F2] Kaminsky aftermath (2008).** Infoblox estimated ~11.9M name servers, >40%
open recursive, and "of those, a quarter were not patched" ~4 months after the
July 2008 disclosure -> ~1.3M "trivially vulnerable" servers. Trade-press
reporting of a vendor survey, not peer-reviewed.

**[F3] fpdns on authoritative NS of Alexa top 1M (2014).** Most frequent
identified: NSD 3.1.0-3.2.8 (12,046 IPs), Windows DNS 2003 (6,373), TinyDNS 1.05
(5,199); 220,751 "No match found". The author notes BIND "has totally
disappeared" from results, i.e. fpdns's signature table was outdated - a warning
that behavioural fingerprinting decays without maintenance.

**[F4] version.bind on NS of Moz top 500 (2013).** 405 servers, 91 disclosed a
BIND version; oldest BIND 8.4.7; many 9.x branches already unsupported by ISC.
Small, informal sample.

**[F5] RFC 9276 enforcement as a proxy for resolver update state (2024).**
112K open + 1.9K closed validators: 59.9% treat high-iteration NSEC3 as insecure
(RFC 9276 item 6), 18.4% SERVFAIL (item 8). The most common threshold is 150
("major resolvers ... updated in 2021"), then 100; 50 "coincides with patches
for CVE-2023-50868". The share still on 150 rather than 50 roughly indicates
validators not yet on post-KeyTrap releases (exact split not given in the blog
summaries opened). Also: <18% of open resolvers send EDE INFO-CODE 27.
Domain side: 87.8% of 15.5M NSEC3 domains do not follow RFC 9276.

**[F6] Nankai group, IETF 125 (2026).** Summarises their attack papers; the one
patch-persistence number is PHOENIX DOMAIN (NDSS'23): of 210K resolvers ">25%
still resolve after 1 month" - this is about revoked-domain persistence,
not about software patching, so weak evidence for patch latency. Not used.

- [F7] The Measurement Factory (commissioned by Infoblox), "DNS Survey: October
  2008", dns.measurement-factory.com, 2008.
  http://dns.measurement-factory.com/surveys/200810.html
- [F8] Moritz Müller, Matthew Thomas, Duane Wessels, Wes Hardaker, Taejoong
  Chung, Willem Toorop, Roland van Rijswijk-Deij, "Roll, Roll, Roll your Root: A
  Comprehensive Analysis of the First Ever DNSSEC Root KSK Rollover", ACM IMC
  2019. Author copy: https://par.nsf.gov/servlets/purl/10170347
- [F9] Moritz Müller, Taejoong Chung, Roland van Rijswijk-Deij, Alan Mislove,
  "Rolling with Confidence: Managing the Complexity of DNSSEC Operations",
  RIPE 76 presentation, 2018-05-16.
  https://ripe76.ripe.net/presentations/48-RIPE76_v01.pdf

**[F7] fpdns + version.bind, Oct 2008.** Dataset II (one authoritative NS for
each of 1M random .com/.net domains): BIND 58.65% of servers; of these, the
"9.2.3rc1 -- 9.4.0a0" fpdns bucket was 46.44% of all servers; BIND 8 ranges
together ~7.7% (0.49% + 1% + 6.18%) and BIND 4.9.x 0.28% - BIND 4 and 8 were
long unsupported by then; the then-current 9.5 was 2.49%. Unknown/no match
~20-32%. This is the clearest *authoritative-side* long-tail number found.

**[F8] Root KSK rollover, 2017-2019 (trust-anchor update as a proxy for
"does validator software/config get updated").** After the 30-day RFC 5011
hold-down "some 8% of signalers still do not report having KSK-2017", which
caused ICANN to postpone the roll in Sept 2017; "As late as August 2019, around
1% of signalers still report only having KSK-2010". Also documents resolver
software bugs (BIND behaviour without a valid trust anchor) producing excess
root traffic.

**[F9] Algorithm rollover practice (.se, RSA/SHA-1 -> RSA/SHA-256).** Shows the
RFC 6781 algorithm-rollover stages, that timing errors cause validation failures
("the new ZSK wasn't pre-published long enough" -> "validation errors"), and that
the "conservative" rollover (pre-signing before publishing DNSKEY, needed for
some old Unbound validators that treat missing per-algorithm signatures as a
downgrade) was in practice unnecessary: only 6 of 10,000 RIPE Atlas probes
failed. Conclusion slide: ".se rollover was successful", "Take your time".

### Not found (field-update)

- A peer-reviewed measurement of **patch latency after a specific BIND /
  Unbound / Knot Resolver / PowerDNS Recursor CVE** (time-to-patch curve) -
  not found. KeyTrap papers report vendor patch dates, not field uptake.
- A recent (2020+) Internet-wide **version.bind census of authoritative
  servers** with EOL shares - not found among sources I could open (an ACM
  EuroSec 2026 EoL-software paper exists but its RIPE 89 slides cover web
  servers, not DNS).
- A July 2015 claim that BIND made up 81% of 90,000+ servers, mostly pre-2010
  code (seen in a search snippet from a St Cloud State thesis on CVE-2015-5477) -
  source returned 403, **not verified**, do not cite.

---

## 8. Synthesis

### 8.1 Program x migration matrix (existing signed zone / running resolver)

Legend: **Auto** = change config (or upgrade) and the software completes it
safely; **Partly** = software automates the zone side but a parent/registrar
step or confirmation is needed; **Manual** = operator executes each step;
**n/a** = not that program's job.

| Program | RSA -> ECDSA algorithm roll | DS SHA-1 -> SHA-256 | NSEC3 -> 0 iter, empty salt | KeyTrap limits |
|---|---|---|---|---|
| BIND 9 (dnssec-policy) | Partly: edit policy, reconfig; new key + double-sign automatic; DS submit + `rndc dnssec -checkds` or `parental-agents` [B1][B2][B3]. Precondition: manual one-off migration from auto-dnssec [B1][B5] | Partly: CDS SHA-256 only by default (`cds-digest-types`) [B2]; parent DS change is registrar-side | Auto: edit `nsec3param`, reload; chain rebuilt beside old one [B2][B8][B9] | Auto on upgrade (9.16.48/9.18.24/9.19.21) [R1]; tunables exist [B2] |
| BIND 9 (dnssec-signzone / legacy) | Manual (operator re-signs; ISC recommends moving to dnssec-policy) [B6] | Manual | Manual re-sign | (same binary as above) |
| Knot DNS | Partly: change `algorithm` in policy -> automatic algorithm rollover; DS via CDS + parent DS check or `knotc zone-ksk-submitted` [K1][K2] | Partly: `cds-digest-type` default sha256 [K3]; parent DS registrar-side | Auto, even on upgrade for zones relying on defaults (3.2 iterations, 3.5 salt) [K4] | n/a (authoritative) |
| Knot Resolver | n/a | n/a | n/a (validator limit 150 -> 50 automatic on upgrade) [R4] | Auto on upgrade (5.7.1) [R4] |
| NSD | Manual / depends on external signer [N1][N2] | Manual (external) | Manual (external signer; `ldns-signzone -n` now RFC 9276 defaults) [N1] | n/a |
| OpenDNSSEC | Partly: edit kasp.xml `<Algorithm>`, `policy import`, `enforce`; timing slow/opaque [O1][O4][O5] | Manual: `ods-enforcer key ds-seen` required; optional submit script [O3]; no digest setting found | Partly/unclear: kasp.xml change + policy import; transition behaviour not documented [O2] | n/a |
| PowerDNS Authoritative | Manual: 6-phase pdnsutil procedure, serial bumps, TTL waits [P1] | Partly: `pdnsutil` stops showing SHA-1 DS since 4.6 [P5]; CDS opt-in [P4]; parent change registrar-side | Manual per zone but one command `pdnsutil zone set-nsec3 Z '1 0 0 -'` [P3]; 4.6 changed only the command default [P5] | n/a |
| PowerDNS Recursor | n/a | n/a | n/a | Auto on upgrade (4.8.6/4.9.3/5.0.2) [R3] |
| Unbound | n/a | n/a | n/a | Auto on upgrade (1.19.1) [R2] |

### 8.2 Takeaways

1. **Software-side effort has collapsed for policy-based signers.** On BIND
   dnssec-policy and Knot DNS, an RSA->ECDSA roll or an NSEC3 change is a
   one-line config edit; the RFC 6781 timing (double signatures, TTL waits) is
   computed by a key state machine [B2][K1]. PowerDNS and plain-signer/NSD
   setups still require the operator to run the RFC 6781 steps by hand [P1][N1].
2. **The residual step is almost always the parent.** Every algorithm or KSK
   roll stops at "submit DS and confirm" unless CDS scanning by the parent or
   automated DS checks (`parental-agents`, Knot submission check, OpenDNSSEC
   `ds-seen`) are wired up [B1][K1][O3]. The DS digest change in particular is
   not something any of the eight programs can complete alone - it is a
   registrar/registry action.
3. **"Upgrade does not migrate" is mostly true, with one documented exception.**
   New defaults are for new keys/zones (PowerDNS [P4][P5], BIND policy note
   [B2]), except that Knot DNS re-signs NSEC3 zones that relied on the default
   when the default changes (3.2, 3.5) [K4]. Existing algorithms are never
   switched by an upgrade; Knot only logs a deprecation notice [K4].
4. **Getting onto the automation is the hidden one-off cost.** BIND's
   auto-dnssec -> dnssec-policy step had a key-replacement bug [B5], a config
   breaking change [B4], and a mismatch rule that turns migration into a
   rollover [B1]; OpenDNSSEC users find algorithm rolls slow and hard to
   interpret [O4][O5]; its own reference config still shows RSA and
   iterations 5 [O2].
5. **Resolver-side recommendations are purely patch deployment, and the field
   is slow.** KeyTrap and NSEC3-iteration limits need no config [R1]-[R4], so
   adoption equals upgrade rate. Field evidence: ~25% of open recursive
   servers unpatched ~4 months after Kaminsky [F2]; ~20% of version-revealing
   open resolvers on a BIND release ~2.5 years past deprecation in 2014 [F1];
   ~8% of validators missed the new root KSK after hold-down and ~1% still in
   2019 [F8]; in 2024 the most common validator NSEC3 threshold was still the
   2021-era 150 rather than the post-KeyTrap 50 [F5].

### 8.3 Gaps

- No peer-reviewed time-to-patch curve for a DNS-software CVE (BIND,
  Unbound, Knot Resolver, PowerDNS Recursor) was found.
- No recent (2020+) version census of *authoritative* servers or signers;
  version.bind hiding (~2/3 of open resolvers in 2014 [F1]) and stale fpdns
  signatures [F3] make this hard.
- Not found: vendor KB articles specifically on replacing a SHA-1 DS on an
  existing delegation; ISC / CZ.NIC / PowerDNS docs only cover the CDS digest.
- Not found: OpenDNSSEC documentation on NSEC3 parameter transition for an
  existing zone, or a DS/CDS digest setting.
- Not found: explicit PowerDNS statement on rectify/serial requirements after
  `set-nsec3` on a live zone.
- Unverified: whether BIND's pre-9.17.20 dnssec-policy NSEC3 defaults were
  non-zero (i.e. whether a BIND upgrade, like Knot's, rebuilds chains for zones
  using default nsec3param).
