#!/usr/bin/env python3
"""Export the statistics we need from the full OpenINTEL run on the NAS host, in one command.

The full run (all TLDs to 2026-09, built by scripts/run_openintel_full.py) lives only on the host
that can reach the NAS. This script runs THERE. It reads only the run's two small monthly tables
(aggregate counts per source, month, dimension and value; no domain names) and the analysis
outputs, and writes a folder of CSV/JSON plus SUMMARY.md that can be committed or sent back.

    # 1. check that it finds the run (reads nothing big, writes nothing)
    python scripts/nas/export_stats.py --check

    # 2. export everything (a few minutes; the event test is the slow part)
    python scripts/nas/export_stats.py

    # the run somewhere else
    python scripts/nas/export_stats.py --run-dir /path/to/openintel_full
    python scripts/nas/export_stats.py --server-run DIR --panel-run DIR

    # run from a separate worktree of this branch, reading your usual checkout
    python scripts/nas/export_stats.py --host-repo /path/to/your/rfc_adoption

Which run is read: --server-run/--panel-run, else DNSSEC_SERVER_RUN/DNSSEC_PANEL_RUN, else
<run-dir>/server and <run-dir>/panel (run-dir defaults to out/openintel_full, the default of
scripts/run_openintel_full.py). Relative paths are read from --host-repo, the checkout that holds the
run (default: this checkout).

Blocks (all by default; pick with --block, drop with --skip). One block failing never stops the
others; its traceback goes to errors/<block>.txt and SUMMARY.md says so.

    inputs      manifest: host, git commit, package versions, input files with size and sha256
    coverage    months per source, gaps, measured days; the run's coverage.json and run_config.json
    adoption    DS / DNSKEY / RRSIG share per TLD per month, reverse DS share (panel and per RIR)
    nsec3       NSEC3 iteration shares per TLD per month and the month each TLD's share dropped
    algorithms  algorithm and digest shares per month; first month each value was seen
    stages      bottom-up / top-down stage analysis re-run on this run (first seen, partial, common)
    events      papers / blogs / RFCs vs adoption (scripts/events_vs_adoption.py) and metric agreement
    phase7      copies out/analysis/software_vs_adoption* and prevalence_metrics*, checks which run made them
    timelines   copies the two monthly tables themselves, so anything else can be recomputed off the NAS
    host        what exists on the host and not in git: the per-TLD prevalence tables the timeline charts
                are drawn from (copied), a file list of out/ and reporting/ (names, sizes, Parquet columns;
                no contents), the run folder's small reports, git state, unpushed commits, the diff of
                uncommitted changes and copies of small untracked source files. Nothing with domain names.

Output: exports/nas_stats/<YYYY-MM-DD>/ and the same folder as a .tar.gz next to it.
"""
from __future__ import annotations

import argparse
import contextlib
import hashlib
import io
import json
import os
import platform
import re
import shutil
import socket
import subprocess
import sys
import time
import traceback
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(ROOT / "src"))

BLOCKS = ("inputs", "coverage", "adoption", "nsec3", "algorithms", "stages", "events", "phase7", "timelines",
          "host")
SCHEMA_VERSION = 1
PANEL = "_pooled-afrinic-arin"

# Same rules as scripts/software_vs_adoption.py, so these numbers match Phase 7's.
MIN_DEN = 30                 # a share needs at least this many in the peak-day denominator
SHARE_COL = "domain_days"    # shares are the month's mean daily share
LOCAL_RUN_END = "2023-12"    # where the laptop's copy of the forward data stops

# metric -> ((numerator dim, values), (denominator dim, value)) per corpus
ADOPTION = {
    "forward": {
        "ds": (("rr_type", ["DS"]), ("rr_type", "NS")),
        "dnskey": (("algorithm_dnskey", ["_total"]), ("rr_type", "NS")),
        "rrsig": (("rrsig_type_covered", ["DNSKEY"]), ("rr_type", "NS")),
    },
    "reverse": {
        "ds": (("algorithm_ds", ["_total"]), ("all", "all")),
    },
}
NSEC3_SHARES = {  # column -> numerator values of nsec3_iterations (owner names, not zones)
    "iter0": ("eq", 0), "iter_gt0": ("gt", 0), "iter_gt10": ("gt", 10), "iter_gt50": ("gt", 50),
    "iter_gt100": ("gt", 100), "iter_gt150": ("gt", 150), "iter_gt500": ("gt", 500),
}
ALGO_DIMS = ("algorithm_dnskey", "algorithm_ds", "algorithm_rrsig", "digest_type_ds",
             "algorithm_cds", "digest_type_cds", "sha1_signing_ds")
PHASE7_FILES = ("software_vs_adoption.json", "software_vs_adoption*.csv", "prevalence_metrics.csv",
                "prevalence_metrics.json")
STAGE_PARTIAL_PCT, STAGE_COMMON_PCT, STAGE_MIN_NAMES = 1.0, 10.0, 10   # data/analysis_config.json

# host block: what is on the host and not in git
HOST_SCAN_DIRS = ("out", "reporting")
HOST_SUMMARISE = {".git", "__pycache__", ".ipynb_checkpoints", "node_modules", ".venv", "venv",
                  "checkpoints", "corpus", "spill", "shards", "exports"}   # counted, not listed
HOST_DIR_FILE_LIMIT = 300          # a folder with more files than this directly in it is counted, not listed
HOST_LIST_LIMIT = 50_000           # stop listing files after this many
HOST_COUNT_LIMIT = 100_000         # stop counting a summarised folder after this many files
SOURCE_DIRS = ("src", "scripts", "notebooks", "data", "docs", "tests", "reporting")
SOURCE_EXT = {".py", ".ipynb", ".sh", ".ps1", ".bat", ".md", ".txt", ".json", ".csv", ".toml", ".yaml",
              ".yml", ".cfg", ".ini"}
SOURCE_MAX_BYTES = 1_000_000
PATCH_MAX_BYTES = 5_000_000
RUN_FILE_MAX_BYTES = 5_000_000
PREVALENCE_COLS = {"tld", "month", "ds_prevalence"}        # parallel_effort `rollup` output
PREVALENCE_MAX_BYTES = 50_000_000
IDENTITY_COLS = {"domain", "domain_name", "query_name", "name", "qname", "fqdn", "zone"}   # never copied
SECRETISH = re.compile(r"(^|/)\.env|secret|token|credential|passw|api[_-]?key|id_rsa|\.pem$|\.key$|\.pfx$|\.p12$",
                       re.I)
# Run outputs that live inside a source folder (e.g. src/out/checkpoints/days/*.status.json) are not source.
HOST_RUN_DIR_NAMES = {"out", "exports"}
HOST_UNTRACKED_COPY_LIMIT = 500    # copy at most this many untracked files
HOST_SKIPPED_ROW_LIMIT = 2_000     # above this, untracked_skipped.csv is one row per folder and reason
# Credentials never leave the host: user:token@ in a remote URL, and the usual token shapes.
URL_USERINFO = re.compile(r"(?i)\b([a-z][a-z0-9+.-]*://)[^/\s@]+@")
CREDENTIAL = re.compile(r"gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|glpat-[A-Za-z0-9_-]{20,}"
                        r"|xox[abprs]-[A-Za-z0-9-]{10,}|AKIA[0-9A-Z]{16}|-----BEGIN [A-Z ]*PRIVATE KEY-----")


# ------------------------------------------------------------------ helpers --

def m2i(m: str) -> int:
    y, mo = m.split("-")
    return int(y) * 12 + int(mo) - 1


def i2m(i: int) -> str:
    return f"{i // 12:04d}-{i % 12 + 1:02d}"


def full_months(months) -> list[str]:
    months = sorted(months)
    return [i2m(i) for i in range(m2i(months[0]), m2i(months[-1]) + 1)] if months else []


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def file_record(path: Path) -> dict:
    if not path.exists():
        return {"path": str(path), "exists": False}
    st = path.stat()
    return {"path": str(path), "exists": True, "bytes": st.st_size, "sha256": sha256(path),
            "modified_utc": datetime.fromtimestamp(st.st_mtime, timezone.utc).isoformat(timespec="seconds")}


def write_csv(df: pd.DataFrame, path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(path, index=False, float_format="%.6g")
    return path


def write_json(obj, path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=1, default=_json_default) + "\n", encoding="utf-8")
    return path


def _json_default(o):
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        return None if np.isnan(o) else float(o)
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if isinstance(o, Path):
        return str(o)
    return str(o)


def _git(*args, repo: Path | None = None, strip: bool = True, timeout: int = 60) -> str | None:
    try:
        out = subprocess.run(["git", "-C", str(repo or ROOT), *args], capture_output=True, text=True,
                             timeout=timeout, check=True).stdout
        return out.strip() if strip else out
    except Exception:  # noqa: BLE001  (git missing or not a checkout: record None)
        return None


def _values(pv: pd.DataFrame, spec) -> list:
    """Columns of a pivot matching a value list or an ('eq'|'gt'|'lt', n) numeric rule."""
    if isinstance(spec, tuple):
        op, n = spec
        out = []
        for c in pv.columns:
            try:
                v = float(c)
            except (TypeError, ValueError):
                continue
            if (op == "gt" and v > n) or (op == "eq" and v == n) or (op == "lt" and v < n):
                out.append(c)
        return out
    return [c for c in spec if c in pv.columns]


class Timeline:
    """One run's timeline_monthly.parquet with cached pivots."""

    def __init__(self, path: Path):
        self.path = path
        self.df = pd.read_parquet(path)
        self.df["value"] = self.df["value"].astype(str)
        self._pv: dict = {}

    def sources(self, basis: str | None = None) -> list[str]:
        d = self.df if basis is None else self.df[self.df.basis == basis]
        return sorted(d.source.unique())

    def months(self, source: str) -> list[str]:
        return sorted(self.df.loc[self.df.source == source, "month"].unique())

    def pivot(self, source: str, dim: str, col: str) -> pd.DataFrame:
        key = (source, dim, col)
        if key not in self._pv:
            d = self.df[(self.df.source == source) & (self.df.dimension == dim)]
            self._pv[key] = d.pivot_table(index="month", columns="value", values=col, aggfunc="sum").fillna(0)
        return self._pv[key]

    def share(self, source: str, num: tuple, den: tuple) -> pd.DataFrame:
        """Month-indexed frame: share_pct, numerator, denominator (domain_days) and the peak-day
        denominator. Mirrors software_vs_adoption.share_series: domain_days for both counts, the
        MIN_DEN floor on the peak denominator, a complete month index (gaps stay NaN)."""
        (ndim, nval), (ddim, dval) = num, den
        months = self.months(source)
        full = full_months(months)
        npv = self.pivot(source, ndim, SHARE_COL)
        dpv = self.pivot(source, ddim, SHARE_COL)
        dpk = self.pivot(source, ddim, "domains_peak")
        cols = _values(npv, nval)
        n = (npv[cols].sum(axis=1) if cols else pd.Series(0.0, index=npv.index)).astype(float)
        n = n.reindex(months, fill_value=0.0)
        d = (dpv[dval] if dval in dpv.columns else pd.Series(0.0, index=dpv.index)).reindex(months, fill_value=0.0)
        dp = (dpk[dval] if dval in dpk.columns else pd.Series(0.0, index=dpk.index)).reindex(months, fill_value=0.0)
        out = pd.DataFrame({"numerator": n, "denominator": d, "denominator_peak": dp}).reindex(full)
        out["share_pct"] = 100.0 * out.numerator / out.denominator.where(out.denominator_peak >= MIN_DEN)
        out.index.name = "month"
        return out


# ------------------------------------------------------------------- context --

class Ctx:
    def __init__(self, a: argparse.Namespace):
        self.args = a
        self.out = Path(a.out)
        self.host_repo = host_repo(a)
        self.server_path, self.panel_path = resolve_runs(a)
        self.analysis_dir = Path(a.analysis_dir)
        if not self.analysis_dir.is_absolute():
            self.analysis_dir = self.host_repo / self.analysis_dir
        self.facts: dict = {}            # block -> facts for SUMMARY.md
        self._srv = self._pan = None

    @property
    def srv(self) -> Timeline:
        if self._srv is None:
            self._srv = Timeline(self.server_path)
        return self._srv

    @property
    def pan(self) -> Timeline:
        if self._pan is None:
            self._pan = Timeline(self.panel_path)
        return self._pan


def _as_parquet(p: Path) -> Path:
    return p if p.suffix == ".parquet" else p / "timeline_monthly.parquet"


def host_repo(a: argparse.Namespace) -> Path:
    """The checkout that holds the run and its analysis outputs (default: this one)."""
    return Path(a.host_repo).expanduser().resolve() if getattr(a, "host_repo", None) else ROOT


def resolve_runs(a: argparse.Namespace) -> tuple[Path, Path]:
    base = host_repo(a)
    run_dir = Path(a.run_dir)
    if not run_dir.is_absolute():
        run_dir = base / run_dir
    srv = a.server_run or os.environ.get("DNSSEC_SERVER_RUN", "").strip() or str(run_dir / "server")
    pan = a.panel_run or os.environ.get("DNSSEC_PANEL_RUN", "").strip() or str(run_dir / "panel")
    out = []
    for raw in (srv, pan):
        p = Path(raw)
        if not p.is_absolute():
            p = base / p
        out.append(_as_parquet(p).resolve())
    return out[0], out[1]


# -------------------------------------------------------------------- blocks --

def block_inputs(ctx: Ctx) -> dict:
    run_dir = ctx.server_path.parent.parent
    pkgs = {}
    for name in ("pandas", "numpy", "pyarrow", "duckdb", "pydantic"):
        try:
            pkgs[name] = __import__(name).__version__
        except Exception:  # noqa: BLE001
            pkgs[name] = None
    man = {
        "schema_version": SCHEMA_VERSION,
        "generated_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "host": socket.gethostname(), "python": platform.python_version(), "platform": platform.platform(),
        "packages": pkgs,
        "git": {"commit": _git("rev-parse", "HEAD"), "branch": _git("rev-parse", "--abbrev-ref", "HEAD"),
                "dirty_files": len((_git("status", "--porcelain") or "").splitlines())},
        "command": " ".join([Path(sys.argv[0]).name] + sys.argv[1:]),
        "inputs": {"server_timeline": file_record(ctx.server_path),
                   "panel_timeline": file_record(ctx.panel_path),
                   "run_config": file_record(run_dir / "run_config.json"),
                   "coverage": file_record(run_dir / "coverage.json")},
        "rules": {"min_denominator": MIN_DEN, "share_column": SHARE_COL,
                  "stage_thresholds": {"partial_pct": STAGE_PARTIAL_PCT, "common_pct": STAGE_COMMON_PCT,
                                       "min_names": STAGE_MIN_NAMES}},
    }
    for key, tl in (("server_timeline", ctx.srv), ("panel_timeline", ctx.pan)):
        man["inputs"][key]["rows"] = int(len(tl.df))
        man["inputs"][key]["months"] = [tl.df.month.min(), tl.df.month.max()]
    write_json(man, ctx.out / "manifest.json")
    return {"host": man["host"], "commit": man["git"]["commit"], "server": man["inputs"]["server_timeline"],
            "panel": man["inputs"]["panel_timeline"]}


def block_coverage(ctx: Ctx) -> dict:
    rows = []
    for name, tl in (("server", ctx.srv), ("panel", ctx.pan)):
        a = tl.df[tl.df.dimension == "all"]
        for (src, basis), g in tl.df.groupby(["source", "basis"]):
            months = sorted(g.month.unique())
            full = full_months(months)
            missing = sorted(set(full) - set(months))
            md = a[a.source == src].groupby("month").measured_days.max()
            rows.append({"run": name, "source": src, "basis": basis, "first_month": months[0],
                         "last_month": months[-1], "months_present": len(months), "months_in_span": len(full),
                         "missing_months": " ".join(missing),
                         "measured_days_min": int(md.min()) if len(md) else None,
                         "measured_days_median": float(md.median()) if len(md) else None})
    cov = pd.DataFrame(rows)
    write_csv(cov, ctx.out / "coverage" / "months_by_source.csv")
    run_dir = ctx.server_path.parent.parent
    for f in ("coverage.json", "run_config.json"):
        if (run_dir / f).exists():
            shutil.copy2(run_dir / f, ctx.out / "coverage" / f)
    shard_dir = ctx.server_path.parent / "shards"
    if shard_dir.is_dir():
        reps = []
        for p in sorted(shard_dir.glob("*.json")):
            with contextlib.suppress(Exception):
                reps.append({"file": p.name, **json.loads(p.read_text("utf-8"))})
        write_json(reps, ctx.out / "coverage" / "shard_reports.json")
    # measurement breaks: the rule Phase 7 masks with
    try:
        os.environ["DNSSEC_SERVER_RUN"], os.environ["DNSSEC_PANEL_RUN"] = str(ctx.server_path), str(ctx.panel_path)
        import events_vs_adoption as eva
        import software_vs_adoption as sva
        data = sva.Data()
        eva.use_all_forward_sources(data)      # every forward TLD in the run (e.g. .fr), as Phase 7 does
        brk = sva.find_breaks(data)
        write_json(brk, ctx.out / "coverage" / "measurement_breaks.json")
    except Exception as e:  # noqa: BLE001
        brk = f"not computed: {e}"
    return {"table": cov, "breaks": brk}


def adoption_series(ctx: Ctx) -> pd.DataFrame:
    frames = []
    for src in ctx.srv.sources("zonefile"):
        for metric, (num, den) in ADOPTION["forward"].items():
            s = ctx.srv.share(src, num, den).reset_index()
            frames.append(s.assign(source=src, corpus="forward", metric=metric))
    for src in ctx.pan.sources("reverse"):
        if src != PANEL:
            continue
        num, den = ADOPTION["reverse"]["ds"]
        frames.append(ctx.pan.share(src, num, den).reset_index().assign(source=src, corpus="reverse_panel", metric="ds"))
    for src in ctx.srv.sources("reverse"):
        num, den = ADOPTION["reverse"]["ds"]
        frames.append(ctx.srv.share(src, num, den).reset_index().assign(source=src, corpus="reverse_rir", metric="ds"))
    df = pd.concat(frames, ignore_index=True)
    return df[["corpus", "source", "metric", "month", "share_pct", "numerator", "denominator", "denominator_peak"]]


def block_adoption(ctx: Ctx) -> dict:
    df = adoption_series(ctx)
    write_csv(df, ctx.out / "adoption" / "adoption_monthly.csv")
    latest = []
    for (corpus, src, metric), g in df.groupby(["corpus", "source", "metric"], sort=False):
        v = g.dropna(subset=["share_pct"]).set_index("month").share_pct
        if v.empty:
            continue
        at = lambda m: (float(v[m]) if m in v.index else None)  # noqa: E731
        latest.append({"corpus": corpus, "source": src, "metric": metric,
                       "first_month": v.index[0], "first_share_pct": float(v.iloc[0]),
                       "share_at_2023_12_pct": at(LOCAL_RUN_END),
                       "last_month": v.index[-1], "last_share_pct": float(v.iloc[-1]),
                       "change_since_2023_12_pp": (float(v.iloc[-1]) - at(LOCAL_RUN_END)) if at(LOCAL_RUN_END) is not None else None,
                       "peak_share_pct": float(v.max()), "peak_month": v.idxmax(),
                       "last_denominator_peak": float(g.set_index("month").denominator_peak.loc[v.index[-1]])})
    lt = pd.DataFrame(latest)
    write_csv(lt, ctx.out / "adoption" / "adoption_latest.csv")
    no_share = sorted({(c, s) for (c, s, _), g in df.groupby(["corpus", "source", "metric"])
                       if g.share_pct.notna().sum() == 0})
    no_share = [f"{s} ({c}, at most {int(df[(df.corpus == c) & (df.source == s)].denominator_peak.max())} names)"
                for c, s in no_share]
    yr = df.dropna(subset=["share_pct"]).assign(year=lambda d: d.month.str[:4])
    yr = yr.sort_values("month").groupby(["corpus", "source", "metric", "year"]).tail(1)
    write_csv(yr[["corpus", "source", "metric", "year", "month", "share_pct"]],
              ctx.out / "adoption" / "adoption_year_end.csv")
    return {"latest": lt, "no_share": no_share}


def _drop_stats(v: pd.Series, since: str = "2023-01") -> dict:
    """Where an NSEC3 share fell: the largest one-month and three-month falls from `since` on, the
    first month below half the 2022-23 level, and the level before and after."""
    v = v.dropna()
    if v.empty:
        return {}
    pre = v[(v.index >= "2022-01") & (v.index <= "2023-12")]
    pre_level = float(pre.median()) if len(pre) else None
    late = v[v.index >= since]
    out = {"pre_level_2022_23_median_pct": pre_level, "last_month": v.index[-1], "last_pct": float(v.iloc[-1]),
           "last6_median_pct": float(v.iloc[-6:].median())}
    if len(late) >= 2:
        d1 = late.diff()
        m = d1.idxmin()
        out.update({"largest_1m_fall_month": m, "largest_1m_fall_pp": float(d1.min()),
                    "largest_1m_fall_from_pct": float(v.shift(1).loc[m]) if m in v.index else None,
                    "largest_1m_fall_to_pct": float(v.loc[m])})
    if len(late) >= 4:
        d3 = late.diff(3)
        m3 = d3.idxmin()
        out.update({"largest_3m_fall_end_month": m3, "largest_3m_fall_pp": float(d3.min())})
    if pre_level:
        below = late[late < pre_level / 2]
        out["first_month_below_half_of_pre_level"] = below.index[0] if len(below) else None
    return out


def block_nsec3(ctx: Ctx) -> dict:
    rows, dist, drops = [], [], []
    for src in ctx.srv.sources("zonefile"):
        if "nsec3_iterations" not in set(ctx.srv.df.loc[ctx.srv.df.source == src, "dimension"]):
            continue
        cols = {}
        base = None
        for name, rule in NSEC3_SHARES.items():
            s = ctx.srv.share(src, ("nsec3_iterations", rule), ("nsec3_iterations", "_total"))
            cols[name] = s.share_pct
            base = s
        frame = pd.DataFrame({"nsec3_names_domain_days": base.denominator,
                              "nsec3_names_peak": base.denominator_peak, **cols})
        for name, (dim, val) in {"optout": ("nsec3_optout", ["1"]),
                                 "salt_empty": ("nsec3_salt_empty", ["empty"]),
                                 "salt_present": ("nsec3_salt_empty", ["present"])}.items():
            frame[name] = ctx.srv.share(src, (dim, val), (dim, "_total")).share_pct
        frame = frame.reset_index().assign(source=src)
        rows.append(frame)
        pv = ctx.srv.pivot(src, "nsec3_iterations", SHARE_COL)
        tot = pv["_total"] if "_total" in pv.columns else pv.sum(axis=1)
        long = pv.drop(columns=[c for c in pv.columns if c == "_total"]).stack().rename("domain_days").reset_index()
        long = long[long.domain_days > 0]
        long["share_pct"] = 100.0 * long.domain_days / long.month.map(tot)
        dist.append(long.rename(columns={"value": "iterations"}).assign(source=src))
        for name in ("iter_gt0", "iter_gt50", "iter0"):
            drops.append({"source": src, "series": name, **_drop_stats(frame.set_index("month")[name])})
    if not rows:
        return {"note": "no nsec3_iterations dimension in this run"}
    monthly = pd.concat(rows, ignore_index=True)
    monthly = monthly[["source", "month"] + [c for c in monthly.columns if c not in ("source", "month")]]
    write_csv(monthly, ctx.out / "nsec3" / "nsec3_monthly.csv")
    write_csv(pd.concat(dist, ignore_index=True)[["source", "month", "iterations", "domain_days", "share_pct"]],
              ctx.out / "nsec3" / "nsec3_iterations_values.csv")
    dr = pd.DataFrame(drops)
    write_csv(dr, ctx.out / "nsec3" / "nsec3_drops.csv")
    return {"drops": dr}


def block_algorithms(ctx: Ctx) -> dict:
    shares, first = [], []
    for run, tl in (("server", ctx.srv), ("panel", ctx.pan)):
        for src in tl.sources():
            present = set(tl.df.loc[tl.df.source == src, "dimension"])
            for dim in ALGO_DIMS:
                if dim not in present:
                    continue
                dd = tl.pivot(src, dim, SHARE_COL)
                pk = tl.pivot(src, dim, "domains_peak")
                if "_total" not in dd.columns:
                    continue
                tot, totpk = dd["_total"], pk["_total"]
                for val in [c for c in dd.columns if c not in ("_total", "None", "nan")]:
                    sh = (100.0 * dd[val] / tot.where(totpk >= MIN_DEN)).rename("share_pct")
                    names = pk[val]
                    shares.append(pd.DataFrame({"run": run, "source": src, "dimension": dim, "value": val,
                                                "month": sh.index, "domain_days": dd[val].values,
                                                "domains_peak": names.values, "share_pct": sh.values}))
                    seen = names[names >= 1]
                    if seen.empty:
                        continue
                    shv = sh.dropna()
                    part = shv[(shv >= STAGE_PARTIAL_PCT) & (names.reindex(shv.index) >= STAGE_MIN_NAMES)]
                    comm = shv[(shv >= STAGE_COMMON_PCT) & (names.reindex(shv.index) >= STAGE_MIN_NAMES)]
                    ge10 = names[names >= STAGE_MIN_NAMES]
                    first.append({"run": run, "source": src, "dimension": dim, "value": val,
                                  "corpus_first_month": tl.months(src)[0],
                                  "first_seen": seen.index[0], "first_seen_names": int(seen.iloc[0]),
                                  "first_month_10_names": ge10.index[0] if len(ge10) else None,
                                  "first_partial_1pct": part.index[0] if len(part) else None,
                                  "first_common_10pct": comm.index[0] if len(comm) else None,
                                  "last_seen": seen.index[-1],
                                  "peak_share_pct": float(shv.max()) if len(shv) else None,
                                  "peak_month": shv.idxmax() if len(shv) else None,
                                  "last_share_pct": float(shv.iloc[-1]) if len(shv) else None,
                                  "months_seen": int(len(seen))})
    sh = pd.concat(shares, ignore_index=True)
    write_csv(sh, ctx.out / "algorithms" / "share_monthly.csv")
    fs = pd.DataFrame(first)
    write_csv(fs, ctx.out / "algorithms" / "first_seen.csv")
    pick = fs[((fs.dimension.isin(["algorithm_dnskey", "algorithm_ds"])) & fs.value.isin(["12", "15", "16"]))
              | ((fs.dimension == "digest_type_ds") & (fs.value == "3"))]
    return {"pick": pick}


def block_stages(ctx: Ctx) -> dict:
    from openintel_rfc.timeline_analysis import (bottom_up, compare_directions, cross_reference,
                                                 detect_breaks, load_config, top_down)
    config = load_config(ROOT / "data" / "analysis_config.json")
    counts = {}
    for name, tl in (("server", ctx.srv), ("panel", ctx.pan)):
        d = ctx.out / "stages" / name
        timeline = pd.read_parquet(tl.path)        # the untouched frame, as full_timeline.py reads it
        write_json(detect_breaks(timeline), d / "corpus_breaks.json")
        bu = bottom_up(timeline, config)
        write_json(bu, d / "bottom_up.json")
        write_csv(pd.DataFrame(bu), d / "bottom_up.csv")
        td = top_down(timeline, config, bu)
        write_json(td, d / "top_down.json")
        write_json(compare_directions(bu, td, config), d / "comparison.json")
        write_json(cross_reference(timeline, config), d / "cross_reference.json")
        counts[name] = {"configured": len(bu), "observed": sum(1 for r in bu if r.get("t1_first_seen")),
                        "partial": sum(1 for r in bu if r.get("t2_partial_usage")),
                        "common": sum(1 for r in bu if r.get("t3_common_usage")),
                        "onset_years": {r["label"]: r.get("onset_years") for r in bu
                                        if r.get("t1_first_seen") is not None}}
    write_json(counts, ctx.out / "stages" / "stage_counts.json")
    return counts


def block_events(ctx: Ctx) -> dict:
    os.environ["DNSSEC_SERVER_RUN"], os.environ["DNSSEC_PANEL_RUN"] = str(ctx.server_path), str(ctx.panel_path)
    import events_vs_adoption as eva
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        eva.main(["--out", str(ctx.out / "events")])
    (ctx.out / "events" / "log.txt").write_text(buf.getvalue(), encoding="utf-8")
    return json.loads((ctx.out / "events" / "summary.json").read_text("utf-8"))


def block_phase7(ctx: Ctx) -> dict:
    src = ctx.analysis_dir
    dst = ctx.out / "phase7"
    dst.mkdir(parents=True, exist_ok=True)
    copied = []
    for pat in PHASE7_FILES:
        for p in sorted(src.glob(pat)):
            shutil.copy2(p, dst / p.name)
            copied.append(p.name)
    prov = {"analysis_dir": str(src), "copied": copied}
    j = src / "software_vs_adoption.json"
    if j.exists():
        inputs = json.loads(j.read_text("utf-8")).get("inputs", {})
        def norm(x):  # noqa: E306
            p = Path(x)
            return (p if p.is_absolute() else ctx.host_repo / p).resolve()
        made = {k: str(norm(v)) for k, v in inputs.items()}
        prov.update({"made_from": made, "this_export_reads": {"server_run": str(ctx.server_path),
                                                              "panel_run": str(ctx.panel_path)}})
        prov["matches_this_run"] = (made.get("server_run") == str(ctx.server_path)
                                    and made.get("panel_run") == str(ctx.panel_path))
    else:
        prov["matches_this_run"] = None
    write_json(prov, dst / "provenance.json")
    return prov


def block_timelines(ctx: Ctx) -> dict:
    dst = ctx.out / "timelines"
    dst.mkdir(parents=True, exist_ok=True)
    out = {}
    for name, p in (("server", ctx.server_path), ("panel", ctx.panel_path)):
        mb = p.stat().st_size / 1e6
        if mb > ctx.args.max_timeline_mb:
            out[name] = f"skipped: {mb:.1f} MB is over --max-timeline-mb {ctx.args.max_timeline_mb}"
            continue
        shutil.copy2(p, dst / f"{name}_timeline_monthly.parquet")
        out[name] = f"{mb:.1f} MB"
    return out


def _rel(p: Path, base: Path) -> str:
    try:
        return p.relative_to(base).as_posix()
    except ValueError:
        return str(p)


def _mtime(p: Path) -> str | None:
    with contextlib.suppress(OSError):
        return datetime.fromtimestamp(p.stat().st_mtime, timezone.utc).isoformat(timespec="seconds")
    return None


def _columns(p: Path) -> tuple[int | None, list[str] | None]:
    """(rows, columns) from a Parquet footer or a CSV header line; reads no data."""
    try:
        if p.suffix == ".parquet":
            import pyarrow.parquet as pq
            f = pq.ParquetFile(p)
            return f.metadata.num_rows, list(f.schema_arrow.names)
        if p.suffix == ".csv":
            with p.open("r", encoding="utf-8", errors="replace") as fh:
                return None, [c.strip().strip('"') for c in fh.readline().rstrip("\r\n").split(",")]
    except Exception:  # noqa: BLE001
        pass
    return None, None


def _folder_summary(d: Path, base: Path, recursive: bool = True) -> dict:
    n = size = 0
    newest = 0.0
    exts: dict = {}
    it = d.rglob("*") if recursive else d.iterdir()
    try:
        for p in it:
            if n >= HOST_COUNT_LIMIT:
                break
            with contextlib.suppress(OSError):
                if p.is_file():
                    st = p.stat()
                    n += 1
                    size += st.st_size
                    newest = max(newest, st.st_mtime)
                    exts[p.suffix or "(none)"] = exts.get(p.suffix or "(none)", 0) + 1
    except OSError:
        pass
    top = ", ".join(f"{k} {v}" for k, v in sorted(exts.items(), key=lambda kv: -kv[1])[:5])
    return {"path": _rel(d, base) + "/", "kind": "folder_counted", "files": n, "bytes": size,
            "modified_utc": datetime.fromtimestamp(newest, timezone.utc).isoformat(timespec="seconds")
            if newest else None,
            "note": ("at least " if n >= HOST_COUNT_LIMIT else "") + f"{n} files; {top}"
                    + ("" if recursive else " (files directly in it; subfolders listed separately)")}


def _scan(root: Path, base: Path, budget: list) -> list[dict]:
    rows: list[dict] = []
    if not root.is_dir():
        return rows
    for dirpath, dirnames, filenames in os.walk(root):
        d = Path(dirpath)
        keep = []
        for name in sorted(dirnames):
            if name in HOST_SUMMARISE or name.endswith(".git"):
                rows.append(_folder_summary(d / name, base))
            else:
                keep.append(name)
        dirnames[:] = keep
        if len(filenames) > HOST_DIR_FILE_LIMIT:
            rows.append(_folder_summary(d, base, recursive=False))
            continue
        for fn in sorted(filenames):
            if budget[0] <= 0:
                rows.append({"path": _rel(d, base) + "/", "kind": "stopped",
                             "note": f"listing stopped after {HOST_LIST_LIMIT} files"})
                return rows
            budget[0] -= 1
            p = d / fn
            with contextlib.suppress(OSError):
                n, cols = _columns(p) if p.suffix in (".parquet", ".csv") else (None, None)
                rows.append({"path": _rel(p, base), "kind": "file", "bytes": p.stat().st_size,
                             "modified_utc": _mtime(p), "rows": n,
                             "columns": " ".join(cols[:80]) if cols else None})
    return rows


def _redact(obj):
    """The same text, lists or dicts with credentials replaced by <redacted>."""
    if isinstance(obj, str):
        return CREDENTIAL.sub("<redacted>", URL_USERINFO.sub(r"\1<redacted>@", obj))
    if isinstance(obj, list):
        return [_redact(x) for x in obj]
    if isinstance(obj, dict):
        return {k: _redact(v) for k, v in obj.items()}
    return obj


def _run_output_dir(name: str) -> bool:
    """A folder that holds run outputs or caches, never source."""
    return (name in HOST_SUMMARISE or name in HOST_RUN_DIR_NAMES or name.endswith(".git")
            or name.endswith("checkpoints") or name.endswith("_by_period"))


def _find_prevalence_tables(repo: Path) -> list[Path]:
    """Per-(tld, month) tables anywhere under the source folders (Josh's rollups sit in src/)."""
    found: list[Path] = []
    for top in SOURCE_DIRS:
        for dirpath, dirnames, filenames in os.walk(repo / top):
            dirnames[:] = sorted(d for d in dirnames if not _run_output_dir(d))
            for fn in sorted(filenames):
                p = Path(dirpath) / fn
                if p.suffix not in (".parquet", ".csv"):
                    continue
                with contextlib.suppress(OSError):
                    if p.stat().st_size <= PREVALENCE_MAX_BYTES:
                        _, cols = _columns(p)
                        if cols and PREVALENCE_COLS <= set(cols):
                            found.append(p)
    return found


def _status_paths(porcelain: str | None) -> tuple[list[str], list[str]]:
    """(changed tracked paths, untracked paths) from `git status --porcelain=v1 -uall`."""
    changed, untracked = [], []
    for line in (porcelain or "").splitlines():
        if len(line) < 4:
            continue
        code, path = line[:2], line[3:]
        if " -> " in path:
            path = path.split(" -> ", 1)[1]
        path = path.strip().strip('"')
        (untracked if code == "??" else changed).append(path)
    return changed, untracked


def block_host(ctx: Ctx) -> dict:
    repo, dst = ctx.host_repo, ctx.out / "host"
    dst.mkdir(parents=True, exist_ok=True)
    facts: dict = {"repo": str(repo)}

    # 1. git state of the checkout that holds the run
    porcelain = _git("status", "--porcelain=v1", "-uall", repo=repo, strip=False)
    changed, untracked = _status_paths(porcelain)
    own = _rel(ctx.out, repo)
    if not Path(own).is_absolute():                      # this export's own folder is not the host's work
        untracked = [u for u in untracked if u != own and not u.startswith(own.rstrip("/") + "/")]
    unpushed = (_git("log", "--branches", "--not", "--remotes", "--date=short",
                     "--format=%h %ad %an %s", "-n", "300", repo=repo) or "").splitlines()
    state = {"repo": str(repo), "branch": _git("rev-parse", "--abbrev-ref", "HEAD", repo=repo),
             "head": _git("log", "-1", "--date=short", "--format=%H %ad %an %s", repo=repo),
             "branches": (_git("for-each-ref", "--format=%(refname:short) %(upstream:short) %(upstream:track)",
                               "refs/heads", repo=repo) or "").splitlines(),
             "remotes": (_git("remote", "-v", repo=repo) or "").splitlines(),
             "unpushed_commits": unpushed, "changed_tracked": changed,
             "untracked_count": len(untracked), "untracked": untracked[:5000],
             "diff_stat": _git("diff", "HEAD", "--stat", repo=repo)}
    state = _redact(state)                               # e.g. https://user:TOKEN@github.com in `remote -v`
    write_json(state, dst / "git_state.json")
    facts.update(branch=state["branch"], head=state["head"], unpushed=len(unpushed),
                 changed=len(changed), untracked=len(untracked))

    # 2. the diff of uncommitted source changes (run outputs left out; they are copied elsewhere)
    patch = _redact(_git("diff", "HEAD", "--", ".", ":(exclude)out", ":(exclude)reporting", ":(exclude)exports",
                         repo=repo, strip=False) or "")
    if len(patch.encode()) <= PATCH_MAX_BYTES:
        (dst / "uncommitted.patch").write_text(patch, encoding="utf-8")
        facts["patch"] = f"{len(patch.encode()) / 1e3:.0f} KB"
    else:
        facts["patch"] = f"not written: {len(patch.encode()) / 1e6:.1f} MB (see diff_stat in git_state.json)"

    # 3. small untracked source files (scripts, notebooks, small data) that exist only here
    copied, skipped = [], []
    for rel in untracked:
        p = repo / rel
        top = rel.split("/", 1)[0]
        why = None
        if top not in SOURCE_DIRS:
            why = "not a source folder"
        elif any(_run_output_dir(part) for part in rel.split("/")[:-1]):
            why = "inside a run-output folder"
        elif SECRETISH.search(rel):
            why = "name looks like a secret"
        elif p.suffix.lower() not in SOURCE_EXT:
            why = f"type {p.suffix or '(none)'}"
        elif not p.is_file():
            why = "not a file"
        elif p.stat().st_size > SOURCE_MAX_BYTES:
            why = f"{p.stat().st_size / 1e6:.1f} MB"
        elif p.suffix.lower() == ".csv" and IDENTITY_COLS & set(_columns(p)[1] or []):
            why = "has a domain-name column"
        elif p.suffix.lower() == ".csv" and PREVALENCE_COLS <= set(_columns(p)[1] or []):
            why = "per-TLD table: see host/prevalence/"
        elif CREDENTIAL.search(p.read_text(encoding="utf-8", errors="replace")):
            why = "contains something that looks like a credential"
        elif len(copied) >= HOST_UNTRACKED_COPY_LIMIT:
            why = f"copy limit ({HOST_UNTRACKED_COPY_LIMIT} files) reached"
        if why:
            if top in SOURCE_DIRS:
                skipped.append({"path": rel, "reason": why})
            continue
        (dst / "untracked" / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(p, dst / "untracked" / rel)
        copied.append(rel)
    sk = pd.DataFrame(skipped, columns=["path", "reason"])
    if len(sk) > HOST_SKIPPED_ROW_LIMIT:                 # one row per folder and reason, not 20,000 rows
        sk = (sk.assign(path=sk.path.map(lambda s: s.rsplit("/", 1)[0] + "/" if "/" in s else s))
                .groupby(["path", "reason"]).size().rename("files").reset_index())
    write_csv(sk, dst / "untracked_skipped.csv")
    facts.update(copied=len(copied), skipped=len(skipped))

    # 4. what is in out/ and reporting/ (and the run folder, if it sits elsewhere): names, sizes, columns
    budget = [HOST_LIST_LIMIT]
    roots = [repo / d for d in HOST_SCAN_DIRS]
    for p in {ctx.server_path.parent.parent, ctx.panel_path.parent}:
        if not any(p == r or r in p.parents for r in roots):
            roots.append(p)
    files: list[dict] = []
    for p in sorted(repo.glob("*.parquet")) + sorted(repo.glob("*.csv")):   # tables saved in the repo root
        n, cols = _columns(p)
        files.append({"path": _rel(p, repo), "kind": "file", "bytes": p.stat().st_size,
                      "modified_utc": _mtime(p), "rows": n, "columns": " ".join(cols[:80]) if cols else None})
    for r in roots:
        files += _scan(r, repo, budget)
    fdf = pd.DataFrame(files, columns=["path", "kind", "bytes", "files", "modified_utc", "rows", "columns", "note"])
    write_csv(fdf, dst / "files.csv")
    facts.update(files_listed=int((fdf.kind == "file").sum()), folders_counted=int((fdf.kind != "file").sum()))

    # 5. the run folder's own small reports (summary.md, analysis_bundle.json, warnings, ...)
    run_copied = []
    for name, d in (("server", ctx.server_path.parent), ("panel", ctx.panel_path.parent)):
        for p in sorted(d.glob("*")):
            if p.is_file() and p.suffix in (".json", ".md", ".csv", ".txt") and p.stat().st_size <= RUN_FILE_MAX_BYTES:
                (dst / "run_files" / name).mkdir(parents=True, exist_ok=True)
                shutil.copy2(p, dst / "run_files" / name / p.name)
                run_copied.append(f"{name}/{p.name}")
    facts["run_files"] = run_copied

    # 6. the per-(tld, month) prevalence tables behind the timeline charts (parallel_effort `rollup`)
    cands: list[Path] = []
    for f in files:
        if f["kind"] == "file" and f.get("columns"):
            cols = set(f["columns"].split(" "))
            if PREVALENCE_COLS <= cols and not (IDENTITY_COLS & cols):
                cands.append(Path(f["path"]) if Path(f["path"]).is_absolute() else repo / f["path"])
    cands += _find_prevalence_tables(repo)               # e.g. src/se_tld_month.parquet
    for extra in ctx.args.prevalence or []:
        q = Path(extra).expanduser()
        cands.append(q if q.is_absolute() else repo / q)
    parquet_stems = {(c.parent, c.stem) for c in cands if c.suffix == ".parquet"}
    prev = []
    for c in dict.fromkeys(cands):
        if c.suffix == ".csv" and (c.parent, c.stem) in parquet_stems:
            continue                       # the --csv copy of a Parquet we already take
        rec = {"path": _rel(c, repo)}
        try:
            _, cols = _columns(c)
            if cols and IDENTITY_COLS & set(cols):
                rec["status"] = "not copied: has a domain-name column"
            elif c.stat().st_size > PREVALENCE_MAX_BYTES:
                rec["status"] = f"not copied: {c.stat().st_size / 1e6:.0f} MB"
            else:
                name = re.sub(r"[^A-Za-z0-9._-]+", "__", _rel(c, repo)).strip("_")
                (dst / "prevalence").mkdir(parents=True, exist_ok=True)
                shutil.copy2(c, dst / "prevalence" / name)
                df = pd.read_parquet(c) if c.suffix == ".parquet" else pd.read_csv(c)
                rec.update(status="copied", file=f"host/prevalence/{name}", rows=int(len(df)),
                           tlds=sorted(map(str, df["tld"].unique())) if "tld" in df else None,
                           months=[str(df["month"].min()), str(df["month"].max())] if "month" in df else None,
                           modified_utc=_mtime(c))
        except Exception as e:  # noqa: BLE001
            rec["status"] = f"not copied: {type(e).__name__}: {e}"
        prev.append(rec)
    write_json(prev, dst / "prevalence_tables.json")
    facts["prevalence"] = prev
    return facts


RUNNERS = {"inputs": block_inputs, "coverage": block_coverage, "adoption": block_adoption, "nsec3": block_nsec3,
           "algorithms": block_algorithms, "stages": block_stages, "events": block_events, "phase7": block_phase7,
           "timelines": block_timelines, "host": block_host}


# ------------------------------------------------------------------- summary --

def _md_table(df: pd.DataFrame, cols: list[str], fmt: dict | None = None) -> str:
    fmt = fmt or {}
    df = df[[c for c in cols if c in df.columns]]
    head = "| " + " | ".join(df.columns) + " |\n|" + "---|" * len(df.columns) + "\n"
    body = []
    for _, r in df.iterrows():
        cells = []
        for c in df.columns:
            v = r[c]
            if v is None or (isinstance(v, float) and np.isnan(v)):
                cells.append("—")
            elif c in fmt:
                cells.append(fmt[c].format(v))
            else:
                cells.append(str(v))
        body.append("| " + " | ".join(cells) + " |")
    return head + "\n".join(body) + "\n"


def write_summary(ctx: Ctx, status: dict) -> Path:
    f = ctx.facts
    L = ["# NAS stats export", ""]
    inp = f.get("inputs", {})
    if inp:
        L += [f"- Generated on host `{inp.get('host')}` at git commit `{(inp.get('commit') or '?')[:10]}`.",
              f"- Server run: `{inp['server'].get('path')}`, months {inp['server'].get('months')}, "
              f"{inp['server'].get('rows')} rows.",
              f"- Panel run: `{inp['panel'].get('path')}`, months {inp['panel'].get('months')}, "
              f"{inp['panel'].get('rows')} rows.", ""]
    L += ["## Blocks", "", "| Block | Status | Seconds |", "|---|---|---|"]
    L += [f"| {b} | {s['status']} | {s['seconds']:.1f} |" for b, s in status.items()]
    L.append("")
    if "coverage" in f:
        L += ["## Coverage", "", _md_table(f["coverage"]["table"],
              ["run", "source", "basis", "first_month", "last_month", "months_present", "months_in_span"])]
    if "adoption" in f:
        lt = f["adoption"]["latest"]
        L += ["## Adoption at the last month", "",
              "Share of domains (forward: of NS-delegated names; reverse: of delegations). "
              "`change_since_2023_12_pp` is the change since the end of the laptop's copy.", "",
              _md_table(lt[lt.corpus != "reverse_rir"],
                        ["corpus", "source", "metric", "last_month", "last_share_pct", "share_at_2023_12_pct",
                         "change_since_2023_12_pp"],
                        {"last_share_pct": "{:.3f}", "share_at_2023_12_pct": "{:.3f}",
                         "change_since_2023_12_pp": "{:+.3f}"})]
        if f["adoption"].get("no_share"):
            L += [f"No share (fewer than {MIN_DEN} names in every month): {', '.join(f['adoption']['no_share'])}.", ""]
    if "nsec3" in f and "drops" in f["nsec3"]:
        dr = f["nsec3"]["drops"]
        L += ["## NSEC3: when each TLD's share of names with more than 0 iterations fell", "",
              _md_table(dr[dr.series == "iter_gt0"],
                        ["source", "pre_level_2022_23_median_pct", "largest_1m_fall_month", "largest_1m_fall_pp",
                         "largest_3m_fall_end_month", "first_month_below_half_of_pre_level", "last_month",
                         "last_pct"],
                        {"pre_level_2022_23_median_pct": "{:.1f}", "largest_1m_fall_pp": "{:+.1f}",
                         "last_pct": "{:.1f}"})]
    if "algorithms" in f:
        L += ["## First sightings: GOST (12), Ed25519 (15), Ed448 (16), GOST digest (3)", "",
              _md_table(f["algorithms"]["pick"],
                        ["run", "source", "dimension", "value", "first_seen", "first_month_10_names",
                         "first_partial_1pct", "last_seen", "last_share_pct"], {"last_share_pct": "{:.3f}"})]
    if "stages" in f:
        L += ["## Stage counts (bottom-up, re-run on this run)", ""]
        for run, c in f["stages"].items():
            L.append(f"- {run}: {c['configured']} configured, {c['observed']} seen, {c['partial']} reached partial "
                     f"(1%), {c['common']} reached common (10%).")
        L.append("")
    if "events" in f:
        e = f["events"]
        L += ["## Papers, blogs and RFCs vs adoption (first look)", "",
              f"Forward sources: {', '.join(e.get('forward_sources', []))}. Unusual means p < 0.10, so about "
              "1 in 10 tests is unusual when nothing happens.", ""]
        for tag in ("masked", "unmasked"):
            h = e.get(tag, {}).get("headline", {})
            va = e.get(tag, {}).get("verdict_agreement", {})
            for test, c in h.items():
                L.append(f"- {tag}, {test}: {c['unusual']} of {c['tests']} unusual (random months give about "
                         f"{c['random_months_give']}); up {c['unusual_up']}, down {c['unusual_down']}.")
            if va:
                L.append(f"- {tag}: DS, DNSKEY and RRSIG give the same verdict in {va['agree']} of {va['cells']} cases.")
        L.append("")
    if "phase7" in f:
        p = f["phase7"]
        L += ["## Phase 7 outputs copied from the analysis folder", "",
              f"- Files: {', '.join(p.get('copied', [])) or 'none found'}.",
              f"- Made from this run: {p.get('matches_this_run')}. " + (
                  "" if p.get("matches_this_run") else
                  "If False, they come from another run; regenerate with "
                  "`python scripts/run_openintel_full.py --main ... --step analyses` before quoting them."), ""]
    if "timelines" in f:
        L += ["## Monthly tables copied", ""] + [f"- {k}: {v}" for k, v in f["timelines"].items()] + [""]
    if "host" in f:
        h = f["host"]
        L += ["## The host checkout (what is not in git)", "",
              f"- `{h['repo']}` on branch `{h.get('branch')}`, last commit {h.get('head')}.",
              f"- {h.get('unpushed', 0)} local commits not on GitHub; {h.get('changed', 0)} changed tracked files; "
              f"{h.get('untracked', 0)} untracked files. Details: `host/git_state.json`; "
              f"diff of source changes: `host/uncommitted.patch` ({h.get('patch')}).",
              f"- Copied {h.get('copied', 0)} small untracked source files to `host/untracked/` "
              f"({h.get('skipped', 0)} skipped, see `host/untracked_skipped.csv`). "
              "**Look through `host/untracked/` and delete anything private before committing this folder.**",
              f"- File list of out/ and reporting/: `host/files.csv` ({h.get('files_listed', 0)} files, "
              f"{h.get('folders_counted', 0)} large folders counted, not listed). Names and sizes only.",
              f"- Run-folder reports copied: {', '.join(h.get('run_files', [])) or 'none'}."]
        prev = h.get("prevalence", [])
        if prev:
            L.append("- Per-TLD prevalence tables (the input of the timeline charts):")
            L += [f"  - `{p['path']}`: {p.get('status')}"
                  + (f", {p.get('rows')} rows, months {p.get('months')}, TLDs {', '.join(p.get('tlds') or [])}"
                     if p.get("status") == "copied" else "") for p in prev]
        else:
            L.append("- No per-TLD prevalence table found. If the timeline charts were made from one, "
                     "rerun with `--block host --prevalence PATH`.")
        L.append("")
    errs = [b for b, s in status.items() if s["status"] != "ok"]
    if errs:
        L += ["## Failed blocks", "", "Tracebacks are in `errors/`. Everything else in this folder is still valid.", ""]
        L += [f"- {b}: {status[b]['error']}" for b in errs]
    p = ctx.out / "SUMMARY.md"
    p.write_text("\n".join(L) + "\n", encoding="utf-8")
    return p


# ---------------------------------------------------------------------- main --

def parse_args(argv=None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--run-dir", default="out/openintel_full", help="Folder holding server/ and panel/.")
    p.add_argument("--server-run", default=None, help="Server run folder or its timeline_monthly.parquet.")
    p.add_argument("--panel-run", default=None, help="Panel run folder or its timeline_monthly.parquet.")
    p.add_argument("--analysis-dir", default="out/analysis", help="Where the Phase 7 outputs are.")
    p.add_argument("--host-repo", default=None,
                   help="The checkout that holds the run (default: this one). Use it when running from a "
                        "separate worktree of this branch; relative paths are read from it.")
    p.add_argument("--prevalence", action="append", default=[],
                   help="A per-TLD prevalence table (parallel_effort `rollup` output) to copy, if the "
                        "automatic search does not find it.")
    p.add_argument("--out", default=None, help="Output folder (default exports/nas_stats/<date>).")
    p.add_argument("--block", action="append", choices=BLOCKS, default=[], help="Run only these blocks.")
    p.add_argument("--skip", action="append", choices=BLOCKS, default=[], help="Leave these blocks out.")
    p.add_argument("--max-timeline-mb", type=float, default=200.0)
    p.add_argument("--no-tar", action="store_true", help="Do not write the .tar.gz.")
    p.add_argument("--check", action="store_true", help="Only report which run would be read, then stop.")
    a = p.parse_args(argv)
    if a.out is None:
        a.out = str(ROOT / "exports" / "nas_stats" / datetime.now(timezone.utc).strftime("%Y-%m-%d"))
    return a


def check(ctx: Ctx) -> int:
    ok = True
    for name, p in (("server", ctx.server_path), ("panel", ctx.panel_path)):
        if not p.exists():
            print(f"[missing] {name} timeline: {p}")
            ok = False
            continue
        t = pd.read_parquet(p, columns=["source", "basis", "month"])
        print(f"[found]   {name} timeline: {p} ({p.stat().st_size / 1e6:.1f} MB, {len(t)} rows, "
              f"months {t.month.min()}..{t.month.max()})")
        for (src, basis), g in t.groupby(["source", "basis"]):
            print(f"            {basis:9s} {src:22s} {g.month.min()}..{g.month.max()}")
    print(f"host repo: {ctx.host_repo} (branch {_git('rev-parse', '--abbrev-ref', 'HEAD', repo=ctx.host_repo)})")
    j = ctx.analysis_dir / "software_vs_adoption.json"
    if j.exists():
        print(f"[found]   Phase 7 output {j}, made from {json.loads(j.read_text('utf-8')).get('inputs')}")
    else:
        print(f"[missing] Phase 7 output {j} (the phase7 block will copy nothing)")
    print(f"output would go to {ctx.out}")
    if not ok:
        print("\nPass --run-dir, or --server-run/--panel-run, or set DNSSEC_SERVER_RUN/DNSSEC_PANEL_RUN.")
    return 0 if ok else 2


def main(argv=None) -> int:
    a = parse_args(argv)
    ctx = Ctx(a)
    if a.check:
        return check(ctx)
    for name, p in (("server", ctx.server_path), ("panel", ctx.panel_path)):
        if not p.exists():
            print(f"{name} timeline not found: {p}\nRun with --check to see what is found.", file=sys.stderr)
            return 2
    todo = [b for b in BLOCKS if (not a.block or b in a.block) and b not in a.skip]
    if "inputs" not in todo:
        todo.insert(0, "inputs")          # the manifest always goes with the numbers
    ctx.out.mkdir(parents=True, exist_ok=True)
    status = {}
    for b in todo:
        t0 = time.time()
        print(f"[{b}] ...", flush=True)
        try:
            ctx.facts[b] = RUNNERS[b](ctx)
            status[b] = {"status": "ok", "seconds": time.time() - t0}
        except Exception as e:  # noqa: BLE001  (one block failing must not lose the others)
            (ctx.out / "errors").mkdir(exist_ok=True)
            (ctx.out / "errors" / f"{b}.txt").write_text(traceback.format_exc(), encoding="utf-8")
            status[b] = {"status": "FAILED", "seconds": time.time() - t0, "error": f"{type(e).__name__}: {e}"}
        print(f"[{b}] {status[b]['status']} in {status[b]['seconds']:.1f}s", flush=True)
    man_p = ctx.out / "manifest.json"
    man = json.loads(man_p.read_text("utf-8")) if man_p.exists() else {}
    man["blocks"] = status
    man["outputs"] = sorted(str(p.relative_to(ctx.out)) for p in ctx.out.rglob("*") if p.is_file())
    write_json(man, man_p)
    summ = write_summary(ctx, status)
    print(f"\nsummary: {summ}")
    if not a.no_tar:
        tar = shutil.make_archive(str(ctx.out), "gztar", root_dir=ctx.out.parent, base_dir=ctx.out.name)
        print(f"archive: {tar} ({Path(tar).stat().st_size / 1e6:.1f} MB)")
    failed = [b for b, s in status.items() if s["status"] != "ok"]
    if failed:
        print(f"FAILED blocks: {', '.join(failed)} (see {ctx.out / 'errors'})", file=sys.stderr)
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
