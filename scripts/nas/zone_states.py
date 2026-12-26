#!/usr/bin/env python3
"""The host job of definition v1.7 (definition_council/26_definitions_v1.7.md, task list D.4).

Runs on the NAS host. It reads the raw daily OpenINTEL Parquet files of the six forward TLDs and writes
**aggregate counts only**: no measured domain name ever leaves the host.

    # 1. quick (minutes): finds the files and the daily counts, plans the snapshot days, checks columns
    python scripts/nas/zone_states.py --check

    # 2. the whole job (many hours). Stop it any time; the same command carries on where it stopped.
    python scripts/nas/zone_states.py --workers 1    # about 20 GB per worker on a .se or .ch day

What it does, in the terms of v1.7:
- **Snapshot days (A.2).** For every source-month, the first day in the order 15, 14, 16, 13, 17, ... whose
  number of names answering NS is at least 90% of the month's largest (also at 80% and 95%; days that
  differ are classified too). The daily numbers come from the full run's per-day checkpoints, or are
  counted from the raw files where a checkpoint is missing. A month with fewer than 15 days is "short".
- **Each snapshot day (A.3-A.5, A.9):** every resolving domain gets its state, sub-line, record presence,
  the status of every feature series, its CDS/CDNSKEY class, its probe class and its DNS operator. The
  day's tables are counts of these. The per-domain table stays on the host (in --tasks-dir) for the pairs.
- **Pairs (A.9):** every pair of non-short snapshot months at most 12 months apart, compared directly:
  transitions by status and operator (three groupings: "+" sets, even split, SOA MNAME), reconciled
  against the day counts.

Output: exports/nas_stats/zone_states_v17/ (CSV tables; operators_<tld>.parquet, transitions_<tld>_lag<NN>.parquet,
reconciliation.parquet; manifest.json). Every table
is checked before it is written: no column names a domain, and every operator named serves at least
--min-operator (50) resolving domains in that source on that day; the rest are "other".
"""
from __future__ import annotations

import argparse
import hashlib
import json
import platform
import re
import subprocess
import sys
import time
import traceback
from collections import Counter
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor, as_completed
from concurrent.futures.process import BrokenProcessPool
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

SOURCES = ("se", "nu", "ch", "li", "ee", "gov")
PROBE = "123-nonexistant-dnsjedi-456."      # OpenINTEL's denial-of-existence probe label (sic), A.5
MIN_OPERATOR = 50                            # A.9 naming threshold
SWEEP = (20, 50, 100)                        # B.1 row 46
COMPLETE = (0.80, 0.90, 0.95)                # A.2 completeness; 0.90 is primary, the others B.1 row 19
PRIMARY = 0.90
SHORT_DAYS = 15                              # A.2 short month
MAX_PAIR_MONTHS = 12                         # A.9 pairs computed on the host
PSL_FILE = HERE / "public_suffix_list.dat"
ALIAS_FILE = HERE / "operator_aliases.csv"
CLASSES = {"self-hosted", "?", "other"}      # operator labels that name no one

COMPUTABLE_ALGS = (5, 7, 8, 10, 13, 14, 15, 16)       # A.3 usable DS, step 1
PRESENT_POLICY_ALGS = (8, 10, 13, 14, 15, 16)         # A.3 present policy: without 5 and 7
USABLE_DIGESTS = (1, 2, 4)
DIGESTS = {1: hashlib.sha1, 2: hashlib.sha256, 4: hashlib.sha384}
DS_ALG_SERIES = (1, 3, 5, 6, 7, 8, 10, 12, 13, 14, 15, 16, 17, 23)   # A.7 series plus the indicator table's
DS_DIG_SERIES = (1, 2, 3, 4, 5, 6)
STATES = ("not_measured", "unsigned", "island", "secured", "not_checkable", "broken")
SUBLINES = ("no_dnskey", "no_match", "not_zone_key", "no_rrsig", "expired", "not_yet_valid")
SERIES = ("state", "ds_present", "dnskey_present",
          *(f"ds_alg_{a}" for a in DS_ALG_SERIES), *(f"ds_dig_{d}" for d in DS_DIG_SERIES),
          "dnskey_sep", "dnskey_revoke",
          "nsec3_allzero", "nsec3_anyzero", "nsec3_nonzero", "nsec3_emptysalt", "nsec3_optout",
          "cds_maint", "cds_delete_ds", "cds_bootstrap", "cds_delete_island")
GROUPINGS = ("set", "even", "soa")

# part -> (how its rows are picked, columns it keeps besides q). Split on read, so a big .se day never
# sits in memory as one wide table.
PARTS = {
    "ns": ("NS", ["response_type", "response_name", "status_code", "ns_address", "ad_flag"]),
    "ds": ("DS", ["response_type", "status_code", "ds_key_tag", "ds_algorithm", "ds_digest_type", "ds_digest"]),
    "dnskey": ("DNSKEY", ["response_type", "response_name", "status_code", "timestamp", "dnskey_flags",
                          "dnskey_protocol", "dnskey_algorithm", "dnskey_pk_rsa_e", "dnskey_pk_rsa_n",
                          "dnskey_pk_eccgost_x", "dnskey_pk_eccgost_y", "dnskey_pk_eddsa_a",
                          "rrsig_type_covered", "rrsig_key_tag", "rrsig_algorithm", "rrsig_labels",
                          "rrsig_signer_name", "rrsig_signature_inception", "rrsig_signature_expiration"]),
    "p3": ("NSEC3PARAM", ["response_type", "status_code", "nsec3param_flags", "nsec3param_iterations",
                          "nsec3param_salt"]),
    "cds": ("CDS", ["response_type", "status_code", "cds_key_tag", "cds_algorithm", "cds_digest_type",
                    "cds_digest"]),
    "cdnskey": ("CDNSKEY", ["response_type", "status_code", "cdnskey_flags", "cdnskey_protocol",
                            "cdnskey_algorithm", "cdnskey_pk_wire"]),
    "soa": ("SOA", ["response_type", "response_name", "soa_mname"]),
    "probe": (None, ["response_type", "status_code", "nsec3_flags"]),      # picked by the probe label
    "err": (None, ["query_type", "status_code"]),                          # every row with a non-zero status
}
NAME_COLS = ("query_name", "response_name", "ns_address", "soa_mname", "rrsig_signer_name")
COLS = sorted({"query_name", "query_type"} | {c for _, cols in PARTS.values() for c in cols})
# what each measure needs (A.3 "Missing columns", A.5 "Measurable from"): columns in the files, and query types
# (or the probe) that were sent on the day. Without them the measure is "not_measurable", never zero or broken.
_DS, _KEY = ["ds_key_tag", "ds_algorithm", "ds_digest_type", "ds_digest"], ["dnskey_flags", "dnskey_protocol",
                                                                            "dnskey_algorithm"]
_SIG = ["rrsig_type_covered", "rrsig_key_tag", "rrsig_algorithm", "rrsig_signer_name",
        "rrsig_signature_inception", "rrsig_signature_expiration", "timestamp"]
_CDS = ["cds_key_tag", "cds_algorithm", "cds_digest_type", "cds_digest", "cdnskey_flags", "cdnskey_protocol",
        "cdnskey_algorithm", "cdnskey_pk_wire"]
NEEDS = {"state": (_DS + _KEY + _SIG, ["DS", "DNSKEY"]),
         "ds_present": ([], ["DS"]), "dnskey_present": ([], ["DNSKEY"]),
         **{f"ds_alg_{a}": (["ds_algorithm"], ["DS"]) for a in DS_ALG_SERIES},
         **{f"ds_dig_{d}": (["ds_digest_type"], ["DS"]) for d in DS_DIG_SERIES},
         "dnskey_sep": (["dnskey_flags"], ["DNSKEY"]), "dnskey_revoke": (["dnskey_flags"], ["DNSKEY"]),
         **{f"nsec3_{k}": (["nsec3param_flags", "nsec3param_iterations"], ["NSEC3PARAM"])
            for k in ("allzero", "anyzero", "nonzero")},
         "nsec3_emptysalt": (["nsec3param_flags", "nsec3param_salt"], ["NSEC3PARAM"]),
         "nsec3_optout": (["nsec3_flags", "status_code"], ["probe"]),
         "cds_maint": (_CDS, ["CDS", "CDNSKEY", "DS"]), "cds_delete_ds": (_CDS, ["CDS", "CDNSKEY", "DS"]),
         "cds_bootstrap": (_CDS + ["rrsig_type_covered"], ["CDS", "CDNSKEY", "DS", "DNSKEY"]),
         "cds_delete_island": (_CDS, ["CDS", "CDNSKEY", "DS", "DNSKEY"])}
SPLITS = {"gov": ("2018-02",)}               # A.1: pre-expansion .gov and .gov; no pair crosses a split


# ------------------------------------------------------------------ helpers --

def serial_le(a, b):
    """a <= b in RFC 1982 serial-number arithmetic on 32 bits (works on scalars and numpy arrays)."""
    return ((np.asarray(b, dtype="int64") - np.asarray(a, dtype="int64")) % 2**32) < 2**31


def _hex(s, n: int | None = None) -> bytes:
    s = str(s)
    b = bytes.fromhex(s if len(s) % 2 == 0 else "0" + s)
    return b.rjust(n, b"\0") if n else b


def _isna(v) -> bool:
    return v is None or (isinstance(v, float) and np.isnan(v))


def key_rdata(flags, protocol, alg, rsa_e, rsa_n, ec_x, ec_y, ed_a) -> bytes | None:
    """DNSKEY RDATA rebuilt from OpenINTEL's split key fields (the wire column is empty for DNSKEY)."""
    if _isna(flags) or _isna(protocol) or _isna(alg):
        return None
    alg = int(alg)
    if alg in (5, 7, 8, 10):
        if _isna(rsa_e) or _isna(rsa_n):
            return None
        e, n = _hex(rsa_e).lstrip(b"\0"), _hex(rsa_n)
        pub = (bytes([len(e)]) if len(e) < 256 else b"\0" + len(e).to_bytes(2, "big")) + e + n
    elif alg in (13, 14):
        if _isna(ec_x) or _isna(ec_y):
            return None
        size = 32 if alg == 13 else 48
        pub = _hex(ec_x, size) + _hex(ec_y, size)
    elif alg in (15, 16):
        if _isna(ed_a):
            return None
        pub = _hex(ed_a)
    else:
        return None
    return int(flags).to_bytes(2, "big") + bytes([int(protocol), alg]) + pub


def key_tag(rdata: bytes) -> int:
    """RFC 4034 Appendix B (all algorithms except 1, which is never rebuilt here): the sum of the RDATA's
    big-endian 16-bit words, folded once."""
    acc = int(np.frombuffer(rdata + b"\0" * (len(rdata) % 2), dtype=">u2").sum(dtype=np.uint64))
    return (acc + ((acc >> 16) & 0xFFFF)) & 0xFFFF


def wire_name(name: str) -> bytes:
    return b"".join(bytes([len(l)]) + l.encode() for l in name.rstrip(".").split(".")) + b"\0"


def labels(name: str) -> int:
    return name.rstrip(".").count(".") + 1 if name.rstrip(".") else 0


def snapshot_day(counts: dict[str, int], month: str, frac: float) -> str | None:
    """A.2: the first day in the order 15, 14, 16, 13, 17, ... with at least frac of the month's largest count."""
    days = {d: c for d, c in counts.items() if d.startswith(month) and c is not None}
    if not days:
        return None
    top = max(days.values())
    for d in sorted(days, key=lambda d: (abs(int(d[8:10]) - 15), int(d[8:10]))):
        if days[d] >= frac * top:
            return d
    return None


# -------------------------------------------------------------- operators --

@lru_cache(maxsize=None)
def load_psl(path: str = str(PSL_FILE)) -> frozenset:
    """The ICANN section of the pinned Public Suffix List, as punycode rules."""
    rules, on = set(), False
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        if "===BEGIN ICANN DOMAINS===" in line:
            on = True
        elif "===END ICANN DOMAINS===" in line:
            break
        elif on and line.strip() and not line.startswith("//"):
            r = line.strip().lower()
            try:
                r = ".".join(p if p in ("*", "!") or p.isascii() else p.encode("idna").decode() for p in
                             r.lstrip("!").split("."))
                r = ("!" if line.strip().startswith("!") else "") + r
            except UnicodeError:
                pass
            rules.add(r)
    return frozenset(rules)


@lru_cache(maxsize=None)
def load_aliases(path: str = str(ALIAS_FILE)) -> dict:
    a = pd.read_csv(path)
    return dict(zip(a.folded_domain.str.lower(), a.brand))


def registrable(host: str, psl) -> str:
    """The registrable domain of a host name: the public suffix plus one label (no trailing dot)."""
    parts = str(host).lower().rstrip(".").split(".")
    start = len(parts) - 1                            # the default rule "*"
    for i in range(len(parts)):
        cand = ".".join(parts[i:])
        if "!" + cand in psl:
            start = i + 1
            break
        if cand in psl or (i + 1 < len(parts) and "*." + ".".join(parts[i + 1:]) in psl):
            start = i
            break
    return ".".join(parts[max(start - 1, 0):])


def fold(reg: str) -> str:
    return re.sub(r"\d+", "#", reg)


def operator_of(host: str, domain: str, psl, aliases) -> tuple[str, str | None]:
    """(operator key, registrable domain before folding) of one NS host of `domain` (A.9)."""
    h = str(host).lower()
    h = h if h.endswith(".") else h + "."
    if domain and (h == domain or h.endswith("." + domain)):
        return "self-hosted", None
    reg = registrable(h, psl)
    f = fold(reg)
    return aliases.get(f, f), reg


def set_label(key: str, served: dict, min_op: int) -> str:
    """A '+' set is named only if every member serves at least min_op resolving domains (R7)."""
    return key if all(m in CLASSES or served.get(m, 0) >= min_op for m in key.split("+")) else "other"


# ----------------------------------------------------------------- reading --

def read_day(paths) -> tuple[dict[str, pd.DataFrame], dict]:
    """The rows this job needs from one source-day, split into PARTS, plus the day's row counts.

    info: status counts by (query_type, probe, status_code), non-null counts of every column read,
    files and rows. parts['names'] holds every queried name one or two labels deep.
    """
    got: dict[str, list] = {k: [] for k in PARTS}
    status: Counter = Counter()
    nonnull: Counter = Counter()
    present: set = set()
    names: set = set()
    rows = 0
    for p in paths:
        f = pq.ParquetFile(p)
        have = set(f.schema_arrow.names)
        present |= have
        for batch in f.iter_batches(batch_size=500_000, columns=[c for c in COLS if c in have]):
            tab = pa.Table.from_batches([batch])
            rows += tab.num_rows
            for c in tab.column_names:
                nonnull[c] += tab.num_rows - tab[c].null_count
            for c in NAME_COLS:                       # canonical form (A.1): lower case, trailing dot
                if c in tab.column_names:
                    col = pc.utf8_lower(tab[c].cast(pa.string()))
                    col = pc.if_else(pc.ends_with(col, "."), col, pc.binary_join_element_wise(col, ".", ""))
                    tab = tab.set_column(tab.column_names.index(c), c, col)
            tab = tab.append_column("q", tab["query_name"])
            is_probe = pc.starts_with(tab["q"], PROBE)
            tab = tab.append_column("is_probe", is_probe)
            if "status_code" in tab.column_names:
                g = tab.group_by(["query_type", "is_probe", "status_code"]).aggregate([("q", "count")])
                for qt, pr, st, n in zip(*(g[c].to_pylist() for c in ("query_type", "is_probe", "status_code",
                                                                     "q_count"))):
                    status[(qt, bool(pr), st)] += n
            dots = pc.count_substring(tab["q"], ".")
            names.update(pc.unique(pc.filter(tab["q"], pc.less_equal(dots, 2))).to_pylist())
            for k, (qtype, cols) in PARTS.items():
                if k == "probe":
                    mask = is_probe
                elif k == "err":
                    if "status_code" not in tab.column_names:
                        continue
                    mask = pc.fill_null(pc.not_equal(tab["status_code"], 0), False)
                else:
                    mask = pc.equal(tab["query_type"], qtype)
                sub = tab.filter(mask)
                if sub.num_rows:
                    got[k].append(sub.select(["q", *(c for c in cols if c in sub.column_names)]).to_pandas())
    out = {}
    for k, (_, cols) in PARTS.items():
        d = pd.concat(got[k], ignore_index=True) if got[k] else pd.DataFrame({"q": pd.Series(dtype=object)})
        for c in cols:
            if c not in d:
                d[c] = None
        out[k] = d
    out["names"] = pd.DataFrame({"q": sorted(n for n in names if n)})
    info = {"status": status, "nonnull": dict(nonnull), "present": sorted(present), "files": len(paths),
            "rows": rows}
    return out, info


# ---------------------------------------------------------------- classify --

def _outcome(part: pd.DataFrame, rtype: str, index) -> pd.Series:
    """A.3 lookup outcome per name: records, error (a non-zero status and no records) or empty."""
    rec = set(part.q[(part.response_type == rtype) & (part.status_code.fillna(0) == 0)])
    err = set(part.q[part.status_code.fillna(0) != 0]) - rec
    s = pd.Series("empty", index=index, dtype=object)
    s[s.index.isin(rec)] = "records"
    s[s.index.isin(err)] = "error"
    return s


def _num(s) -> pd.Series:
    return pd.to_numeric(s, errors="coerce")


def cds_class(cds: list, cds_out: str, cdnskey: list, cdnskey_out: str) -> str:
    """A.5 CDS/CDNSKEY class from the records seen and the two lookup outcomes, in the order of A.5.

    A record is a tuple: ("cds", key_tag, algorithm, digest_type, digest) or
    ("cdnskey", flags, protocol, algorithm, public key wire).
    """
    if cds_out == "empty" and cdnskey_out == "empty":
        return "none"

    def delete(r):
        return tuple(r[1:]) == ((0, 0, 0, "00") if r[0] == "cds" else (0, 3, 0, "00"))

    def alg(r):
        return r[2] if r[0] == "cds" else r[3]
    sets = [s for s, out in ((set(cds), cds_out), (set(cdnskey), cdnskey_out)) if out == "records" and s]
    kinds = []
    for s in sets:
        dels = [delete(r) for r in s]
        if any(dels) and not all(dels):
            return "conflicting"                       # a set mixing the delete form with other records
        if any(alg(r) == 0 and not delete(r) for r in s):
            return "conflicting"                       # algorithm 0 in any other form
        kinds.append("delete" if all(dels) else "ordinary")
    if "delete" in kinds and "ordinary" in kinds:
        return "conflicting"                           # a delete set beside an ordinary set of the other type
    others_ok = all(out in ("empty", "records") for out in (cds_out, cdnskey_out))
    if kinds and others_ok and all(k == "delete" for k in kinds) and all(len(s) == 1 for s in sets):
        return "delete"
    if kinds and others_ok and all(k == "ordinary" for k in kinds):
        return "ordinary"
    return "unknown"


# columns that must be filled on the rows of a record type whenever such rows exist that day
FILL = {"state": [("ds", "DS", _DS), ("dnskey", "DNSKEY", _KEY), ("dnskey", "RRSIG", _SIG)],
        **{f"ds_alg_{a}": [("ds", "DS", ["ds_algorithm"])] for a in DS_ALG_SERIES},
        **{f"ds_dig_{d}": [("ds", "DS", ["ds_digest_type"])] for d in DS_DIG_SERIES},
        "dnskey_sep": [("dnskey", "DNSKEY", ["dnskey_flags"])], "dnskey_revoke": [("dnskey", "DNSKEY", ["dnskey_flags"])],
        **{f"nsec3_{k}": [("p3", "NSEC3PARAM", ["nsec3param_flags", "nsec3param_iterations"])]
           for k in ("allzero", "anyzero", "nonzero")},
        "nsec3_emptysalt": [("p3", "NSEC3PARAM", ["nsec3param_flags", "nsec3param_salt"])],
        "nsec3_optout": [("probe", "NSEC3", ["nsec3_flags"])],
        **{k: [("cds", "CDS", _CDS[:4]), ("cdnskey", "CDNSKEY", _CDS[4:])]
           for k in ("cds_maint", "cds_delete_ds", "cds_bootstrap", "cds_delete_island")}}
KEY_FIELDS = {(5, 7, 8, 10): ["dnskey_pk_rsa_e", "dnskey_pk_rsa_n"], (13, 14): ["dnskey_pk_eccgost_x", "dnskey_pk_eccgost_y"],
              (15, 16): ["dnskey_pk_eddsa_a"]}


def measurable(info: dict | None, parts: dict | None = None) -> dict[str, dict[str, list[str]]]:
    """Each measure -> {"columns": what the day lacks, "queries": query types not sent that day}.

    A lacking column (absent from the files, or empty on every row of a record type that day has) makes the
    measure not measurable on the host. A query type not sent is only reported: on one day it may be a real
    zero, so whether the measure was measurable yet ("measurable from", A.5) is decided across days.
    """
    out = {k: {"columns": [], "queries": []} for k in NEEDS}
    if info is None:
        return out
    sent = {qt for (qt, probe, _), n in info["status"].items() if n and not probe} | \
           ({"probe"} if any(n for (_, probe, _), n in info["status"].items() if probe) else set())
    sent |= {"CDS", "CDNSKEY"} if {"CDS", "CDNSKEY"} & sent else set()    # one signal: either may be all empty
    for k, (cols, qts) in NEEDS.items():
        lack = [c for c in cols if c not in info["present"]]
        for part, rtype, fcols in FILL.get(k, []) if parts is not None else []:
            rows = parts[part][parts[part].response_type == rtype]
            lack += [c for c in fcols if len(rows) and c not in lack and rows[c].notna().sum() == 0]
        if k == "state" and parts is not None:      # the key fields of every algorithm whose keys are present
            k_rows = parts["dnskey"][parts["dnskey"].response_type == "DNSKEY"]
            algs = set(_num(k_rows.dnskey_algorithm).dropna().astype(int))
            for fam, fcols in KEY_FIELDS.items():
                fam_rows = k_rows[_num(k_rows.dnskey_algorithm).isin(fam)]
                if algs & set(fam):
                    lack += [c for c in fcols if c not in lack and fam_rows[c].notna().sum() == 0]
        out[k] = {"columns": lack, "queries": [q for q in qts if q not in sent]}
    return out


def classify(parts: dict[str, pd.DataFrame], min_op: int = MIN_OPERATOR, psl=None, aliases=None,
             info: dict | None = None) -> pd.DataFrame:
    """One row per queried name one label below the TLD (and the apex): everything v1.7 says about it.

    Never leaves the worker except as counts. Column `ns` is resolving / ns_unknown / no_answer / apex.
    """
    psl = psl if psl is not None else load_psl()
    aliases = aliases if aliases is not None else load_aliases()
    names = parts["names"].q
    first = names.str.split(".").str[0]
    two = names.str.count(r"\.") == 2
    keep = two & ~first.isin(["www", "_dmarc"]) & ~names.str.startswith(PROBE)
    apex = names[names.str.count(r"\.") == 1]
    t = pd.DataFrame(index=pd.Index(sorted(set(names[keep]) | set(apex)), name="domain"))
    idx = t.index

    # NS (A.1): an NS record whose owner is the queried name; an NS error otherwise is "NS unknown"
    ns = parts["ns"]
    ans = ns[(ns.response_type == "NS") & (ns.status_code.fillna(0) == 0)
             & (ns.response_name.fillna(ns.q) == ns.q)]
    resolving = set(ans.q)
    ns_err = set(ns.q[ns.status_code.fillna(0) != 0]) - resolving
    cname = set(ns.q[(ns.response_type == "CNAME") & (ns.status_code.fillna(0) == 0)]) - resolving
    t["ns"] = "no_answer"
    t.loc[t.index.isin(ns_err), "ns"] = "ns_unknown"
    t.loc[t.index.isin(resolving), "ns"] = "resolving"
    t.loc[t.index.isin(set(apex)), "ns"] = "apex"
    t["cname_only"] = t.index.isin(cname)
    deeper = ans.q[(ans.q.str.count(r"\.") >= 3) & ~ans.q.str.startswith(PROBE)]
    t.attrs["deeper_ns_answering"] = int(deeper.nunique())
    ad = _num(ans.ad_flag).groupby(ans.q).max()
    t["ad"] = ad.reindex(idx)

    # lookup outcomes (A.3)
    t["ds_out"] = _outcome(parts["ds"], "DS", idx)
    t["dnskey_out"] = _outcome(parts["dnskey"], "DNSKEY", idx)

    # DS records and keys
    ds = parts["ds"][(parts["ds"].response_type == "DS") & parts["ds"].q.isin(idx)].copy()
    ds["alg"], ds["dig"], ds["tag"] = _num(ds.ds_algorithm), _num(ds.ds_digest_type), _num(ds.ds_key_tag)
    ds["digest"] = ds.ds_digest.map(lambda v: "" if _isna(v) else
                                    (v.hex() if isinstance(v, (bytes, bytearray)) else str(v)).lower()
                                    .replace(" ", ""))
    ds = ds.dropna(subset=["alg", "dig", "tag"]).drop_duplicates(["q", "alg", "dig", "tag", "digest"])
    kd = parts["dnskey"][parts["dnskey"].q.isin(idx)]
    krows = kd[kd.response_type == "DNSKEY"]
    keys = []
    for r in krows.itertuples(index=False):
        rd = key_rdata(r.dnskey_flags, r.dnskey_protocol, r.dnskey_algorithm, r.dnskey_pk_rsa_e,
                       r.dnskey_pk_rsa_n, r.dnskey_pk_eccgost_x, r.dnskey_pk_eccgost_y, r.dnskey_pk_eddsa_a)
        if rd is not None:
            keys.append((r.q, key_tag(rd), int(r.dnskey_algorithm), rd,
                         bool(int(r.dnskey_flags) & 0x0100) and int(r.dnskey_protocol) == 3))
    keys = pd.DataFrame(keys, columns=["q", "tag", "alg", "rdata", "zone"]).drop_duplicates(["q", "rdata"])
    kflags = _num(krows.dnskey_flags).fillna(0).astype(int)
    t["dnskey_sep_any"] = (kflags & 0x0001).astype(bool).groupby(krows.q).any().reindex(idx, fill_value=False)
    t["dnskey_revoke_any"] = (kflags & 0x0080).astype(bool).groupby(krows.q).any().reindex(idx, fill_value=False)

    # RRSIGs over the DNSKEY set, with the metadata of A.3 condition 3
    sg = kd[(kd.response_type == "RRSIG") & (kd.rrsig_type_covered == "DNSKEY")].copy()
    t["signed"] = t.index.isin(set(sg.q))
    sg["tag"], sg["alg"] = _num(sg.rrsig_key_tag), _num(sg.rrsig_algorithm)
    meta = (sg.rrsig_signer_name.fillna("") == sg.q) & (sg.response_name.fillna(sg.q) == sg.q)
    lab = _num(sg.rrsig_labels)
    meta &= lab.isna() | (lab == sg.q.map(labels))
    ts = _num(sg.timestamp)
    ts = np.where(ts > 1e11, ts // 1000, ts)
    inc, exp = _num(sg.rrsig_signature_inception), _num(sg.rrsig_signature_expiration)
    ok_t = ~(pd.isna(ts) | inc.isna() | exp.isna())
    tsv, incv, expv = (np.nan_to_num(np.asarray(x, dtype="float64")).astype("int64") for x in (ts, inc, exp))
    sg["meta"] = meta
    sg["inwin"] = meta & ok_t & serial_le(incv, tsv) & serial_le(tsv, expv)
    sg["expired"] = meta & ok_t & ~serial_le(tsv, expv)
    sg["notyet"] = meta & ok_t & ~serial_le(incv, tsv)
    sig = sg.dropna(subset=["tag", "alg"]).groupby(["q", "tag", "alg"])[["meta", "inwin", "expired", "notyet"]].any()

    # zone key of a computable algorithm with an in-window RRSIG by it (joint table, A.4 scenario)
    zk = keys[keys.zone & keys.alg.isin(COMPUTABLE_ALGS)].merge(
        sig[sig.inwin].reset_index()[["q", "tag", "alg"]], on=["q", "tag", "alg"])
    t["zone_key_sig"] = np.where(t.dnskey_out == "records", np.where(t.index.isin(set(zk.q)), "yes", "no"),
                                 np.where(t.dnskey_out == "error", "unknown", "no"))

    # every DS record against every key of the same tag and algorithm (A.3 conditions 1-3)
    m = ds.merge(keys, on=["q", "tag", "alg"], how="left")
    m["digest_ok"] = pd.Series([isinstance(rd, bytes) and int(dg) in DIGESTS and
                                DIGESTS[int(dg)](wire_name(q) + rd).hexdigest() == want
                                for q, rd, dg, want in zip(m.q, m.rdata, m.dig, m.digest)], index=m.index, dtype=bool)
    m = m.merge(sig.reset_index(), on=["q", "tag", "alg"], how="left")
    for c in ("meta", "inwin", "expired", "notyet"):
        m[c] = m[c].eq(True)
    conds = [~m.digest_ok, ~m.zone.eq(True), m.inwin, m.expired, m.notyet, m.meta]
    res = np.select([np.asarray(c, dtype=bool) for c in conds],
                    ["no_match", "not_zone_key", "ok", "expired", "not_yet_valid", "no_rrsig"], "no_rrsig")
    rank = {"no_match": 0, "not_zone_key": 1, "no_rrsig": 2, "not_yet_valid": 3, "expired": 4, "ok": 5}
    m["res"], m["rank"] = res, pd.Series(res).map(rank).to_numpy()
    rec = m.sort_values("rank").drop_duplicates(["q", "alg", "dig", "tag", "digest"], keep="last")
    ds = ds.merge(rec[["q", "alg", "dig", "tag", "digest", "res"]], on=["q", "alg", "dig", "tag", "digest"])
    # ambiguous signer: the passing key's tag and algorithm are shared by another key (RFC 4034 App. B)
    multi = keys.groupby(["q", "tag", "alg"]).rdata.nunique()
    amb = set(m[(m.res == "ok") & m.set_index(["q", "tag", "alg"]).index.isin(multi[multi > 1].index)].q)
    # key rebuild check by DS algorithm (A.3): DS records whose key tag matches a rebuilt key
    tagged = ds.merge(keys[["q", "tag", "alg"]].drop_duplicates(), on=["q", "tag", "alg"], how="left",
                      indicator=True)
    tagged["tag_match"] = tagged._merge == "both"

    def ds_state(algs, sha1_rule=True):
        use = ds.alg.isin(algs) & ds.dig.isin(USABLE_DIGESTS)
        if sha1_rule:
            has256 = set(ds.q[use & (ds.dig == 2)])
            use &= ~((ds.dig == 1) & ds.q.isin(has256))
        u = ds[use]
        usable = set(u.q)
        sec = set(u.q[u.res == "ok"])
        return {q: ("secured" if q in sec else "broken" if q in usable else "not_checkable")
                for q in set(ds.q)}, u

    def states(algs, sha1_rule=True):
        st = pd.Series("unsigned", index=idx, dtype=object)
        st[(t.ds_out == "empty") & (t.dnskey_out == "records")] = "island"
        d, u = ds_state(algs, sha1_rule)
        dr = t.index[t.ds_out == "records"]
        st.loc[dr] = [d.get(q, "not_checkable") for q in dr]
        st[(t.ds_out == "error") | (t.dnskey_out == "error")] = "not_measured"
        return st, u
    t["state"], used = states(COMPUTABLE_ALGS)
    t["secured_pp"] = states(PRESENT_POLICY_ALGS)[0] == "secured"
    t["state_no_sha1_rule"] = states(COMPUTABLE_ALGS, sha1_rule=False)[0]
    t["ambiguous"] = (t.state == "secured") & t.index.isin(amb)
    t["ds_usable"] = np.where(t.ds_out == "records", np.where(t.index.isin(set(used.q)), "usable", "none"),
                              np.where(t.ds_out == "error", "unknown", "no_ds"))

    # sub-lines (A.3), the first that applies; and domains meeting more than one (B.1 row 8)
    reasons = used[used.res != "ok"].groupby("q").res.agg(set)
    sub = pd.Series(np.nan, index=idx, dtype=object)
    br = t.index[(t.state == "broken") & (t.ns == "resolving")]
    for q in br:
        r = reasons.get(q, set())
        if t.at[q, "dnskey_out"] != "records":
            sub[q] = "no_dnskey"
        elif r <= {"no_match"}:
            sub[q] = "no_match"
        elif r <= {"no_match", "not_zone_key"}:
            sub[q] = "not_zone_key"
        elif r <= {"no_match", "not_zone_key", "no_rrsig"}:
            sub[q] = "no_rrsig"
        else:
            sub[q] = "expired" if "expired" in r else "not_yet_valid"
    isl = t.state == "island"
    sub[isl] = np.where(t.signed[isl], "signed_island", "keys_only")
    t["subline"] = sub
    t["broken_multi"] = t.index.isin([q for q in br if len(reasons.get(q, set())) > 1])

    # algorithm and digest values (any record), for the value tables and the series
    t["ds_algs"] = ds.groupby("q").alg.agg(lambda s: ",".join(str(int(v)) for v in sorted(set(s)))).reindex(idx)
    t["ds_digs"] = ds.groupby("q").dig.agg(lambda s: ",".join(str(int(v)) for v in sorted(set(s)))).reindex(idx)
    t["dnskey_algs"] = (_num(krows.dnskey_algorithm).dropna().astype(int).groupby(krows.q)
                        .agg(lambda s: ",".join(str(v) for v in sorted(set(s)))).reindex(idx))

    # NSEC3PARAM (A.5): records with flags 0 only
    p3 = parts["p3"][parts["p3"].q.isin(idx)]
    p3r = p3[(p3.response_type == "NSEC3PARAM") & (_num(p3.nsec3param_flags) == 0)].copy()
    p3r["it"] = _num(p3r.nsec3param_iterations)
    p3r["salt"] = p3r.nsec3param_salt.map(lambda v: None if _isna(v) else str(v).lower())
    p3r = p3r.drop_duplicates(["q", "it", "salt"])
    g = p3r.groupby("q")
    t["p3_records"] = g.size().reindex(idx).fillna(0).astype(int)
    t["p3_iter_values"] = g.it.nunique().reindex(idx).fillna(0).astype(int)
    p3_out = _outcome(p3, "NSEC3PARAM", idx)
    p3_in = t.p3_records > 0

    # probe (A.5): status 0 or 3 is an answer; NSEC3 records put the domain in the opt-out carrier
    pr = parts["probe"].copy()
    pr["target"] = pr.q.str[len(PROBE):]
    pr = pr[pr.target.isin(idx)]
    st = _num(pr.status_code)
    answered = pr[st.isin([0, 3])]
    has_n3 = set(answered.target[answered.response_type == "NSEC3"])
    has_nsec = set(answered.target[answered.response_type == "NSEC"])
    opt = set(answered.target[(answered.response_type == "NSEC3")
                              & ((_num(answered.nsec3_flags).fillna(0).astype(int) & 1) == 1)])
    probe = pd.Series("no_row", index=idx, dtype=object)
    probe[probe.index.isin(set(pr.target))] = "other_status"
    probe[probe.index.isin(set(answered.target))] = "no_denial"
    probe[probe.index.isin(has_nsec)] = "nsec_only"
    probe[probe.index.isin(has_n3)] = "nsec3"
    t["probe"] = probe
    ans_st = answered.assign(s3=_num(answered.status_code) == 3).groupby("target").s3.any()
    ps = pd.Series("none", index=idx, dtype=object)
    ps[ps.index.isin(set(pr.target))] = "other"
    ps.loc[ans_st.index] = np.where(ans_st, "3", "0")
    t["probe_status"] = ps

    # CDS/CDNSKEY class (A.5)
    cds_out, cdk_out = _outcome(parts["cds"], "CDS", idx), _outcome(parts["cdnskey"], "CDNSKEY", idx)
    c1 = parts["cds"][(parts["cds"].response_type == "CDS") & parts["cds"].q.isin(idx)]
    c2 = parts["cdnskey"][(parts["cdnskey"].response_type == "CDNSKEY") & parts["cdnskey"].q.isin(idx)]

    def recs(df, kind, cols):
        out: dict = {}
        for row in df[["q", *cols]].itertuples(index=False):
            vals = tuple(("" if _isna(v) else str(v).lower()) if c.endswith(("digest", "wire")) else
                         (-1 if _isna(v) else int(v)) for c, v in zip(cols, row[1:]))
            out.setdefault(row[0], []).append((kind, *vals))
        return out
    r1 = recs(c1, "cds", ["cds_key_tag", "cds_algorithm", "cds_digest_type", "cds_digest"])
    r2 = recs(c2, "cdnskey", ["cdnskey_flags", "cdnskey_protocol", "cdnskey_algorithm", "cdnskey_pk_wire"])
    cls = pd.Series("none", index=idx, dtype=object)
    for q in t.index[(cds_out != "empty") | (cdk_out != "empty")]:
        cls[q] = cds_class(r1.get(q, []), cds_out[q], r2.get(q, []), cdk_out[q])
    t["cds"] = cls

    # error on any other query (B.1 row 2, as C.1 counts it): a non-zero status on another query type of the
    # domain itself. A probe status other than 0 or 3 is counted apart (probe_error).
    er = parts["err"]
    t["err_elsewhere"] = t.index.isin(set(er.q[~er.query_type.isin(["DS", "DNSKEY"])]))
    t["probe_error"] = t.probe == "other_status"

    # DNS operator (A.9): '+' sets after digit folding and aliases; even split; SOA MNAME
    a = ans[ans.q.isin(idx)].dropna(subset=["ns_address"]).drop_duplicates(["q", "ns_address"])
    memo: dict = {}

    def op(h, q):
        h = h if h.endswith(".") else h + "."
        if h == q or h.endswith("." + q):
            return "self-hosted", None
        if h not in memo:
            memo[h] = operator_of(h, "", psl, aliases)
        return memo[h]
    pairs = [op(h, q) for q, h in zip(a.q, a.ns_address)]
    a = a.assign(op=[p[0] for p in pairs], reg=[p[1] for p in pairs])
    mem = a.drop_duplicates(["q", "op"]).sort_values(["q", "op"]).groupby("q").op.agg(list)
    res_idx = t.index[t.ns == "resolving"]
    mem = mem.reindex(res_idx)
    mem = mem.map(lambda v: v if isinstance(v, list) else ["?"])
    served = Counter(m for ms in mem for m in ms)
    t["op_key"] = mem.map("+".join).reindex(idx)
    t["op_label"] = t.op_key.map(lambda k: set_label(k, served, min_op) if isinstance(k, str) else np.nan)
    t["op_members"] = mem.map(lambda ms: "|".join(m if m in CLASSES or served[m] >= min_op else "other"
                                                  for m in ms)).reindex(idx)
    so = parts["soa"]
    so = so[(so.response_type == "SOA") & so.q.isin(res_idx) & (so.response_name.fillna(so.q) == so.q)]
    so = so.dropna(subset=["soa_mname"]).drop_duplicates("q")
    soa = pd.Series({q: op(h, q)[0] for q, h in zip(so.q, so.soa_mname)}, dtype=object)
    soa = soa.reindex(res_idx).fillna("?")
    soa_served = soa.value_counts().to_dict()
    t["soa_key"] = soa.reindex(idx)
    t["soa_label"] = soa.map(lambda k: k if k in CLASSES or soa_served.get(k, 0) >= min_op else "other").reindex(idx)
    t.attrs["served"] = dict(served)
    t.attrs["raw_members"] = {k: int(v) for k, v in a[a.reg.notna()].groupby("op").reg.nunique().items()}
    t.attrs["keyrebuild"] = [
        {"ds_alg": int(al), "ds_records": int(len(g)), "tag_matches_rebuilt_key": int(g.tag_match.sum()),
         "broken_domains": int(g.q[g.q.isin(set(br))].nunique())}
        for al, g in tagged[tagged.q.isin(set(res_idx))].groupby("alg")]

    # series statuses (A.5, A.9)
    nsu = t.ns == "ns_unknown"
    t["state"] = t.state.where(~nsu, "ns_unknown")
    for col, out in (("ds_present", t.ds_out), ("dnskey_present", t.dnskey_out)):
        t[col] = np.select([nsu, out == "records", out == "error"], ["ns_unknown", "present", "unknown"],
                           "not_present")

    def series(carrier, ef_unknown, with_f, f_unknown=None):
        f_unknown = f_unknown if f_unknown is not None else pd.Series(False, index=idx)
        return np.select([nsu, carrier & f_unknown, carrier & with_f, carrier, ef_unknown],
                         ["ns_unknown", "f_unknown", "with", "without", "ef_unknown"], "outside")
    dsc, dse = t.ds_out == "records", t.ds_out == "error"
    for al in DS_ALG_SERIES:
        t[f"ds_alg_{al}"] = series(dsc, dse, t.ds_algs.fillna("").str.split(",").map(lambda v, a=al: str(a) in v))
    for dg in DS_DIG_SERIES:
        t[f"ds_dig_{dg}"] = series(dsc, dse, t.ds_digs.fillna("").str.split(",").map(lambda v, d=dg: str(d) in v))
    kc, ke = t.dnskey_out == "records", t.dnskey_out == "error"
    t["dnskey_sep"] = series(kc, ke, t.dnskey_sep_any)
    t["dnskey_revoke"] = series(kc, ke, t.dnskey_revoke_any)
    pe = (p3_out == "error") & ~p3_in
    it = p3r.groupby("q").it
    allzero = it.agg(lambda s: s.notna().all() and (s == 0).all()).reindex(idx, fill_value=False).astype(bool)
    anyzero = it.agg(lambda s: (s == 0).any()).reindex(idx, fill_value=False).astype(bool)
    nonzero = it.agg(lambda s: (s > 0).any()).reindex(idx, fill_value=False).astype(bool)
    it_unk = it.agg(lambda s: s.isna().any()).reindex(idx, fill_value=False).astype(bool)
    empty_salt = p3r.groupby("q").salt.agg(lambda s: s.isin(["00", ""]).any()).reindex(idx, fill_value=False).astype(bool)
    salt_unk = p3r.groupby("q").salt.agg(lambda s: s.isna().any()).reindex(idx, fill_value=False).astype(bool)
    t["nsec3_allzero"] = series(p3_in, pe, allzero, it_unk & ~nonzero)
    t["nsec3_anyzero"] = series(p3_in, pe, anyzero, it_unk & ~anyzero)
    t["nsec3_nonzero"] = series(p3_in, pe, nonzero, it_unk & ~nonzero)
    t["nsec3_emptysalt"] = series(p3_in, pe, empty_salt.astype(bool), salt_unk.astype(bool) & ~empty_salt.astype(bool))
    signed_hint = (t.ds_out != "empty") | (t.dnskey_out != "empty")
    t["nsec3_optout"] = series(t.probe == "nsec3",
                               (t.probe == "other_status") | ((t.probe == "no_row") & signed_hint),
                               pd.Series(t.index.isin(opt), index=idx))
    unk = t.cds == "unknown"
    island = (t.ds_out == "empty") & (t.dnskey_out == "records")
    isl_unknown = (dse & (t.dnskey_out != "empty")) | ((t.ds_out == "empty") & ke)
    signed_isl = island & t.signed
    sisl_unknown = (dse & kc & t.signed) | (dse & ke) | ((t.ds_out == "empty") & ke)
    t["cds_maint"] = series(dsc, dse, t.cds == "ordinary", unk)
    t["cds_delete_ds"] = series(dsc, dse, t.cds == "delete", unk)
    t["cds_bootstrap"] = series(signed_isl, sisl_unknown, t.cds == "ordinary", unk)
    t["cds_delete_island"] = series(island, isl_unknown, t.cds == "delete", unk)
    meas = measurable(info, parts)
    t.attrs["measurable"] = meas
    for k, m in meas.items():
        if m["columns"] and k == "state":       # A.3: DS presence and the DS algorithm stay measurable
            hit = (t.ds_out == "records") & (t.state != "ns_unknown")
            for c in ("state", "state_no_sha1_rule"):
                t.loc[hit, c] = "not_measurable"
            t.loc[hit, ["subline", "secured_pp", "broken_multi", "ambiguous"]] = [np.nan, False, False, False]
            t.loc[t.dnskey_out == "records", "zone_key_sig"] = "unknown"
            t.attrs["keyrebuild"] = []          # not measurable for secured and broken (A.3 key rebuild check)
        elif m["columns"]:
            t[k] = np.where(t.ns == "ns_unknown", "ns_unknown", "not_measurable")
    return t


# --------------------------------------------------------------- day tables --

def quality(t: pd.DataFrame, info: dict) -> dict:
    """Data-quality checks and diagnostic counts of one day (D.4)."""
    r = t[t.ns == "resolving"]
    sub = r["subline"].value_counts()
    apex = t[t.ns == "apex"]
    no_ns = t[t.ns == "no_answer"]
    st = r.state
    return {
        "resolving": len(r), "ns_unknown": int((t.ns == "ns_unknown").sum()),
        "ns_unknown_with_ds": int(((t.ns == "ns_unknown") & (t.ds_out == "records")).sum()),
        "no_ns_answer": len(no_ns), "no_ns_with_ds": int((no_ns.ds_out == "records").sum()),
        "cname_only": int(no_ns.cname_only.sum()), "deeper_ns_answering": t.attrs.get("deeper_ns_answering", 0),
        "apex_state": apex.state.iloc[0] if len(apex) else "absent",
        "stores_errors": any(n for (qt, probe, s), n in info["status"].items()
                             if not probe and s is not None and s not in (0, 3)),
        "secured_error_elsewhere": int(((st == "secured") & r.err_elsewhere).sum()),
        "secured_probe_error": int(((st == "secured") & r.probe_error).sum()),
        "ambiguous_signer": int(r.ambiguous.sum()), "broken_multi_subline": int(r.broken_multi.sum()),
        "sha1_rule_changed": int((r.state_no_sha1_rule != st).sum()),
        **{f"sub_{s}": int(sub.get(s, 0)) for s in (*SUBLINES, "signed_island", "keys_only")},
        "pp_both": int(((st == "secured") & r.secured_pp).sum()),
        "pp_fixed_only": int(((st == "secured") & ~r.secured_pp).sum()),
        "pp_present_only": int(((st != "secured") & r.secured_pp).sum()),
        "pp_neither": int(((st != "secured") & ~r.secured_pp).sum()),
        "p3_multi_records": int((r.p3_records > 1).sum()), "p3_multi_iter_values": int((r.p3_iter_values > 1).sum()),
        "files": info["files"], "rows": info["rows"],
    }


def _counts(df: pd.DataFrame, by: list[str], name: str = "domains", weight: str | None = None) -> list[dict]:
    g = df.groupby(by, dropna=False)[weight].sum() if weight else df.groupby(by, dropna=False).size()
    out = g.rename(name).reset_index()
    return out.astype(object).where(out.notna(), None).to_dict("records")


def published(t: pd.DataFrame) -> dict:
    """{(series, status): domains} over resolving and NS-unknown names: the counts the pairs reconcile to."""
    u = t[t.ns.isin(["resolving", "ns_unknown"])]
    return {(s, k): int(n) for s in SERIES for k, n in u[s].value_counts().items()}


def day_tables(t: pd.DataFrame, info: dict, min_op: int = MIN_OPERATOR) -> dict[str, list[dict]]:
    """Every per-day table of D.4, as lists of rows (counts only)."""
    r = t[t.ns == "resolving"]
    out: dict[str, list] = {}
    out["states"] = [{"resolving": len(r), **{s: int((r.state == s).sum()) for s in (*STATES, "not_measurable")}}]
    out["quality"] = [quality(t, info)]
    out["measurable"] = [{"measure": k, "measurable": not m["columns"], "columns_missing": ",".join(m["columns"]),
                          "queries_not_sent": ",".join(m["queries"])}
                         for k, m in t.attrs.get("measurable", measurable(None)).items()]
    out["presence"] = _counts(r, ["state", "ds_present", "dnskey_present"])
    out["joint"] = _counts(r, ["ds_out", "dnskey_out", "ds_usable", "zone_key_sig"])
    out["ad"] = _counts(r.assign(ad=r.ad.map(lambda v: "missing" if pd.isna(v) else str(int(v)))), ["state", "ad"])
    out["keyrebuild"] = t.attrs.get("keyrebuild", [])
    out["features"] = [{"series": s, "status": k, "domains": n} for (s, k), n in published(t).items()]
    vals, sets = [], []
    for kind in ("ds_algs", "ds_digs", "dnskey_algs"):
        e = r[[kind, "state"]].dropna()
        if e.empty:
            continue
        e = e.astype({kind: str})
        sets += [{"kind": kind.rstrip("s"), "set": k, **x}
                 for k, x in ((x.pop(kind), x) for x in _counts(e, [kind, "state"]))]
        e = e.assign(v=e[kind].str.split(","), only=e[kind].str.count(",") == 0).explode("v")
        for (v, st), g in e.groupby(["v", "state"]):
            vals.append({"kind": kind.rstrip("s"), "value": int(v), "state": st, "any": len(g),
                         "only": int(g.only.sum())})
    out["values"], out["value_sets"] = vals, sets          # value_sets: e.g. SHA-1 beside SHA-256 = set "1,2"
    out["probe"] = _counts(r, ["probe_status", "probe", "dnskey_present", "nsec3_optout"])
    out["cds"] = _counts(r.assign(subline=r["subline"].fillna("")), ["cds", "state", "subline", "ds_present"])
    # state counts by operator ("+" sets); the other two groupings give each operator's total, which is all
    # the zero-month rule of A.9 needs
    ops = [{"grouping": "set", **x} for x in _counts(r.rename(columns={"op_label": "operator"}), ["operator", "state"])]
    ops += [{"grouping": "soa", "state": "all", **x} for x in _counts(r.rename(columns={"soa_label": "operator"}),
                                                                     ["operator"])]
    ev = r[["op_members"]].assign(operator=r.op_members.str.split("|"))
    ev["w"] = 1.0 / ev.operator.map(len)
    ops += [{"grouping": "even", "state": "all", **x} for x in _counts(ev.explode("operator"), ["operator"], weight="w")]
    out["operators"] = ops
    served, raw = t.attrs.get("served", {}), t.attrs.get("raw_members", {})
    soa_served = r.soa_key.value_counts().to_dict() if len(r) else {}
    # served counts of every operator that may be named: the privacy check reads these, not the labels
    out["operator_groups"] = [{"grouping": "set", "operator": k, "domains_served": n, "registrable_domains": raw.get(k, 0)}
                              for k, n in sorted(served.items()) if k not in CLASSES and n >= min_op]
    out["operator_groups"] += [{"grouping": "soa", "operator": k, "domains_served": int(n), "registrable_domains": None}
                               for k, n in sorted(soa_served.items()) if k not in CLASSES and n >= min_op]
    out["other_share"] = [{"threshold": th, "resolving": len(r),
                           "other": int((r.op_key.map(lambda k, th=th: set_label(k, served, th)) == "other").sum())}
                          for th in SWEEP]
    out["status_codes"] = [{"query_type": qt, "probe": p, "status_code": s, "rows": n}
                           for (qt, p, s), n in sorted(info["status"].items(), key=str)]
    out["columns"] = [{"column": c, "present": c in info["present"], "nonnull_rows": info["nonnull"].get(c, 0)}
                      for c in COLS if c != "q"]
    return out


# ------------------------------------------------------------------- pairs --

KEEP = ["ns", *SERIES, "op_key", "op_label", "op_members", "soa_key", "soa_label"]
IDLE = {"ds": ("absent", "outside", "not_present"), "dnskey": ("absent", "outside", "not_present"),
        "nsec3": ("absent", "outside"), "cds": ("absent", "outside")}     # by series prefix; "state" keeps all


def transitions(t0: pd.DataFrame, t1: pd.DataFrame, series=SERIES) -> pd.DataFrame:
    """A.9 transitions between two snapshot days, by status and operator (three groupings)."""
    t0, t1 = t0[t0.ns.isin(["resolving", "ns_unknown"])], t1[t1.ns.isin(["resolving", "ns_unknown"])]
    idx = t0.index.union(t1.index)
    a, b = t0.reindex(idx), t1.reindex(idx)
    r0, r1 = (a.ns == "resolving").to_numpy(), (b.ns == "resolving").to_numpy()
    pick = lambda col: np.where(r1, b[col], np.where(r0, a[col], "?"))            # noqa: E731 operator on d1, else d0
    op_set, op_soa, members = pick("op_label"), pick("soa_label"), pick("op_members")
    moved = r0 & r1 & (a.op_key.to_numpy() != b.op_key.to_numpy())
    moved_soa = r0 & r1 & (a.soa_key.to_numpy() != b.soa_key.to_numpy())
    rows = []
    for s in series:
        s0, s1 = a[s].fillna("absent").to_numpy(), b[s].fillna("absent").to_numpy()
        # flows between "absent" and outside the population (a domain entering or leaving while outside E_f,
        # or without the record) change no count, no E_f and no group of A.9, so they are not kept
        idle = IDLE.get(s.split("_")[0], ())
        ch = (s0 != s1) & ~(np.isin(s0, idle) & np.isin(s1, idle))
        d = pd.DataFrame({"s0": s0[ch], "s1": s1[ch], "set": op_set[ch], "moved": moved[ch],
                          "soa": op_soa[ch], "moved_soa": moved_soa[ch], "members": members[ch]})
        if len(d):
            for grouping, opc, mv in (("set", "set", "moved"), ("soa", "soa", "moved_soa")):
                g = d.groupby(["s0", "s1", opc, mv], dropna=False).size().rename("domains").reset_index()
                rows.append(g.rename(columns={opc: "operator", mv: "moved"}).assign(grouping=grouping, series=s))
            e = d.assign(operator=d.members.astype(str).str.split("|"))
            e["w"] = 1.0 / e.operator.map(len)
            g = e.explode("operator").groupby(["s0", "s1", "operator", "moved"], dropna=False).w.sum()
            rows.append(g.rename("domains").reset_index().assign(grouping="even", series=s))
    cols = ["grouping", "series", "s0", "s1", "operator", "moved", "domains"]
    return pd.concat(rows, ignore_index=True)[cols] if rows else pd.DataFrame(columns=cols)


def reconcile(rows: pd.DataFrame, c0: dict, c1: dict, series=SERIES) -> pd.DataFrame:
    """A.9: for every series and counted status, gains minus losses in the emitted rows must equal the
    published count difference (c0, c1: published() of the two days); so must the change in E_f; and the
    even-split and SOA groupings must move the same domains as the '+' sets."""
    out = []
    for s in series:
        r = rows[rows.series == s]
        st = r[r.grouping == "set"]
        idle = {"absent", *IDLE.get(s.split("_")[0], ())}
        vals = sorted({k for (x, k) in (*c0, *c1) if x == s} - idle)
        for v in vals:
            net = st.domains[st.s1 == v].sum() - st.domains[st.s0 == v].sum()
            d = c1.get((s, v), 0) - c0.get((s, v), 0)
            out.append({"series": s, "value": v, "count0": c0.get((s, v), 0), "count1": c1.get((s, v), 0),
                        "net": float(net), "ok": bool(abs(net - d) < 1e-6)})
        if s != "state" and not s.endswith("_present"):
            inside = ["with", "without", "f_unknown"]
            e0, e1 = (sum(c.get((s, v), 0) for v in inside) for c in (c0, c1))
            net = st.domains[st.s1.isin(inside)].sum() - st.domains[st.s0.isin(inside)].sum()
            out.append({"series": s, "value": "E_f", "count0": e0, "count1": e1, "net": float(net),
                        "ok": bool(abs(net - (e1 - e0)) < 1e-6)})
        tot = r.groupby(["grouping", "s0", "s1"]).domains.sum().unstack("grouping").fillna(0)
        same = all(abs(tot[g] - tot["set"]).max() < 1e-6 for g in GROUPINGS if g in tot and "set" in tot) \
            if len(tot) else True
        out.append({"series": s, "value": "groupings", "count0": None, "count1": None, "net": None, "ok": bool(same)})
    return pd.DataFrame(out)


# ------------------------------------------------------------------- tasks --

def _versions() -> dict:
    h = hashlib.sha256()
    for p in (Path(__file__), PSL_FILE, ALIAS_FILE):
        h.update(p.read_bytes())
    return {"version": h.hexdigest()[:12], "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            "psl_sha256": hashlib.sha256(PSL_FILE.read_bytes()).hexdigest(),
            "aliases_sha256": hashlib.sha256(ALIAS_FILE.read_bytes()).hexdigest()}


def task_count(source: str, day: str, paths: list[str]) -> dict:
    """Names answering NS on one day, counted like the all-days export (distinct query_name, NS rows)."""
    names: set = set()
    for p in paths:
        f = pq.ParquetFile(p)
        if not {"query_name", "response_type"} <= set(f.schema_arrow.names):
            return {"count": None}
        for b in f.iter_batches(batch_size=1_000_000, columns=["query_name", "response_type"]):
            names.update(pc.unique(pc.filter(b.column(0), pc.equal(b.column(1), "NS"))).to_pylist())
    return {"count": len(names)}


def _replace(tmp: Path, final) -> None:
    Path(tmp).replace(final)                # atomic: a killed run never leaves a half-written file


def task_day(source: str, day: str, paths: list[str], names_file: str | None, min_op: int) -> dict:
    parts, info = read_day(paths)
    t = classify(parts, min_op=min_op, info=info)
    if names_file:                         # the per-domain table, for the pairs: stays on the host
        t[t.ns.isin(["resolving", "ns_unknown"])][KEEP].to_parquet(names_file + ".tmp", compression="zstd")
        _replace(names_file + ".tmp", names_file)
    return day_tables(t, info, min_op)


def task_pair(source: str, d0: str, d1: str, f0: str, f1: str, out_file: str) -> dict:
    rows = transitions(pd.read_parquet(f0), pd.read_parquet(f1))
    rows.assign(source=source, d0=d0, d1=d1).to_parquet(out_file + ".tmp", compression="zstd", index=False)
    _replace(out_file + ".tmp", out_file)
    return {"rows": len(rows)}


# ------------------------------------------------------------------ driver --

def load_days(a) -> dict[str, dict[str, list[str]]]:
    """{source: {YYYY-MM-DD: [paths]}} from the run's inventory, or by walking --roots."""
    from openintel_rfc.cache_index import build_inventory, load_inventory
    if a.roots:
        inv = build_inventory(a.roots)
    else:
        path = Path(a.inventory) if a.inventory else (a.base / a.run_dir / "server" / "inventory.json")
        if not path.is_absolute():
            path = a.base / path
        if not path.exists():
            raise SystemExit(f"No inventory at {path}. Pass --inventory FILE or --roots DIR (repeatable).")
        inv = load_inventory(path)
    out: dict[str, dict[str, list[str]]] = {s: {} for s in SOURCES}
    for day in inv.days.values():
        if day.source in out and day.basis == "zonefile" and day.paths:
            out[day.source][day.day.isoformat()] = list(day.paths)
    return out


def checkpoint_count(base: Path, run_dir: str, source: str, day: str) -> int | None:
    """The full run's per-day NS count (dimension rr_type, value NS), if its checkpoint exists."""
    p = base / run_dir / "server" / "checkpoints" / f"zonefile__{source}__{day}.parquet"
    if not p.exists():
        return None
    d = pd.read_parquet(p)
    hit = d[(d.dimension == "rr_type") & (d.value.astype(str).str.upper() == "NS")]
    return int(hit.domains.max()) if len(hit) else 0


def month_index(m: str) -> int:
    return int(m[:4]) * 12 + int(m[5:7]) - 1


def plan(days: dict, counts: dict) -> tuple[list[dict], list[tuple]]:
    """Snapshot rows per source-month (A.2) and the pairs (A.9)."""
    snaps, pairs = [], []
    for s, dd in days.items():
        c = counts.get(s, {})
        for m in sorted({d[:7] for d in dd}):
            have = [d for d in dd if d.startswith(m)]
            row = {"source": s, "month": m, "days_with_data": len(have), "short": len(have) < SHORT_DAYS,
                   "days_counted": sum(c.get(d) is not None for d in have),
                   "max_count": max((c[d] for d in have if c.get(d) is not None), default=None)}
            for f in COMPLETE:
                d = snapshot_day({x: c.get(x) for x in have}, m, f)
                row[f"day_{int(f * 100)}"] = d
                row[f"count_{int(f * 100)}"] = c.get(d) if d else None
            snaps.append(row)
        ok = [r for r in snaps if r["source"] == s and r["day_90"] and not r["short"]]
        for i, r0 in enumerate(ok):
            for r1 in ok[i + 1:]:
                crosses = any(r0["month"] < sp <= r1["month"] for sp in SPLITS.get(s, ()))
                if 0 < month_index(r1["month"]) - month_index(r0["month"]) <= MAX_PAIR_MONTHS and not crosses:
                    pairs.append((s, r0["day_90"], r1["day_90"]))
    return snaps, pairs


def _git(*args) -> str | None:
    try:
        return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, timeout=30).stdout.strip()
    except Exception:
        return None


def check_private(df: pd.DataFrame, name: str, served: list[dict], min_op: int) -> None:
    """Nothing that names a measured domain may be written (R7): no name column, and every member of every
    operator label serves at least min_op resolving domains, by the served counts of the day(s) concerned."""
    assert not {"domain", "query_name", "q", "names", "target"} & set(df.columns), f"{name}: a name column"
    if "operator" not in df or not len(df):
        return
    ok = {(g, k) for sv in served for (g, k), n in sv.items() if n >= min_op}
    labels = df[["grouping", "operator"]].drop_duplicates() if "grouping" in df else \
        pd.DataFrame({"grouping": "set", "operator": df.operator.unique()})
    for g, lab in labels.itertuples(index=False):
        base = "soa" if g == "soa" else "set"
        bad = [m for m in str(lab).split("+") if m not in CLASSES and (base, m) not in ok]
        assert not bad, f"{name}: an operator label with {len(bad)} member(s) under {min_op} domains"


def run_pool(jobs, saved, workers, t0, errors) -> None:
    todo = [j for j in jobs if not saved(j[0]).exists()]
    print(f"  {len(jobs)} tasks, {len(jobs) - len(todo)} already done", flush=True)
    # --workers 1 runs in this process: no pickling, easier to debug
    with (ProcessPoolExecutor(workers) if workers > 1 else ThreadPoolExecutor(1)) as ex:
        futs = {ex.submit(fn, *args): key for key, fn, args in todo}
        for i, f in enumerate(as_completed(futs), 1):
            key = futs[f]
            try:
                tmp = saved(key).with_suffix(".tmp")
                tmp.write_text(json.dumps(f.result(), default=str), encoding="utf-8")
                _replace(tmp, saved(key))
            except BrokenProcessPool:
                errors.append({"task": list(key), "error": "worker died (probably out of memory)"})
                print("A worker died, probably out of memory. Finished tasks are kept in --tasks-dir: run the "
                      "same command again with fewer --workers and it carries on.", flush=True)
                break
            except Exception as e:             # the type and our line numbers only: a message can quote a name
                lines = re.findall(r'zone_states\.py", line (\d+)', traceback.format_exc())
                errors.append({"task": list(key), "error": type(e).__name__, "lines": lines})
            if i % 10 == 0 or i == len(futs):
                print(f"  {i}/{len(futs)} done, {len(errors)} failed, {time.time() - t0:.0f}s", flush=True)


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--check", action="store_true", help="Plan only: daily counts, snapshot days, columns.")
    p.add_argument("--workers", type=int, default=1, help="Days read at once; each needs up to ~20 GB on a .se or .ch day.")
    p.add_argument("--run-dir", default="out/openintel_full")
    p.add_argument("--inventory", default=None, help="The run's inventory.json (default <run-dir>/server/).")
    p.add_argument("--roots", action="append", default=[], help="Walk these drives instead of an inventory.")
    p.add_argument("--host-repo", default=None, help="Checkout that holds the run (default: this one).")
    p.add_argument("--out", default=None)
    p.add_argument("--tasks-dir", default=str(ROOT / "out" / "zone_states_tasks"),
                   help="Finished tasks and per-domain tables, for restarting (gitignored; never sent back).")
    p.add_argument("--min-operator", type=int, default=MIN_OPERATOR, help=argparse.SUPPRESS)   # tests only
    a = p.parse_args(argv)
    a.base = Path(a.host_repo).expanduser().resolve() if a.host_repo else ROOT
    out = Path(a.out) if a.out else ROOT / "exports" / "nas_stats" / "zone_states_v17"
    out.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    v = _versions()
    tasks = Path(a.tasks_dir) / v["version"]
    for sub in ("counts", "days", "names", "pairs"):
        (tasks / sub).mkdir(parents=True, exist_ok=True)
    errors: list = []

    days = load_days(a)
    print(" ".join(f"{s}:{len(dd)}d" for s, dd in days.items()), flush=True)
    counts: dict = {s: {} for s in SOURCES}
    missing = []
    for s, dd in days.items():
        for d in dd:
            c = checkpoint_count(a.base, a.run_dir, s, d)
            if c is None:
                missing.append((s, d))
            counts[s][d] = c
    from_checkpoints = sum(c is not None for dd in counts.values() for c in dd.values())
    print(f"daily NS counts: {from_checkpoints} from checkpoints, {len(missing)} to count from the raw files",
          flush=True)
    ckey = lambda k: tasks / "counts" / f"{k[1]}_{k[2]}.json"                     # noqa: E731
    run_pool([(("count", s, d), task_count, (s, d, days[s][d])) for s, d in missing], ckey, a.workers, t0, errors)
    failed = [(s, d) for s, d in missing if not ckey(("count", s, d)).exists()]
    if failed:                             # A.2: never plan a month from partial counts
        print(f"{len(failed)} daily count(s) failed (first: {failed[0][0]} {failed[0][1]}); nothing was planned. "
              "Run the same command again; errors: " + json.dumps(errors[:3]))
        return 1
    for s, d in missing:
        counts[s][d] = json.loads(ckey(("count", s, d)).read_text())["count"]
    snaps, pairs = plan(days, counts)
    pd.DataFrame(snaps).to_csv(out / "snapshots.csv", index=False)
    print(f"{len(snaps)} source-months, {sum(r['short'] for r in snaps)} short, {len(pairs)} pairs", flush=True)

    if a.check:
        cols = []
        for s, dd in days.items():
            for y in sorted({d[:4] for d in dd}):
                d = min(x for x in dd if x.startswith(y))
                names = set(pq.ParquetFile(dd[d][0]).schema_arrow.names)
                cols += [{"source": s, "day": d, "column": c, "present": c in names} for c in COLS if c != "q"]
        pd.DataFrame(cols).to_csv(out / "columns_check.csv", index=False)
        print(f"wrote {out}/snapshots.csv and columns_check.csv (plan only)")
        return 0

    primary = {(r["source"], r["day_90"]) for r in snaps if r["day_90"]}
    alt = {(r["source"], r[k]) for r in snaps for k in ("day_80", "day_95") if r[k]} - primary
    nfile = lambda s, d: str(tasks / "names" / f"{s}_{d}.parquet")                 # noqa: E731
    dkey = lambda k: tasks / "days" / f"{k[1]}_{k[2]}.json"                       # noqa: E731
    for s, d in primary:                   # a day first read as an alternative has no per-domain table
        if dkey(("day", s, d)).exists() and not Path(nfile(s, d)).exists():
            dkey(("day", s, d)).unlink()
    jobs = [(("day", s, d), task_day, (s, d, days[s][d], nfile(s, d) if (s, d) in primary else None,
                                       a.min_operator)) for s, d in sorted(primary | alt)]
    print("snapshot days:", flush=True)
    run_pool(jobs, dkey, a.workers, t0, errors)
    pkey = lambda k: tasks / "pairs" / f"{k[1]}_{k[2]}_{k[3]}.json"               # noqa: E731
    pjobs = [(("pair", s, d0, d1), task_pair,
              (s, d0, d1, nfile(s, d0), nfile(s, d1), str(tasks / "pairs" / f"{s}_{d0}_{d1}.parquet")))
             for s, d0, d1 in pairs if dkey(("day", s, d0)).exists() and dkey(("day", s, d1)).exists()]
    print("pairs:", flush=True)
    run_pool(pjobs, pkey, a.workers, t0, errors)

    # merge, check, write. Big tables go to Parquet, written as a stream, one file per source.
    def parquet(name, frames_by_source):
        w = {}
        for src, df in frames_by_source:
            if not len(df):
                continue
            tab = pa.Table.from_pandas(df.astype({c: "string" for c in df.columns if df[c].dtype == object}),
                                       preserve_index=False)
            f = out / f"{name}_{src}.parquet"
            if src not in w:
                w[src] = (pq.ParquetWriter(f, tab.schema, compression="zstd"), [0])
            w[src][0].write_table(tab.cast(w[src][0].schema))
            w[src][1][0] += len(df)
        for src, (wr, n) in w.items():
            wr.close()
            written[f"{name}_{src}.parquet"] = n[0]

    written: dict = {}
    tables: dict[str, list] = {}
    served: dict = {}                      # (source, day) -> {(grouping, operator): domains served}
    feats: dict = {}                       # (source, day) -> published() counts

    def day_results():
        for (_, s, d), _, _ in jobs:
            if dkey(("day", s, d)).exists():
                r = json.loads(dkey(("day", s, d)).read_text(encoding="utf-8"))
                served[(s, d)] = {(x["grouping"], x["operator"]): x["domains_served"] for x in r["operator_groups"]}
                feats[(s, d)] = {(x["series"], x["status"]): x["domains"] for x in r["features"]}
                ops = pd.DataFrame(r.pop("operators")).assign(source=s, day=d, primary=(s, d) in primary)
                check_private(ops, f"operators {s} {d}", [served[(s, d)]], a.min_operator)
                for k, rows in r.items():
                    tables.setdefault(k, []).extend({"source": s, "day": d, "primary": (s, d) in primary, **x}
                                                    for x in rows)
                yield s, ops
    parquet("operators", day_results())
    for k, rows in sorted(tables.items()):
        df = pd.DataFrame(rows)
        for (s, d), g in df.groupby(["source", "day"]):
            check_private(g, f"{k} {s} {d}", [served[(s, d)]], a.min_operator)
        df.to_csv(out / f"{k}.csv", index=False)
        written[f"{k}.csv"] = len(df)
    recon = []

    def pair_results():
        for (_, s, d0, d1), _, args in pjobs:
            if pkey(("pair", s, d0, d1)).exists():
                tr = pd.read_parquet(args[-1])
                check_private(tr, f"transitions {s} {d0} {d1}", [served[(s, d0)], served[(s, d1)]], a.min_operator)
                recon.append(reconcile(tr, feats[(s, d0)], feats[(s, d1)]).assign(source=s, d0=d0, d1=d1))
                yield f"{s}_lag{month_index(d1[:7]) - month_index(d0[:7]):02d}", tr
    parquet("transitions", pair_results())
    rec = pd.concat(recon, ignore_index=True) if recon else pd.DataFrame(columns=["ok"])
    rec.to_parquet(out / "reconciliation.parquet", compression="zstd", index=False)
    pd.DataFrame([{"source": s, "d0": d0, "d1": d1} for s, d0, d1 in pairs]).to_csv(out / "pairs.csv", index=False)
    written.update({"reconciliation.parquet": len(rec), "pairs.csv": len(pairs)})
    big = sorted(f.name for f in out.iterdir() if f.stat().st_size > 90 * 2**20)
    not_done = sum(not dkey(j[0]).exists() for j in jobs) + sum(not pkey(j[0]).exists() for j in pjobs)
    not_done += len(pairs) - len(pjobs)
    manifest = {
        "definition": "v1.7 (definition_council/26_definitions_v1.7.md)", "script": "scripts/nas/zone_states.py",
        **v, "psl_pin": (HERE / "public_suffix_list.PIN").read_text(encoding="utf-8").splitlines()[0],
        "git": _git("rev-parse", "--short", "HEAD"), "host": platform.node(), "python": platform.python_version(),
        "pandas": pd.__version__, "pyarrow": pa.__version__,
        "started": datetime.fromtimestamp(t0, timezone.utc).isoformat(), "seconds": round(time.time() - t0),
        "days_available": {s: len(dd) for s, dd in days.items()}, "counts_from_checkpoints": from_checkpoints,
        "counts_from_raw": len(missing), "min_operator": a.min_operator, "complete": COMPLETE, "series": SERIES,
        "tasks": len(jobs) + len(pairs), "tasks_not_done": not_done, "written": written,
        "reconciliation_failures": int((~rec.ok.astype(bool)).sum()), "errors": errors,
        "bytes": {f.name: f.stat().st_size for f in sorted(out.iterdir())}, "over_90_mb": big,
    }
    (out / "manifest.json").write_text(json.dumps(manifest, indent=1, default=str), encoding="utf-8")
    print(f"wrote {out} ({len(written)} files); {len(errors)} failed task(s), "
          f"{manifest['reconciliation_failures']} reconciliation failure(s); see manifest.json")
    if big:
        print(f"TOO BIG FOR GIT (over 90 MB): {', '.join(big)}. Do not commit these; say how big they are.")
    if not_done:
        print(f"{not_done} task(s) not done: the files above are INCOMPLETE. Run the same command again.")
    return 1 if not_done else 0


if __name__ == "__main__":
    sys.exit(main())
