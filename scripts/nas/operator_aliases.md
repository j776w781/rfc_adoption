# Operator alias table: evidence (checked 2026-12-27)

## aws-route53
- ns-2048.awsdns-64.com, ns-2048.awsdns-64.net (also ns-2049.awsdns-65.net), ns-2050.awsdns-66.org, ns-2051.awsdns-67.co.uk
  - folded: awsdns-#.com awsdns-#.net awsdns-#.org awsdns-#.co.uk
  - https://docs.aws.amazon.com/Route53/latest/DeveloperGuide/SOA-NSrecords.html

## azure-dns
- ns1-37.azure-dns.com, ns2-37.azure-dns.net, ns3-37.azure-dns.org, ns4-37.azure-dns.info
  - folded: azure-dns.com azure-dns.net azure-dns.org azure-dns.info
  - https://learn.microsoft.com/en-us/azure/dns/dns-delegate-domain-azure-dns

## ultradns
- PDNS1.ULTRADNS.NET, PDNS2.ULTRADNS.NET, udns1.ultradns.net, udns2.ultradns.net
  - folded: ultradns.net
  - https://ultra-portalstatic.ultradns.com/static/docs/REST-API_User_Guide.pdf
- pdns196.ultradns.com (given as an example pool name server)
  - folded: ultradns.com
  - https://www.digicert.com/blog/vercaras-response-to-the-sitting-ducks-domain-hijack-vulnerability

## hetzner
- hydrogen.ns.hetzner.com, oxygen.ns.hetzner.com, helium.ns.hetzner.de, ns1.your-server.de, ns1.first-ns.de, robotns2.second-ns.de, robotns3.second-ns.com, ns.second-ns.com, ns3.second-ns.de
  - folded: hetzner.com hetzner.de your-server.de first-ns.de second-ns.de second-ns.com
  - https://docs.hetzner.com/dns-console/dns/general/authoritative-name-servers/

## ovh
- nsXX.ovh.net, dnsXX.ovh.net, nsXX.ovh.ca, dnsXX.ovh.ca, ns200.anycast.me, dns200.anycast.me
  - folded: ovh.net ovh.ca anycast.me
  - https://docs.ovhcloud.com/en/guides/web-cloud/domains/dns-server-edit.md

## cloudflare
- 'Standard nameservers are hosted on ns.cloudflare.com'; 'Advanced nameservers are hosted on foundationdns.com, foundationdns.net, and foundationdns.org'
  - folded: cloudflare.com foundationdns.com foundationdns.net foundationdns.org
  - https://developers.cloudflare.com/dns/nameservers/index.md

## dnsimple
- ns1.dnsimple-edge.com, ns2.dnsimple-edge.net, ns3.dnsimple-edge.io, ns4.dnsimple-edge.org; legacy ns1-ns4.dnsimple.com
  - folded: dnsimple.com dnsimple-edge.com dnsimple-edge.net dnsimple-edge.io dnsimple-edge.org
  - https://support.dnsimple.com/articles/dnsimple-nameservers/

## ionos
- ns1ZZZ.ui-dns.de, ns1ZZZ.ui-dns.biz, ns1ZZZ.ui-dns.org, ns1ZZZ.ui-dns.com
  - folded: ui-dns.de ui-dns.biz ui-dns.org ui-dns.com
  - https://www.ionos.com/help/domains/glossary-important-terms-and-topics-explained/name-server/

## akamai
- a1-98.akam.net, n3-a1.aka-ns.net
  - folded: akam.net aka-ns.net
  - https://techdocs.akamai.com/edge-dns/docs/about-label-aware-delegation.md

## zone-ee
- ns.zone.eu, ns2.zone.ee, ns3.zonedata.net (NS records of an example zone in Zone's help article)
  - folded: zone.eu zone.ee zonedata.net
  - https://www.zone.ee/help/en/kb/nameserver-zone-file/

## radicenter
- ns1.radicenter.com, ns2.radicenter.eu, ns3.radicenter.ee, ns4.radicenter.fi
  - folded: radicenter.com radicenter.eu radicenter.ee radicenter.fi
  - https://www.radicenter.eu/?p=4500

## namecheap
- dns1/dns2.registrar-servers.com (default), dns1/dns2.namecheaphosting.com (shared hosting)
  - folded: registrar-servers.com namecheaphosting.com
  - https://www.namecheap.com/support/knowledgebase/article.aspx/9434/10/using-default-nameservers-vs-hosting-nameservers/

## hostinger
- ns1.dns-parking.com, ns2.dns-parking.com, pixel.dns-parking.com
  - folded: dns-parking.com
  - https://www.hostinger.com/support/8671230-how-to-look-up-domain-nameservers-at-hostinger/
- pixel.ns.hostinger.com, byte.ns.hostinger.com
  - folded: hostinger.com
  - https://www.hostinger.com/support/how-to-fix-dns-issue-at-hostinger/

## simply
- ns1.simply.com (in the control-panel illustration)
  - folded: simply.com
  - https://www.simply.com/en/domains/
- ns1.unoeuro.com, ns2.unoeuro.com ('vores navneservere'; 2011 post, UnoEuro is Simply's former name)
  - folded: unoeuro.com
  - https://blog.simply.com/2011/ipv6-pa-navneservere/

## desec
- ns1.desec.io., ns2.desec.org.
  - folded: desec.io desec.org
  - https://desec.readthedocs.io/en/latest/dns/domains.html

## gcore
- ns1.gcorelabs.net, ns2.gcdn.services
  - folded: gcorelabs.net gcdn.services
  - https://gcore.com/docs/dns/manage-a-dns-zone.md

## Not verified / left out
Missing domains of included brands
- ultradns.org, ultradns.biz, ultradns.info, ultradns.co.uk: no page I could fetch lists them. A search snippet of Vercara's support site (dns.ultraproducts.support, articles 4411985190043 / 4411984729115) says pdns3/4 are .org, pdns5 .info, pdns6 .co.uk, but the site returns HTTP 403. Open in a browser; .biz was not seen even there.
- infomaniak.ch: Infomaniak FAQ 2026 shows only nsXX.infomaniak.com / ns1.infomaniak.com; .ch seen only on third-party lookups. So infomaniak has no row (one verified domain).

Brands with no row
- Single NS domain on the provider pages seen: google cloud dns (googledomains.com; https://cloud.google.com/dns/docs/update-name-servers), hostpoint (hostpoint.ch, search result only), loopia (loopia.se), cloudns (cloudns.net), gandi (gandi.net), hosttech (only ns1.hosttech.eu quoted; hosttech.ch third-party only).
- squarespace: https://support.squarespace.com/hc/en-us/articles/4404183898125 lists .squarespacedns.com, .googledomains.com, .nsone.net, .systemdns.com. The last three are other operators' domains, so merging them would be wrong; squarespacedns.com alone needs no row.
- ns1: nsone.net only seen; not checked on NS1's own pages.
- oracle/dyn: Oracle tutorial shows ns1/ns4.p201.dns.oraclecloud.net; dynect.net not verified (help.dyn.com fails TLS verification), and merging the two brands is not backed by a page I read.
- dns made easy / constellix (DigiCert): only dnsmadeeasy.com seen on a provider page; constellix domains not verified.
- strato, one.com, wix, domeneshop, binero, glesys: no multi-domain list found on a provider page (strato, binero, glesys: third-party records only; one.com, wix, domeneshop: not fetched).
- elkdata / veebimajutus.ee: ns.elkdata.ee, ns2.elkdata.ee, ns3.elkdata.net seen only on third-party records. Likely multi-domain; worth a manual check.
- Not checked: godaddy, cyon, green.ch, swizzonic, metanet, swisscom, csc, markmonitor, network solutions, lumen, comcast, verisign.

## Caveats
- googledomains.com and nsone.net are also used by Squarespace-managed domains.
- simply/unoeuro rests on a 2011 post; zone-ee on an example zone file.
- hetzner and akamai include legacy name-server domains.

## UltraDNS, completed 2026-12-27 (second search)

The live support site refuses automated fetches, so the provider's own article was read from the Wayback Machine:
"What are the PDNS1-6 name servers in IPv6?" (https://web.archive.org/web/20250709225345/https://dns.ultraproducts.support/hc/en-us/articles/4411985190043-What-are-the-PDNS1-6-name-servers-in-IPv6; a second article, 4410705429659, snapshot 2025-08-14, lists the same six):
pdns1 and pdns2 on ultradns.net, pdns3 and pdns4 on ultradns.org, pdns5 on ultradns.info, pdns6 on ultradns.co.uk.
The UltraDNS2 Quick Start Guide (https://docs.ultradns.com) lists ns100.ultradns2.com and ns100.ultradns2.org; the MSP user guide lists udns1/udns2 on ultradns.net.
RDAP (https://rdap.cscglobal.com/dbs/rdap-api/v1/domain/<domain>) gives "Vercara, LLC" as registrant of every domain added. ultradns.biz is added on weaker evidence: Vercara-registered, with pdns196 hosts in the provider's own delegation, but no document names it as a customer name-server domain.
Digit folding makes ultradns2.com and ultradns2.org the folded keys ultradns#.com and ultradns#.org.
Not added: ultradns2.net, ultradns2.biz, ultradns2.co.uk, ultradns.us (Vercara-registered, no name-server host named), ultradns2.info (registrant CSC), ultradns.ca, ultradns.eu (not shown to be the provider's).
Limit: these are the 2025 and current name-server sets; earlier years may have used others.
