#!/usr/bin/env python3
"""Read a NAS export (exports/nas_stats/<date>/) and write the tables the review of it needs.

Runs on the laptop; reads only the export folder and data/dnssec_rfc_categories_69.csv.

    python scripts/nas/review_export.py                       # newest export
    python scripts/nas/review_export.py exports/nas_stats/2026-12-11

Writes <export>/review/:

    fast_slow_never.csv        every feature of the bottom-up stage table, sorted into
                               fast / slow / stuck / never, with years from the RFC and
                               the sources (TLDs, RIRs) where it is at 10% or more today
    nsec3_drop_groups.csv      per TLD, the groups of names (same iteration count) that
                               switched to 0 iterations in the 2024-25 drop
    nsec3_switches.csv         every abrupt switch since 2021 of a group of names away from
                               one iteration count (falls by half or more within a few months)
    nsec3_zero_share_monthly.csv   share of NSEC3 names with 0 iterations, per TLD and month
    josh_vs_main_ds_share.csv  DS share in Josh's per-TLD tables (src/*_month.csv, copied as
                               host/untracked/src/) against the main pipeline's, per month

Shares are of names (domain-days), never of zones. The Phase 7 outputs are not redone here:
run the three analysis scripts with DNSSEC_SERVER_RUN / DNSSEC_PANEL_RUN pointing at
<export>/timelines/*.parquet in a scratch worktree (they overwrite out/analysis/), see README.md.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from openintel_rfc.timeline_analysis import prevalence_series  # noqa: E402

CATEGORIES = ROOT / "data" / "dnssec_rfc_categories_69.csv"
FAST_YEARS = 3.0                     # reached 10% within this many years of the RFC = fast
NOT_MEASURED = {"nsec3_empty_salt": "salt is not recorded in the timeline (every value reads 'present')"}
DROP_WINDOW = ("2024-06", "2025-12")


def months_between(a: str, b: str) -> float | None:
    if not isinstance(a, str) or not isinstance(b, str):
        return None
    pa, pb = pd.Period(a[:7], "M"), pd.Period(b[:7], "M")
    return round((pb - pa).n / 12, 2)


def classify(r: pd.Series) -> str:
    if r.key in NOT_MEASURED:
        return "not measured"
    if r.state == "no_corpus_coverage":
        return "not in this data"
    if r.state == "residue" or str(r.group).startswith("F_"):
        return "deprecation (left out)"
    if str(r.left_censored) == "True":
        return "in use before the data starts"
    if r.state == "scanned_no_match":
        return "never seen"
    if pd.isna(r.t2_partial_usage):
        return "never above 1%"
    if pd.isna(r.t3_common_usage):
        return "stuck between 1% and 10%"
    return "fast" if months_between(r.published, r.t3_common_usage) <= FAST_YEARS else "slow"


def fast_slow_never(export: Path, timeline: pd.DataFrame) -> pd.DataFrame:
    bu = pd.read_csv(export / "stages" / "server" / "bottom_up.csv")
    cats = pd.read_csv(CATEGORIES)
    cats["rfc"] = "RFC " + cats.rfc_number.astype(str)
    bu = bu.merge(cats[["rfc", "category"]], on="rfc", how="left")
    sources = sorted(s for s in timeline.source.unique() if not str(s).startswith("_pooled"))
    rows = []
    for _, r in bu.iterrows():
        where = []
        if isinstance(r.dimension, str) and isinstance(r.value, str) and r.state not in ("no_corpus_coverage",):
            for s in sources:
                ps = prevalence_series(timeline, r.dimension, r.value, sources=[s])
                if not ps.empty and ps.share_pct.iloc[-1] >= 10:
                    where.append(f"{s} {ps.share_pct.iloc[-1]:.0f}%")
        rows.append({
            "class": classify(r), "key": r.key, "label": r.label, "rfc": r.rfc, "published": r.published,
            "category": r.category, "group": r.group,
            "first_seen": r.t1_first_seen, "reached_1pct": r.t2_partial_usage, "reached_10pct": r.t3_common_usage,
            "years_to_first_seen": months_between(r.published, r.t1_first_seen),
            "years_to_1pct": months_between(r.published, r.t2_partial_usage),
            "years_to_10pct": months_between(r.published, r.t3_common_usage),
            "peak_pct": r.peak_share_pct, "peak_month": r.peak_month, "now_pct": r.current_share_pct,
            "at_10pct_or_more_now_in": ", ".join(where), "note": NOT_MEASURED.get(r.key, ""),
        })
    order = ["fast", "slow", "stuck between 1% and 10%", "never above 1%", "never seen",
             "in use before the data starts", "deprecation (left out)", "not in this data", "not measured"]
    out = pd.DataFrame(rows)
    out["_o"] = out["class"].map(order.index)
    return out.sort_values(["_o", "years_to_10pct", "years_to_1pct", "rfc"]).drop(columns="_o")


def nsec3(timeline: pd.DataFrame, drops: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    f = timeline[(timeline.basis == "zonefile") & (timeline.value != "_total")]
    it = f[f.dimension == "nsec3_iterations"]
    share = it.pivot_table(index=["source", "month"], columns="value", values="domain_days", aggfunc="sum").fillna(0)
    share = share.div(share.sum(axis=1), axis=0) * 100
    zero = share.get("0", pd.Series(0.0, index=share.index)).rename("zero_iterations_pct").reset_index()
    names = (f[(f.dimension == "rr_type") & (f.value == "NSEC3")]
             .groupby(["source", "month"]).domains_peak.sum().rename("nsec3_names"))
    zero = zero.merge(names.reset_index(), on=["source", "month"], how="left")
    oo = f[f.dimension == "nsec3_optout"].pivot_table(index=["source", "month"], columns="value",
                                                     values="domain_days", aggfunc="sum").fillna(0)
    optout = (oo.get("1", 0) / oo.sum(axis=1) * 100).rename("optout_pct")
    rows = []
    for _, d in drops.iterrows():
        src, dm = d.source, d.largest_1m_fall_month
        if not isinstance(dm, str) or src not in share.index.get_level_values(0):
            continue
        before, after = str(pd.Period(dm, "M") - 2), str(pd.Period(dm, "M") + 2)
        s = share.loc[src]
        if before not in s.index or after not in s.index:
            continue
        n_before = names.get((src, before), float("nan"))
        n_after = names.get((src, after), float("nan"))
        moved = (s.loc[before] - s.loc[after]).sort_values(ascending=False)
        for v, fall in moved.items():
            if v == "0" or fall < 1:
                continue
            # the month-by-month path shows when the group switched
            path = {m: round(s.loc[m, v], 1) for m in (str(pd.Period(dm, "M") + k) for k in range(-3, 3)) if m in s.index}
            rows.append({"source": src, "drop_month": dm, "iterations": v,
                         "share_before_pct": round(s.loc[before, v], 1), "share_after_pct": round(s.loc[after, v], 1),
                         "names_before_approx": int(round(s.loc[before, v] / 100 * n_before)),
                         "names_after_approx": int(round(s.loc[after, v] / 100 * n_after)),
                         "optout_before_pct": round(optout.get((src, before), float("nan")), 1),
                         "optout_after_pct": round(optout.get((src, after), float("nan")), 1),
                         "share_by_month": " ".join(f"{m}:{x:g}" for m, x in path.items()),
                         "before_month": before, "after_month": after})
    return pd.DataFrame(rows), zero


def nsec3_switches(timeline: pd.DataFrame, since: str = "2021-01", min_fall_pp: float = 3.0) -> pd.DataFrame:
    """Every abrupt switch of a group of names away from one iteration count, per TLD.

    A switch starts in a month where the group's share of NSEC3 names falls by at least
    `min_fall_pp` points, runs while it keeps falling by at least 1 point a month, and counts
    only if the group ends at half its starting share or less. That is what one operator (or one
    software default) changing many zones at once looks like; a slow drift does not qualify.
    """
    f = timeline[(timeline.basis == "zonefile") & (timeline.value != "_total") & (timeline.month >= since)]
    it = f[f.dimension == "nsec3_iterations"]
    share = it.pivot_table(index=["source", "month"], columns="value", values="domain_days", aggfunc="sum").fillna(0)
    share = share.div(share.sum(axis=1), axis=0) * 100
    names = (f[(f.dimension == "rr_type") & (f.value == "NSEC3")]
             .groupby(["source", "month"]).domains_peak.sum())
    oo = f[f.dimension == "nsec3_optout"].pivot_table(index=["source", "month"], columns="value",
                                                     values="domain_days", aggfunc="sum").fillna(0)
    optout = oo.get("1", 0) / oo.sum(axis=1) * 100
    rows = []
    for src in share.index.get_level_values(0).unique():
        s = share.loc[src].sort_index()
        months = list(s.index)
        for v in s.columns:
            if v == "0":
                continue
            x = s[v].tolist()
            i = 1
            while i < len(x):
                if x[i - 1] - x[i] >= min_fall_pp:
                    j = i
                    while j + 1 < len(x) and x[j] - x[j + 1] >= 1:
                        j += 1
                    start, end = x[i - 1], x[j]
                    if end <= start / 2:
                        b, e = months[i - 1], months[j]
                        zero_b = s.loc[b].get("0", 0.0)
                        zero_e = s.loc[e].get("0", 0.0)
                        rows.append({"source": src, "iterations": v, "last_month_before": b, "first_month_after": e,
                                     "months": j - i + 1, "share_before_pct": round(start, 1),
                                     "share_after_pct": round(end, 1),
                                     "names_before_approx": int(round(start / 100 * names.get((src, b), 0))),
                                     "zero_iterations_before_pct": round(zero_b, 1),
                                     "zero_iterations_after_pct": round(zero_e, 1),
                                     "optout_before_pct": round(optout.get((src, b), float("nan")), 1),
                                     "optout_after_pct": round(optout.get((src, e), float("nan")), 1)})
                    i = j + 1
                else:
                    i += 1
    out = pd.DataFrame(rows)
    return out.sort_values(["first_month_after", "source", "names_before_approx"],
                           ascending=[True, True, False]) if not out.empty else out


def josh_vs_main(export: Path) -> pd.DataFrame:
    ours = pd.read_csv(export / "adoption" / "adoption_monthly.csv")
    ours = ours[ours.metric == "ds"][["corpus", "source", "month", "share_pct"]].rename(columns={"share_pct": "main_ds_pct"})
    frames = []
    for p in sorted((export / "host" / "untracked" / "src").glob("*_month.csv")) + \
            sorted((export / "host" / "prevalence").glob("*_month*.csv")):
        df = pd.read_csv(p)
        if not {"tld", "month", "ds_prevalence", "n_domains"} <= set(df.columns):
            continue
        frames.append(df.assign(file=p.name))
    if not frames:
        return pd.DataFrame()
    j = pd.concat(frames).drop_duplicates(["tld", "month"])
    j = j.rename(columns={"tld": "source", "n_domains": "josh_names"})
    j["josh_ds_pct"] = j.ds_prevalence * 100
    m = ours.merge(j[["source", "month", "josh_ds_pct", "josh_names", "ds_count", "file"]], on=["source", "month"], how="inner")
    m["ratio_main_to_josh"] = (m.main_ds_pct / m.josh_ds_pct).round(2)
    return m.sort_values(["corpus", "source", "month"])


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("export", nargs="?", help="exports/nas_stats/<date> (default: the newest)")
    a = p.parse_args(argv)
    export = Path(a.export) if a.export else sorted((ROOT / "exports" / "nas_stats").glob("20*"))[-1]
    export = export if export.is_absolute() else ROOT / export
    out = export / "review"
    out.mkdir(exist_ok=True)
    timeline = pd.read_parquet(export / "timelines" / "server_timeline_monthly.parquet")

    fsn = fast_slow_never(export, timeline)
    fsn.to_csv(out / "fast_slow_never.csv", index=False)
    drops = pd.read_csv(export / "nsec3" / "nsec3_drops.csv")
    drops = drops[(drops.series == "iter_gt0") & (drops.largest_1m_fall_pp <= -10)]   # a real drop, not noise
    groups, zero = nsec3(timeline, drops)
    groups.to_csv(out / "nsec3_drop_groups.csv", index=False)
    switches = nsec3_switches(timeline)
    switches.to_csv(out / "nsec3_switches.csv", index=False)
    zero[(zero.month >= "2022-01")].round(2).to_csv(out / "nsec3_zero_share_monthly.csv", index=False)
    jm = josh_vs_main(export)
    jm.to_csv(out / "josh_vs_main_ds_share.csv", index=False)

    print(f"wrote {out}")
    print(fsn["class"].value_counts().to_string())
    if not groups.empty:
        print(groups[["source", "drop_month", "iterations", "share_before_pct", "share_after_pct",
                      "names_before_approx", "optout_before_pct", "optout_after_pct"]].to_string(index=False))
    if not switches.empty:
        print(switches.to_string(index=False))
    if not jm.empty:
        print(jm.groupby("corpus").ratio_main_to_josh.describe().round(2).to_string())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
