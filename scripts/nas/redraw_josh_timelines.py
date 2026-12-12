"""Redraw Josh's forward per-TLD timeline charts with the right denominator.

Josh's rollup (`parallel_effort.cli rollup`) divides by every name OpenINTEL
queried in the TLD -- `www.`, `mail.` and the other sub-names as well as the
registered domains -- but only a registered domain can have a DS record. So his
forward DS share is about 2.6 times too low, and its 2024-26 direction can flip
(.ch). His reverse (RIR) tables match the main pipeline and are left alone.
.fed.us is skipped: the main pipeline sees at most 5 registered domains there and
leaves the share blank, so Josh's .fed.us chart is about host names, not domains.

This builds the same per-(tld, month) table his `timeline` command reads, from
the export's `adoption/adoption_monthly.csv` (main pipeline: share of registered
domains, counted as names that answered with NS records), and draws his four chart variants with his own `plot_tld_timeline`,
unchanged. Only the data differs. `n_domains` is the most domains seen on one
day that month and the `*_count` columns are share x n_domains, so the counts
are approximate; the charts plot only the shares.

Checked 12 Dec: his DS and DNSKEY counts match the main pipeline's within about 1.5%
(median month), so only the base changes. RRSIG does not: the main pipeline counts
RRSIGs over the DNSKEY set, his counts every name with any RRSIG (about 3x).

    python scripts/nas/redraw_josh_timelines.py exports/nas_stats/2026-12-11

Writes <export>/review/josh_timelines_fixed/: forward_tld_month_fixed.csv and
.parquet, <tld>_timeline{,_EVENTS,_RFCs,_PAPER_CVE}.png, and
ds_share_josh_vs_fixed.png (his DS share against the fixed one, per TLD).
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.dates as mdates  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "src"))
from parallel_effort import timeline_plot as tp  # noqa: E402

# Josh's file suffix -> the events he drew on it (from his regen scripts and git log).
VARIANTS = {
    "": ["rfc", "software_support", "distro_ship", "cve", "sentiment"],  # 'all' as of 5 Nov
    "_EVENTS": ["sentiment", "cve"],                                      # regen.sh
    "_RFCs": ["rfc"],
    "_PAPER_CVE": ["paper_cve"],
}
COLS = ["tld", "month", "n_domains", "ds_count", "ds_prevalence", "dnskey_count",
        "dnskey_prevalence", "rrsig_count", "rrsig_prevalence"]


def josh_tlds(export: Path) -> list[str]:
    return sorted(p.name.removesuffix("_tld_month.csv")
                  for p in (export / "host" / "untracked" / "src").glob("*_tld_month.csv"))


def fixed_table(export: Path, tlds: list[str]) -> pd.DataFrame:
    a = pd.read_csv(export / "adoption" / "adoption_monthly.csv")
    a = a[(a.corpus == "forward") & a.source.isin(tlds) & a.share_pct.notna()]
    share = a.pivot_table(index=["source", "month"], columns="metric", values="share_pct")
    n = a[a.metric == "ds"].set_index(["source", "month"]).denominator_peak
    out = pd.DataFrame({"n_domains": n.round().astype("int64")}).join(share)
    for m in ("ds", "dnskey", "rrsig"):
        out[f"{m}_prevalence"] = out[m] / 100
        out[f"{m}_count"] = (out[f"{m}_prevalence"] * out.n_domains).round().astype("int64")
    out = out.reset_index().rename(columns={"source": "tld"})
    return out[COLS].sort_values(["tld", "month"]).reset_index(drop=True)


def josh_table(export: Path, tld: str) -> pd.DataFrame:
    j = pd.read_csv(export / "host" / "untracked" / "src" / f"{tld}_tld_month.csv")
    return j[j.tld == tld]  # drops his one-off 'opencc' / 'closedcc' rows


def compare_chart(export: Path, fixed: pd.DataFrame, tlds: list[str], path: Path) -> pd.DataFrame:
    cols = 4
    rows = -(-len(tlds) // cols)
    fig, axes = plt.subplots(rows, cols, figsize=(16, 3.6 * rows), sharey=True)
    axes = axes.ravel()
    summary = []
    for ax, tld in zip(axes, tlds):
        f = fixed[fixed.tld == tld]
        j = josh_table(export, tld)
        fx = pd.PeriodIndex(f.month, freq="M").to_timestamp()
        jx = pd.PeriodIndex(j.month, freq="M").to_timestamp()
        ax.plot(jx, j.ds_prevalence * 100, color="#9a9a9a", lw=2, label="Josh's chart (every name)")
        ax.plot(fx, f.ds_prevalence * 100, color="#1f5fbf", lw=2, label="Fixed (registered domains)")
        for x, y, c in ((fx[-1], f.ds_prevalence.iloc[-1] * 100, "#1f5fbf"),
                        (jx[-1], j.ds_prevalence.iloc[-1] * 100, "#5c5c5c")):
            ax.annotate(f"{y:.1f}%", (x, y), xytext=(4, 0), textcoords="offset points",
                        va="center", fontsize=9, color=c)
        ax.set_title(f".{tld}", loc="left", fontweight="bold")
        ax.grid(axis="y", color="#e2e2e2")
        ax.spines[["top", "right"]].set_visible(False)
        ax.set_ylim(0, 100)
        years = (fx[-1].year - fx[0].year)
        ax.xaxis.set_major_locator(mdates.YearLocator(base=2 if years > 6 else 1))
        ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
        m = f.merge(j, on="month", suffixes=("_fixed", "_josh"))
        last = m.iloc[-1]
        summary.append({"tld": tld, "last_month": last.month,
                        "josh_ds_pct": round(last.ds_prevalence_josh * 100, 2),
                        "fixed_ds_pct": round(last.ds_prevalence_fixed * 100, 2),
                        "ratio": round(last.ds_prevalence_fixed / last.ds_prevalence_josh, 2),
                        "josh_names": int(last.n_domains_josh),
                        "fixed_domains": int(last.n_domains_fixed)})
    for ax in axes[len(tlds):]:
        ax.set_visible(False)
    axes[0].set_ylabel("DS share, %")
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="upper right", frameon=False, ncol=2)
    fig.suptitle("DS share per TLD: Josh's timeline charts vs. the same data divided by registered domains",
                 x=0.01, ha="left", fontsize=13)
    fig.text(0.01, 0.01, "The 2017-19 jumps in .se, .nu and .gov (both lines) are changes in which names "
             "were measured, not in adoption. Source: export adoption/adoption_monthly.csv and "
             "host/untracked/src/<tld>_tld_month.csv.", fontsize=9, color="#5c5c5c")
    fig.tight_layout(rect=(0, 0.03, 1, 0.95))
    fig.savefig(path, dpi=150)
    plt.close(fig)
    return pd.DataFrame(summary)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("export", type=Path)
    ap.add_argument("--out", type=Path, default=None)
    args = ap.parse_args()
    export = args.export
    out = args.out or export / "review" / "josh_timelines_fixed"
    out.mkdir(parents=True, exist_ok=True)

    tlds = josh_tlds(export)
    fixed = fixed_table(export, tlds)
    skipped = [t for t in tlds if t not in set(fixed.tld)]
    tlds = [t for t in tlds if t not in skipped]
    fixed.to_csv(out / "forward_tld_month_fixed.csv", index=False)
    fixed.to_parquet(out / "forward_tld_month_fixed.parquet", index=False)

    for tld in tlds:
        for suffix, events in VARIANTS.items():
            tp.plot_tld_timeline(out / "forward_tld_month_fixed.parquet", tld,
                                 events=tp.expand_event_names(events),
                                 out_path=out / f"{tld}_timeline{suffix}.png")
            plt.close("all")
    summary = compare_chart(export, fixed, tlds, out / "ds_share_josh_vs_fixed.png")
    print(summary.to_string(index=False))
    if skipped:
        print("no share in the main pipeline, not redrawn:", ", ".join(skipped))
    print(f"wrote {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
