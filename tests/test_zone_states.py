"""scripts/nas/zone_states.py, the host job for definition v1.7 (definition_council/26_definitions_v1.7.md).

- The key rebuild is checked against the worked example of RFC 4034 section 5.4.
- A synthetic day carries one domain per state and per broken sub-line, the probe cases and the CDS classes.
- The real .gov day of 2026-07-22 (C.1, C.3, C.4 of v1.7) is reproduced when its file is on this machine;
  it is not in the repo because it carries domain names. Set ZONE_STATES_GOV_DAY to its path to run it.
- The end-to-end run checks that no measured domain name reaches the export.
"""
from __future__ import annotations

import base64
import hashlib
import importlib.util
import os
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("zone_states", ROOT / "scripts/nas/zone_states.py")
z = importlib.util.module_from_spec(spec)
spec.loader.exec_module(z)

# RFC 4034 section 5.4: dskey.example.com. DNSKEY 256 3 5 (...) ; key id = 60485
RFC_KEY = base64.b64decode(
    "AQOeiiR0GOMYkDshWoSKz9XzfwJr1AYtsmx3TGkJaNXVbfi/2pHm822aJ5iI9BMzNXxeYCmZDRD99WYwYqUSdjMmmAphXdvx"
    "egXd/M5+X7OrzKBaMbCVdFLUUh6DhweJBjEVv5f2wwjM9XzcnOf+EPbtG9DMBmADjFDc2w/rljwvFw==")
RFC_DS = "2bb183af5f22588179a53b0a98631fad1a292118"
E, N = RFC_KEY[1:2].hex(), RFC_KEY[2:].hex()          # first byte = exponent length (1)
T = 1_700_000_000
GOV_DAY = Path(os.environ.get(
    "ZONE_STATES_GOV_DAY", ROOT.parent / "rfc-classification/pcap_rfc_prototype/.openintel-cache/"
    "part-00006-1df4e9ae-c9c3-442e-a9b2-48a57634e888.c000.gz.parquet"))


def test_rfc4034_example():
    rd = z.key_rdata(256, 3, 5, E, N, None, None, None)
    assert z.key_tag(rd) == 60485
    assert hashlib.sha1(z.wire_name("dskey.example.com.") + rd).hexdigest() == RFC_DS


def test_serial_arithmetic():
    assert z.serial_le(10, 20) and not z.serial_le(20, 10)
    assert z.serial_le(2**32 - 5, 3)                  # wraps: 3 is "after" 2**32 - 5
    assert z.serial_le(7, 7)


def test_snapshot_day_order_and_completeness():
    counts = {f"2024-05-{d:02d}": 100 for d in range(1, 32)}
    counts["2024-05-15"] = 85                           # below 90% of the month's largest count
    counts["2024-05-14"] = 89
    counts["2024-05-20"] = 100
    assert z.snapshot_day(counts, "2024-05", 0.90) == "2024-05-16"   # order 15, 14, 16, ...
    assert z.snapshot_day(counts, "2024-05", 0.80) == "2024-05-15"
    assert z.snapshot_day(counts, "2024-05", 0.95) == "2024-05-16"
    assert z.snapshot_day({"2024-06-30": 5}, "2024-06", 0.90) == "2024-06-30"   # the busiest day qualifies
    assert z.snapshot_day({}, "2024-06", 0.90) is None


def test_registrable_domain_and_operator_keys():
    psl = z.load_psl()
    assert z.registrable("ns-12.awsdns-34.co.uk.", psl) == "awsdns-34.co.uk"
    assert z.registrable("ns1.op-a.net.", psl) == "op-a.net"
    assert z.registrable("net.", psl) == "net"
    assert z.fold("awsdns-34.co.uk") == "awsdns-#.co.uk"
    aliases = {"awsdns-#.co.uk": "aws", "awsdns-#.com": "aws"}
    assert z.operator_of("ns-1.awsdns-02.com.", "shop.x.", psl, aliases) == ("aws", "awsdns-02.com")
    assert z.operator_of("ns1.shop.x.", "shop.x.", psl, aliases)[0] == "self-hosted"
    assert z.operator_of("shop.x.", "shop.x.", psl, aliases)[0] == "self-hosted"


def test_set_label_needs_every_member_named():
    served = {"op-a.net": 3, "op-b.org": 2}
    assert z.set_label("op-a.net", served, 3) == "op-a.net"
    assert z.set_label("op-a.net+op-b.org", served, 3) == "other"
    assert z.set_label("op-a.net+self-hosted", served, 3) == "op-a.net+self-hosted"
    assert z.set_label("op-b.org", served, 2) == "op-b.org"


def test_cds_classes():
    D, DK = ("cds", 0, 0, 0, "00"), ("cdnskey", 0, 3, 0, "00")      # RFC 8078 delete form, erratum 5049
    ordinary, ordinary_k = ("cds", 1, 8, 2, "ab"), ("cdnskey", 257, 3, 8, "ab")
    c = z.cds_class
    assert c([], "empty", [], "empty") == "none"
    assert c([ordinary], "records", [], "empty") == "ordinary"
    assert c([ordinary], "records", [ordinary_k], "records") == "ordinary"
    assert c([D], "records", [], "empty") == "delete"
    assert c([D], "records", [DK], "records") == "delete"
    assert c([D, ordinary], "records", [], "empty") == "conflicting"          # a set mixing the forms
    assert c([("cds", 5, 0, 2, "ab")], "records", [], "empty") == "conflicting"   # algorithm 0, other form
    assert c([D], "records", [ordinary_k], "records") == "conflicting"       # delete beside ordinary
    assert c([D, ordinary], "records", [], "error") == "conflicting"        # stays so, whatever failed
    assert c([D], "records", [], "error") == "unknown"
    assert c([], "error", [], "empty") == "unknown"
    assert c([ordinary], "records", [], "error") == "unknown"


def _synthetic_day(tmp: Path, name: str = "day.parquet") -> list[str]:
    rows = []

    def add(q, qt, **kw):
        rows.append(dict(query_name=q, query_type=qt, status_code=kw.pop("status_code", 0),
                         timestamp=kw.pop("timestamp", T * 1000), **kw))

    def rd(flags=256, alg=8):
        return z.key_rdata(flags, 3, alg, E, N, None, None, None)

    def key(d, flags=256, alg=8):
        add(d, "DNSKEY", response_type="DNSKEY", response_name=d, dnskey_flags=flags, dnskey_protocol=3,
            dnskey_algorithm=alg, dnskey_pk_rsa_e=E, dnskey_pk_rsa_n=N)

    def sig(d, flags=256, alg=8, inc=T - 10, exp=T + 10, signer=None):
        add(d, "DNSKEY", response_type="RRSIG", response_name=d, rrsig_type_covered="DNSKEY",
            rrsig_key_tag=z.key_tag(rd(flags, alg)), rrsig_algorithm=alg, rrsig_labels=2,
            rrsig_signer_name=signer or d, rrsig_signature_inception=inc, rrsig_signature_expiration=exp)

    def ds(d, dig=2, alg=8, flags=256, wrong=False, tag=None):
        h = {1: hashlib.sha1, 2: hashlib.sha256}[dig]
        digest = "00" * 20 if wrong else h(z.wire_name(d) + rd(flags, alg)).hexdigest()
        add(d, "DS", response_type="DS", ds_key_tag=tag if tag is not None else z.key_tag(rd(flags, alg)),
            ds_algorithm=alg, ds_digest_type=dig, ds_digest=digest)

    def ns(d, *hosts, ad=0):
        for h in hosts:
            add(d, "NS", response_type="NS", response_name=d, ns_address=h, ad_flag=ad, section="ans")

    def probe(d, status, *rtypes, flags=None):
        for r in rtypes or (None,):
            add(z.PROBE + d, "AFSDB", response_type=r, status_code=status, nsec3_flags=flags)

    A, B, BIG = "ns1.op-a.net.", "ns.op-b.org.", "ns1.big-7.co.uk."
    # secured, SHA-256 and SHA-1 DS, opt-out, zero iterations, empty salt, ordinary CDS, AD set
    ns("sec.x.", A, "ns2.op-a.net.", ad=1); key("sec.x."); sig("sec.x."); ds("sec.x.", 2); ds("sec.x.", 1)
    probe("sec.x.", 3, "NSEC3", flags=1)
    add("sec.x.", "NSEC3PARAM", response_type="NSEC3PARAM", nsec3param_flags=0, nsec3param_iterations=0,
        nsec3param_salt="00")
    add("sec.x.", "CDS", response_type="CDS", cds_key_tag=1, cds_algorithm=8, cds_digest_type=2, cds_digest="ab")
    add("sec.x.", "SOA", response_type="SOA", response_name="sec.x.", soa_mname=A)
    # secured only on algorithm 5: fails under present policy
    ns("old.x.", A); key("old.x.", alg=5); sig("old.x.", alg=5); ds("old.x.", 2, alg=5)
    probe("old.x.", 65533)
    add("old.x.", "NSEC3PARAM", response_type="NSEC3PARAM", nsec3param_flags=0, nsec3param_iterations=10,
        nsec3param_salt="02aabb")
    # secured on SHA-1 alone (no SHA-256 DS to prefer)
    ns("s1.x.", B); key("s1.x."); sig("s1.x."); ds("s1.x.", 1)
    add("s1.x.", "NSEC3PARAM", response_type=None, status_code=2)
    # the SHA-1 rule decides: the SHA-256 DS is wrong, the SHA-1 one right
    ns("rule.x.", A, B); key("rule.x."); sig("rule.x."); ds("rule.x.", 2, wrong=True); ds("rule.x.", 1)
    # islands: signed, with a delete request; keys only, with an ordinary CDS
    ns("isl.x.", BIG); key("isl.x."); sig("isl.x."); probe("isl.x.", 0, "NSEC")
    add("isl.x.", "CDS", response_type="CDS", cds_key_tag=0, cds_algorithm=0, cds_digest_type=0, cds_digest="00")
    add("isl.x.", "CDNSKEY", response_type="CDNSKEY", cdnskey_flags=0, cdnskey_protocol=3, cdnskey_algorithm=0,
        cdnskey_pk_wire="00")
    add("isl.x.", "NSEC3PARAM", response_type="NSEC3PARAM", nsec3param_flags=1, nsec3param_iterations=5,
        nsec3param_salt="00")                     # flags 1: ignored (RFC 5155 section 4)
    ns("keys.x.", "ns.big-8.co.uk."); key("keys.x.")
    add("keys.x.", "CDS", response_type="CDS", cds_key_tag=1, cds_algorithm=8, cds_digest_type=2, cds_digest="ab")
    ns("uns.x.", "ns1.uns.x.")                     # self-hosted
    ns("nm.x.", BIG); add("nm.x.", "DNSKEY", response_type=None, status_code=2)
    ns("nc.x.", BIG); add("nc.x.", "DS", response_type="DS", ds_key_tag=1, ds_algorithm=3, ds_digest_type=1,
                          ds_digest="ab")
    # broken, one per sub-line
    ns("b1.x.", BIG); ds("b1.x.", 2, wrong=True)                                       # 1 no DNSKEY
    ns("b2.x.", BIG); key("b2.x."); sig("b2.x."); ds("b2.x.", 2, wrong=True)            # 2 no match
    ns("b3.x.", BIG); key("b3.x.", flags=0); sig("b3.x.", flags=0); ds("b3.x.", 2, flags=0)   # 3 not a zone key
    ns("b4.x.", BIG); key("b4.x."); sig("b4.x.", signer="other.x."); ds("b4.x.", 2)    # 4 no matching RRSIG
    probe("b4.x.", 3, "SOA")
    ns("b5.x.", BIG); key("b5.x."); sig("b5.x.", inc=T - 20, exp=T - 10); ds("b5.x.", 2)   # 5 expired
    add("b5.x.", "CDS", response_type=None, status_code=2)
    ns("b6.x.", BIG); key("b6.x."); sig("b6.x.", inc=T + 10, exp=T + 20); ds("b6.x.", 2)   # 6 not yet valid
    add("b6.x.", "CDS", response_type="CDS", cds_key_tag=0, cds_algorithm=0, cds_digest_type=0, cds_digest="00")
    add("b6.x.", "CDS", response_type="CDS", cds_key_tag=1, cds_algorithm=8, cds_digest_type=2, cds_digest="ab")
    # not resolving: CNAME only; an NS error with DS; no NS row at all
    add("cn.x.", "NS", response_type="CNAME", response_name="cn.x.", cname_name="t.y.", section="ans")
    add("nse.x.", "NS", response_type=None, status_code=2); ds("nse.x.", 2, wrong=True)
    add("gone.x.", "A", response_type=None, status_code=3)
    # not domains: a deeper name, names queried for other reasons, and the TLD apex
    ns("a.sec.x.", A)
    for d in ("www.x.", "_dmarc.x.", z.PROBE + "x."):
        ns(d, A)
    ns("x.", A)
    p = tmp / name
    pd.DataFrame(rows).to_parquet(p, index=False)
    return [str(p)]


@pytest.fixture(scope="module")
def synthetic(tmp_path_factory):
    paths = _synthetic_day(tmp_path_factory.mktemp("day"))
    parts, info = z.read_day(paths)
    return z.classify(parts, min_op=3), info


def test_states_and_sub_lines(synthetic):
    t, _ = synthetic
    r = t[t.ns == "resolving"]
    assert r.state.to_dict() == {
        "b1.x.": "broken", "b2.x.": "broken", "b3.x.": "broken", "b4.x.": "broken", "b5.x.": "broken",
        "b6.x.": "broken", "isl.x.": "island", "keys.x.": "island", "nc.x.": "not_checkable",
        "nm.x.": "not_measured", "old.x.": "secured", "rule.x.": "broken", "s1.x.": "secured",
        "sec.x.": "secured", "uns.x.": "unsigned"}
    sub = r.subline.dropna().to_dict()
    assert {k: sub[k] for k in ("b1.x.", "b2.x.", "b3.x.", "b4.x.", "b5.x.", "b6.x.", "rule.x.")} == {
        "b1.x.": "no_dnskey", "b2.x.": "no_match", "b3.x.": "not_zone_key", "b4.x.": "no_rrsig",
        "b5.x.": "expired", "b6.x.": "not_yet_valid", "rule.x.": "no_match"}
    assert sub["isl.x."] == "signed_island" and sub["keys.x."] == "keys_only"
    assert t.loc["nse.x.", "ns"] == "ns_unknown"
    assert "cn.x." not in t.index or t.loc["cn.x.", "ns"] == "no_answer"
    # present policy: old.x. (algorithm 5 only) passes only under the fixed list
    assert r.secured_pp.to_dict()["old.x."] == False and r.secured_pp.sum() == 2   # noqa: E712
    # without the SHA-1 rule, rule.x. would pass
    assert (r.state_no_sha1_rule != r.state).sum() == 1
    assert r.loc["rule.x.", "state_no_sha1_rule"] == "secured"


def test_presence_probe_nsec3_and_cds(synthetic):
    t, _ = synthetic
    r = t[t.ns == "resolving"]
    assert r.loc["nm.x.", "ds_present"] == "not_present" and r.loc["nm.x.", "dnskey_present"] == "unknown"
    assert (r.ds_present == "present").sum() == 11
    assert r.nsec3_optout.value_counts().to_dict() == {"ef_unknown": 11, "outside": 3, "with": 1}
    assert r.nsec3_allzero.value_counts().to_dict() == {"outside": 12, "with": 1, "without": 1, "ef_unknown": 1}
    assert r.loc["old.x.", "nsec3_nonzero"] == "with" and r.loc["sec.x.", "nsec3_emptysalt"] == "with"
    assert r.loc["old.x.", "nsec3_emptysalt"] == "without"
    assert r.cds.value_counts().to_dict() == {"none": 10, "ordinary": 2, "delete": 1, "unknown": 1,
                                              "conflicting": 1}
    assert r.cds_maint.value_counts().to_dict() == {"without": 9, "outside": 4, "with": 1, "f_unknown": 1}
    assert r.cds_delete_island.value_counts().to_dict() == {"outside": 12, "with": 1, "without": 1,
                                                             "ef_unknown": 1}
    assert r.loc["isl.x.", "cds_bootstrap"] == "without" and r.loc["keys.x.", "cds_bootstrap"] == "outside"
    assert r.loc["sec.x.", "ds_dig_1"] == "with" and r.loc["s1.x.", "ds_dig_2"] == "without"
    assert r.loc["nm.x.", "ds_alg_8"] == "outside"


def test_operators_and_quality(synthetic):
    t, info = synthetic
    r = t[t.ns == "resolving"]
    assert r.loc["sec.x.", "op_key"] == "op-a.net" and r.loc["sec.x.", "op_label"] == "op-a.net"
    assert r.loc["rule.x.", "op_key"] == "op-a.net+op-b.org" and r.loc["rule.x.", "op_label"] == "other"
    assert r.loc["isl.x.", "op_label"] == "big-#.co.uk" and r.loc["uns.x.", "op_label"] == "self-hosted"
    assert r.loc["sec.x.", "soa_key"] == "op-a.net" and r.loc["old.x.", "soa_label"] == "?"
    assert r.loc["sec.x.", "soa_label"] == "other"           # one SOA domain < 3: not named
    q = z.quality(t, info)
    assert (q["resolving"], q["ns_unknown"], q["ns_unknown_with_ds"], q["no_ns_answer"], q["cname_only"],
            q["deeper_ns_answering"], q["apex_state"]) == (15, 1, 1, 2, 1, 1, "unsigned")
    assert q["stores_errors"] is True and q["secured_error_elsewhere"] >= 1


def test_gov_day_reproduces_v17_evidence():
    if not GOV_DAY.exists():
        pytest.skip("the raw .gov day is not on this machine")
    parts, info = z.read_day([str(GOV_DAY)])
    t = z.classify(parts)
    r = t[t.ns == "resolving"]
    assert len(r) == 15_910                                                       # C.1
    assert r.state.value_counts().to_dict() == {"unsigned": 13_537, "secured": 2_008, "island": 343,
                                                "broken": 15, "not_measured": 6, "not_checkable": 1}
    assert (r.subline == "keys_only").sum() == 7
    # C.1 calls the 15th "key matches but signature out of window": the earlier script's one category for
    # "no in-window RRSIG". Its DNSKEY answer has no RRSIG at all, which v1.7 calls sub-line 4.
    assert r[r.state == "broken"].subline.value_counts().to_dict() == {"no_match": 11, "no_dnskey": 3,
                                                                       "no_rrsig": 1}
    pp = pd.crosstab(r.state == "secured", r.secured_pp)                           # C.3, present policy
    assert (pp.loc[True, True], pp.loc[True, False], pp.loc[False, False]) == (1_938, 70, 13_902)
    assert pp.loc[False].get(True, 0) == 0
    assert (r.ds_present == "present").sum() == 2_024
    o = r.nsec3_optout.value_counts().to_dict()                                    # C.3, probe classes
    assert (o["with"] + o["without"], o["with"], o["outside"], o["ef_unknown"]) == (730, 44, 15_122, 58)
    assert r.probe.value_counts().to_dict()["nsec_only"] == 1_574
    assert r[r.probe == "nsec3"].probe_status.value_counts().to_dict() == {"3": 707, "0": 23}   # C.3
    assert ((r.probe == "no_denial").sum(), (r.probe == "other_status").sum()) == (11, 52)
    assert ((r.dnskey_present == "present").sum(), ((r.dnskey_present == "present")
                                                     & (r.nsec3_optout == "with")).sum()) == (2_364, 44)
    assert r.cds.value_counts().to_dict() == {"none": 14_658, "ordinary": 1_164, "delete": 87, "unknown": 1}
    assert r.cds_maint.value_counts()["with"] == 1_031 and r.cds_delete_ds.value_counts()["with"] == 4
    assert r.cds_delete_island.value_counts()["with"] == 83 and r.cds_bootstrap.value_counts()["with"] == 133
    assert (r.nsec3_allzero != "outside").sum() == 728 and r.p3_records.max() == 1
    assert int(r.ambiguous.sum()) == 0                                             # B.1 row 56
    q = z.quality(t, info)
    assert q["secured_error_elsewhere"] == 1                                       # C.1
    # C.4's 419 names without an NS answer include _dmarc under the TLD, which A.1 excludes by name: 2 + 416
    assert (q["ns_unknown"], q["no_ns_answer"], q["no_ns_with_ds"]) == (2, 416, 2)
    assert q["apex_state"] != "absent"
    ad = pd.crosstab(r.state == "secured", r.ad.fillna(-1))                        # C.2
    assert ad.loc[True].get(1) == ad.loc[True].sum() == 2_008 and ad.loc[False].get(1, 0) == 0


def _table(rows: dict[str, dict]) -> pd.DataFrame:
    t = pd.DataFrame.from_dict(rows, orient="index")
    for c in z.SERIES:
        if c not in t:
            t[c] = "outside"
    t["ns"] = "resolving"
    for c in ("op_key", "op_label", "soa_key", "soa_label"):
        t[c] = t.get(c, "?")
    t["op_members"] = t.op_label.str.replace("+", "|")
    return t


def test_transitions_groups_operators_and_reconciliation():
    t0 = _table({"a.x.": dict(state="unsigned", op_key="op1", op_label="op1"),
                 "b.x.": dict(state="secured", op_key="op1", op_label="op1"),
                 "c.x.": dict(state="secured", op_key="op1+op2", op_label="op1+op2")})
    t1 = _table({"a.x.": dict(state="secured", op_key="op2", op_label="op2"),
                 "c.x.": dict(state="secured", op_key="op1+op2", op_label="op1+op2"),
                 "d.x.": dict(state="secured", op_key="op1", op_label="op1")})
    rows = z.transitions(t0, t1, series=["state"])
    recon = z.reconcile(rows, z.published(t0), z.published(t1), series=["state"])
    s = rows[(rows.grouping == "set")].set_index(["s0", "s1", "operator", "moved"]).domains.to_dict()
    assert s == {("unsigned", "secured", "op2", True): 1,           # switched, operator taken on d1
                 ("secured", "absent", "op1", False): 1,             # left, operator taken on d0
                 ("absent", "secured", "op1", False): 1}             # entered
    ev = rows[(rows.grouping == "even")]
    assert ev.domains.sum() == 3
    sec = recon[(recon.series == "state") & (recon.value == "secured")].iloc[0]
    assert (sec.count0, sec.count1, sec.net, sec.ok) == (2, 3, 1, True)
    assert recon.ok.all()
    # a dropped row is caught, and so is a grouping whose totals differ
    bad = z.reconcile(rows.iloc[1:], z.published(t0), z.published(t1), series=["state"])
    assert not bad.ok.all()


def _days(root: Path, source: str, month: str, n: int, extra=None):
    for d in range(1, n + 1):
        day = f"{month}-{d:02d}"
        folder = root / "zonefile" / source / day
        folder.mkdir(parents=True)
        _synthetic_day(folder)
        if extra:
            extra(folder / "day.parquet")


def test_end_to_end_never_names_a_domain(tmp_path):
    root = tmp_path / "root"

    def change(p):                                       # in October a new domain enters and one leaves
        d = pd.read_parquet(p)
        d = d[d.query_name != "uns.x."]
        new = d[d.query_name == "keys.x."].assign(query_name="new.x.", response_name="new.x.")
        pd.concat([d, new]).to_parquet(p, index=False)
    _days(root, "gov", "2024-09", 16)
    _days(root, "gov", "2024-10", 16, extra=change)
    _days(root, "gov", "2024-11", 3)                    # a short month
    out = tmp_path / "out"
    args = ["--roots", str(root), "--out", str(out), "--tasks-dir", str(tmp_path / "tasks"), "--workers", "1",
            "--min-operator", "3"]
    assert z.main(args) == 0
    names = sorted(f.name for f in out.iterdir())
    for f in ("snapshots.csv", "states.csv", "features.csv", "transitions_gov_lag01.parquet", "reconciliation.parquet",
              "operators_gov.parquet", "manifest.json", "status_codes.csv", "quality.csv"):
        assert f in names, f
    snaps = pd.read_csv(out / "snapshots.csv")
    assert snaps.set_index("month").short.to_dict() == {"2024-09": False, "2024-10": False, "2024-11": True}
    rec = pd.read_parquet(out / "reconciliation.parquet")
    assert len(rec) and rec.ok.all()
    tr = pd.read_parquet(out / "transitions_gov_lag01.parquet")
    assert len(tr[["d0", "d1"]].drop_duplicates()) == 1   # only the two non-short months pair up
    st = tr[(tr.series == "state") & (tr.grouping == "set")].set_index(["s0", "s1"]).domains.to_dict()
    assert st == {("absent", "island"): 1, ("unsigned", "absent"): 1}     # entered; left (self-hosted)
    text = "".join(f.read_text(errors="replace") if f.suffix != ".parquet" else pd.read_parquet(f).to_csv()
                   for f in out.iterdir())
    for bad in (".x.", "sec.x", "dmarc", "op-b.org"):     # op-b.org serves 2 < 3 domains: never named
        assert bad not in text, bad
    before = (out / "states.csv").read_text()
    assert z.main(args) == 0                             # a rerun reuses every task
    assert (out / "states.csv").read_text() == before


def _write(tmp: Path, rows: list[dict], name="d.parquet") -> list[str]:
    p = tmp / name
    pd.DataFrame(rows).to_parquet(p, index=False)
    return [str(p)]


def test_day_without_ds_or_dnskey(tmp_path):
    rows = [dict(query_name=d, query_type="NS", response_type="NS", response_name=d, status_code=0,
                 ns_address="ns1.op-a.net.", timestamp=T * 1000) for d in ("a.x.", "b.x.", "x.")]
    parts, info = z.read_day(_write(tmp_path, rows))
    t = z.classify(parts, min_op=1)
    assert t[t.ns == "resolving"].state.value_counts().to_dict() == {"unsigned": 2}
    tables = z.day_tables(t, info, min_op=1)
    assert tables["states"][0]["unsigned"] == 2


def test_names_are_compared_in_canonical_form(tmp_path):
    a = pd.read_parquet(_synthetic_day(tmp_path)[0])
    for c in ("query_name", "response_name", "ns_address", "rrsig_signer_name", "soa_mname"):
        a[c] = a[c].map(lambda v: v.rstrip(".").upper() if isinstance(v, str) else v)
    p = tmp_path / "nodots.parquet"
    a.to_parquet(p, index=False)
    t1 = z.classify(z.read_day([str(p)])[0], min_op=3)
    t0 = z.classify(z.read_day(_synthetic_day(tmp_path, "dots.parquet"))[0], min_op=3)
    assert t1.state.to_dict() == t0.state.to_dict()


def _mutated(tmp: Path, change) -> tuple:
    a = change(pd.read_parquet(_synthetic_day(tmp)[0]))
    p = tmp / "changed.parquet"
    a.to_parquet(p, index=False)
    parts, info = z.read_day([str(p)])
    t = z.classify(parts, min_op=3, info=info)
    m = {x["measure"]: x for x in z.day_tables(t, info, min_op=3)["measurable"]}
    return t[t.ns == "resolving"], m


@pytest.mark.parametrize("change", [
    lambda a: a.drop(columns=["rrsig_signer_name"]),                 # absent from the file
    lambda a: a.assign(rrsig_signer_name=None),                       # present, never filled
    lambda a: a.assign(ds_digest=None),
    lambda a: a.drop(columns=["dnskey_pk_rsa_n"]),                   # the key field of the keys present
], ids=["signer_absent", "signer_empty", "digest_empty", "rsa_key_absent"])
def test_missing_columns_are_not_measurable(tmp_path, change):
    r, m = _mutated(tmp_path, change)
    assert not r.state.isin(["secured", "broken", "not_checkable"]).any()   # never broken, never zero
    assert (r.state == "not_measurable").sum() == 11                           # every DS holder
    assert (r.state == "island").sum() == 2 and (r.ds_present == "present").sum() == 11
    assert m["state"]["measurable"] is False and m["ds_alg_8"]["measurable"] is True


def test_cds_columns_and_queries(tmp_path):
    r, m = _mutated(tmp_path, lambda a: a.drop(columns=["cds_digest"]))
    assert set(r.cds_maint) == {"not_measurable"} and m["cds_maint"]["measurable"] is False
    # no CDS or CDNSKEY query that day: reported, but the values stay (it may be a real zero)
    r, m = _mutated(tmp_path, lambda a: a[~a.query_type.isin(["CDS", "CDNSKEY"])])
    assert m["cds_maint"]["measurable"] is True and m["cds_maint"]["queries_not_sent"] == "CDS,CDNSKEY"
    assert "not_measurable" not in set(r.cds_maint)
    # CDS rows but no CDNSKEY rows: both counted as sent
    r, m = _mutated(tmp_path, lambda a: a[a.query_type != "CDNSKEY"])
    assert m["cds_maint"]["queries_not_sent"] == ""


def test_a_failed_count_stops_the_job(tmp_path, monkeypatch):
    root = tmp_path / "root"
    _days(root, "gov", "2024-09", 16)
    real = z.task_count
    monkeypatch.setattr(z, "task_count", lambda s, d, p: (_ for _ in ()).throw(OSError("disk")) if d.endswith("15")
                        else real(s, d, p))
    out = tmp_path / "out"
    assert z.main(["--roots", str(root), "--out", str(out), "--tasks-dir", str(tmp_path / "tasks"),
                   "--workers", "1", "--min-operator", "3"]) == 1
    assert not (out / "states.csv").exists()            # no month is planned from partial counts


def test_no_pair_crosses_the_gov_split():
    days = {s: {f"2018-{m:02d}-{d:02d}": ["f"] for m in (1, 2) for d in range(1, 17)} for s in ("gov", "se")}
    counts = {s: {d: 10 for d in dd} for s, dd in days.items()}
    _, pairs = z.plan(days, counts)
    assert [p[0] for p in pairs] == ["se"]


def test_one_command_runner_packs_one_file(tmp_path):
    import subprocess
    import sys
    import tarfile
    root = tmp_path / "root"
    _days(root, "gov", "2024-09", 16)
    env = {**os.environ, "PYTHON": sys.executable, "ZS_OUT": str(tmp_path / "exp" / "zone_states_v17")}
    r = subprocess.run(["bash", str(ROOT / "scripts/nas/run_zone_states.sh"), "--roots", str(root),
                        "--tasks-dir", str(tmp_path / "tasks"), "--min-operator", "3"],
                       capture_output=True, text=True, env=env, cwd=tmp_path)
    assert r.returncode == 0, r.stdout[-2000:] + r.stderr[-2000:]
    packed = list((tmp_path / "exp").glob("zone_states_v17_*.tar.gz"))
    assert len(packed) == 1 and "Upload this one file" in r.stdout
    with tarfile.open(packed[0]) as tar:
        names = tar.getnames()
        assert "zone_states_v17/manifest.json" in names and not any("tasks" in n for n in names)
        text = "".join(tar.extractfile(m).read().decode("utf-8", "replace") for m in tar.getmembers()
                       if m.isfile() and m.name.endswith((".csv", ".json")))
    assert ".x." not in text
