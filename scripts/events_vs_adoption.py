#!/usr/bin/env python3
"""Do papers, blog posts or RFC publications move DNSSEC adoption? (first look, not a locked claim)

Tests these event sets exactly as Phase 7 tested software releases (q1, prevalence family). It reuses
the machinery of scripts/software_vs_adoption.py unchanged: series, detrending, the step12 and
transient3 statistics, measurement-break masking, and the circular-shift null.

Event sets
    rfc                 RFC publication months (data/dnssec_rfc_categories_69.csv)
    papers              every paper in data/papers/cve_papers.json, at its first public date
    papers_attack       papers with kind == attack
    papers_measurement  papers with kind in {measurement, usability}
    blogs_positive / blogs_negative   data/sentiments/*.json (hand-picked, 7 + 7)
    papers_and_blogs    papers + both blog sets

Adoption metrics: DS, DNSKEY and RRSIG prevalence per forward TLD; DS prevalence on the strict
reverse panel (_pooled-afrinic-arin). Which run is read follows scripts/_run_paths.py
(DNSSEC_SERVER_RUN / DNSSEC_PANEL_RUN), so the same command works on the local run and on the
full NAS run.

    python scripts/events_vs_adoption.py --out out/analysis/events_vs_adoption

Outputs (in --out): tests_{masked,unmasked}.csv, per_event_{masked,unmasked}.csv,
summary_by_event_set_*.csv, summary_by_metric_*.csv, per_event_summary_*.csv,
metric_agreement.csv, verdict_agreement.csv, events_used.json, summary.json.
Masked results are the primary ones (measurement breaks removed).
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import _run_paths  # noqa: E402
import software_vs_adoption as sva  # noqa: E402

RFC_CSV = ROOT / "data" / "dnssec_rfc_categories_69.csv"
PAPERS_JSON = ROOT / "data" / "papers" / "cve_papers.json"
SENTIMENTS_DIR = ROOT / "data" / "sentiments"
PAPER_DATE_FIELDS = ("preprint_date", "publication_date", "approx_date")
UNUSUAL_P = 0.10


def paper_dates(path: Path, kinds=None) -> list[tuple[str, str]]:
    """(paper_id, first public date) for every dated paper, optionally only some kinds."""
    out = []
    for p in json.loads(Path(path).read_text("utf-8"))["papers"]:
        if kinds and p.get("kind") not in kinds:
            continue
        ds = [p[f] for f in PAPER_DATE_FIELDS if p.get(f)]
        if ds:
            out.append((p["paper_id"], min(ds)))
    return out


def load_events(rfc_csv: Path = RFC_CSV, papers_json: Path = PAPERS_JSON,
                sentiments_dir: Path = SENTIMENTS_DIR) -> dict[str, list[tuple[str, str]]]:
    ev: dict[str, list[tuple[str, str]]] = {}
    with Path(rfc_csv).open(encoding="utf-8") as fh:
        ev["rfc"] = [(f"RFC {r['rfc_number']}", r["release_date"] + "-01") for r in csv.DictReader(fh)]
    ev["papers"] = paper_dates(papers_json)
    ev["papers_attack"] = paper_dates(papers_json, {"attack"})
    ev["papers_measurement"] = paper_dates(papers_json, {"measurement", "usability"})
    for side in ("positive", "negative"):
        js = json.loads((Path(sentiments_dir) / f"{side}_sentiments.json").read_text("utf-8"))["sentiments"]
        ev[f"blogs_{side}"] = [(s["sentimentID"], s["Publication Date"]) for s in js]
    ev["papers_and_blogs"] = ev["papers"] + ev["blogs_positive"] + ev["blogs_negative"]
    return ev


def use_all_forward_sources(data) -> list[str]:
    """Same rule as software_vs_adoption.main(): known TLDs first, then any other forward source."""
    present = set(data.srv.loc[data.srv.basis == "zonefile", "source"].unique())
    sva.FORWARD_TLDS = [t for t in sva.FORWARD_TLDS if t in present] + sorted(present - set(sva.FORWARD_TLDS))
    return sva.FORWARD_TLDS


def run(data, events, mask: bool) -> tuple[pd.DataFrame, pd.DataFrame]:
    rows, per_event = [], []
    for name, evs in events.items():
        months = sorted({sva.m2i(d[:7]) for _, d in evs})
        for obs in sva.PREV_OBS:
            for corpus, src in sva.corpora_for(obs):
                s = sva.Series(data, obs, corpus, src)
                if mask and s.ok:
                    s.apply_break_mask()
                if not s.ok or s.first_valid is None or s.present_months < sva.MIN_PRESENT:
                    continue
                for test in sva.Q1_TESTS:
                    base = dict(event_set=name, metric=obs, corpus=corpus, source=src, test=test, masked=mask)
                    tm = s.testable_months(test)
                    if len(tm) == 0:
                        continue
                    a, b = int(tm.min()), int(tm.max())
                    span = b - a + 1
                    in_win = [m for m in months if a <= m <= b and not math.isnan(s.at(test, m))]
                    if span < sva.Q1_MIN_WINDOW or not in_win or len(in_win) / span > sva.Q1_MAX_OCC:
                        rows.append({**base, "status": "no test", "events_in_window": len(in_win)})
                        continue
                    vals = s.at_arr(test, tm)
                    lo, hi = np.percentile(vals, sva.BAND)
                    key = f"events|{name}|{test}|{obs}|{corpus}|{src}|{mask}"
                    res = sva.shift_test(lambda ms: s.at_arr(test, ms), months, a, b, sva.rng_for(key), lo, hi)
                    if not res or res.get("no_offsets") or len(res["null_mean"]) == 0:
                        rows.append({**base, "status": "no test", "events_in_window": len(in_win)})
                        continue
                    p = sva.two_sided(res["null_mean"], res["obs_mean"])
                    rows.append({**base, "status": "tested", "window": f"{sva.i2m(a)}..{sva.i2m(b)}",
                                 "events_in_window": len(in_win), "observed_mean": res["obs_mean"],
                                 "null_p5": float(np.percentile(res["null_mean"], 5)),
                                 "null_p95": float(np.percentile(res["null_mean"], 95)),
                                 "p_two_sided": p, "unusual": bool(p < UNUSUAL_P),
                                 "direction": ("up" if res["obs_mean"] > np.median(res["null_mean"]) else "down"),
                                 "share_events_outside_band": res["obs_out"],
                                 "null_share_outside": float(res["null_out"].mean())})
                    for lab, d in evs:
                        mi = sva.m2i(d[:7])
                        v = s.at(test, mi)
                        if a <= mi <= b and not math.isnan(v):
                            per_event.append({**base, "event": lab, "date": d, "value": v,
                                              "outside_band": bool(v < lo or v > hi),
                                              "direction": "up" if v > hi else "down" if v < lo else ""})
    return pd.DataFrame(rows), pd.DataFrame(per_event)


def metric_agreement(data, mask: bool) -> pd.DataFrame:
    """How far the three adoption counts agree, per forward TLD: correlation of levels and of monthly
    changes, mean and largest gap, and overlap of the months each count flags as unusual (step12
    outside its own 90% band)."""
    out = []
    for src in sva.FORWARD_TLDS:
        ser = {}
        for obs in sva.PREV_OBS:
            s = sva.Series(data, obs, "forward", src)
            if mask and s.ok:
                s.apply_break_mask()
            if s.ok and s.first_valid is not None:
                ser[obs] = s
        if len(ser) < 2:
            continue
        lv = pd.DataFrame({o: s.share for o, s in ser.items()}).dropna()
        flags = {}
        for o, s in ser.items():
            st = pd.Series(s.stat["step12"], index=s.share.index).dropna()
            if len(st) < 12:
                continue
            lo, hi = np.percentile(st, sva.BAND)
            flags[o] = set(st[(st < lo) | (st > hi)].index)
        row = {"source": src, "masked": mask, "months": len(lv),
               "first_month": lv.index.min() if len(lv) else None,
               "last_month": lv.index.max() if len(lv) else None}
        for o in sva.PREV_OBS:
            row[f"{o[:-5]}_mean"] = lv[o].mean() if o in lv else None
        for a, b in (("ds_prev", "dnskey_prev"), ("ds_prev", "rrsig_prev"), ("dnskey_prev", "rrsig_prev")):
            tag = f"{a[:-5]}_{b[:-5]}"
            if a in lv and b in lv and len(lv) > 3:
                row[f"r_level_{tag}"] = lv[a].corr(lv[b])
                row[f"r_change_{tag}"] = lv[a].diff().corr(lv[b].diff())
                gap = lv[b] - lv[a]
                row[f"mean_gap_{tag}_pp"] = gap.mean()
                row[f"max_abs_gap_{tag}_pp"] = gap.abs().max()
            if a in flags and b in flags:
                u = flags[a] | flags[b]
                row[f"flag_overlap_{tag}"] = len(flags[a] & flags[b]) / len(u) if u else None
        out.append(row)
    return pd.DataFrame(out)


def verdict_agreement(tests: pd.DataFrame) -> pd.DataFrame:
    """One row per (event set, corpus, source, test) tested on at least two counts: do DS, DNSKEY and
    RRSIG give the same verdict? (The inventory's "47 of 54" is this table, masked, on the local run.)"""
    t = tests[tests.status == "tested"]
    rows = []
    for (es, corpus, src, test), g in t.groupby(["event_set", "corpus", "source", "test"]):
        if len(g) < 2:
            continue
        rows.append({"event_set": es, "corpus": corpus, "source": src, "test": test,
                     "metrics": ",".join(sorted(g.metric)), "unusual_by": ",".join(sorted(g.metric[g.unusual])),
                     "agree": bool(g.unusual.nunique() == 1),
                     "p_min": float(g.p_two_sided.min()), "p_max": float(g.p_two_sided.max())})
    return pd.DataFrame(rows)


def summarise(df: pd.DataFrame):
    t = df[df.status == "tested"]
    g = t.groupby(["event_set", "test"]).agg(tests=("unusual", "size"), unusual=("unusual", "sum"))
    g["random_months_give"] = (g["tests"] * UNUSUAL_P).round(1)
    m = t.groupby(["metric", "corpus", "test"]).agg(tests=("unusual", "size"), unusual=("unusual", "sum"))
    m["random_months_give"] = (m["tests"] * UNUSUAL_P).round(1)
    return g, m


#: Event sets counted in the headline (the inventory page's "0 of 29" / "11 of 95" on the local run).
#: papers_attack and papers_measurement are left out because they are subsets of papers.
HEADLINE_SETS = ("rfc", "papers", "blogs_positive", "blogs_negative", "papers_and_blogs")


def headline(tests: pd.DataFrame) -> dict:
    """Headline counts per test, over HEADLINE_SETS and all three counts (DS, DNSKEY, RRSIG)."""
    t = tests[(tests.status == "tested") & tests.event_set.isin(HEADLINE_SETS)]
    out = {}
    for test, g in t.groupby("test"):
        u = g[g.unusual]
        out[test] = {"tests": int(len(g)), "unusual": int(len(u)),
                     "random_months_give": round(len(g) * UNUSUAL_P, 1),
                     "unusual_up": int((u.direction == "up").sum()),
                     "unusual_down": int((u.direction == "down").sum())}
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--out", default=str(ROOT / "out" / "analysis" / "events_vs_adoption"))
    ap.add_argument("--rfc-csv", default=str(RFC_CSV))
    ap.add_argument("--papers", default=str(PAPERS_JSON))
    a = ap.parse_args(argv)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)

    data = sva.Data()
    srcs = use_all_forward_sources(data)
    sva.MEASUREMENT_BREAKS = sva.find_breaks(data)
    print(f"reading {_run_paths.describe()}; forward sources: {', '.join(srcs)}")
    events = load_events(Path(a.rfc_csv), Path(a.papers))
    (out / "events_used.json").write_text(json.dumps(events, indent=1), encoding="utf-8")

    summary = {"inputs": _run_paths.inputs_record(), "forward_sources": srcs,
               "measurement_breaks": sva.MEASUREMENT_BREAKS, "unusual_rule": f"p < {UNUSUAL_P}",
               "event_counts": {k: len(v) for k, v in events.items()}}
    for mask in (True, False):
        tag = "masked" if mask else "unmasked"
        df, pe = run(data, events, mask)
        df.to_csv(out / f"tests_{tag}.csv", index=False)
        pe.to_csv(out / f"per_event_{tag}.csv", index=False)
        g, m = summarise(df)
        g.to_csv(out / f"summary_by_event_set_{tag}.csv")
        m.to_csv(out / f"summary_by_metric_{tag}.csv")
        if len(pe):
            pt = pe.groupby(["event_set", "test"]).agg(event_metric_pairs=("outside_band", "size"),
                                                       outside_90_band=("outside_band", "sum"))
            pt["random_months_give"] = (pt.event_metric_pairs * UNUSUAL_P).round(1)
            pt.to_csv(out / f"per_event_summary_{tag}.csv")
        va = verdict_agreement(df)
        va.to_csv(out / f"verdict_agreement_{tag}.csv", index=False)
        summary[tag] = {"headline": headline(df),
                        "verdict_agreement": {"cells": int(len(va)), "agree": int(va.agree.sum()) if len(va) else 0}}
        print(f"\n=== {tag}: by event set ===\n{g.to_string()}")
    ag = pd.concat([metric_agreement(data, True), metric_agreement(data, False)], ignore_index=True)
    ag.to_csv(out / "metric_agreement.csv", index=False)
    (out / "summary.json").write_text(json.dumps(summary, indent=1, default=str), encoding="utf-8")
    print(f"\n=== metric agreement (forward) ===\n{ag.round(3).to_string()}\n\nwritten to {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
