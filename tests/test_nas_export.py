"""scripts/nas/export_stats.py: the export run on the NAS host.

Two kinds of check:
- on a small synthetic run (always): shares, the NSEC3 drop month and first sightings come out
  as built, a failing block does not stop the others, and --check reports a missing run;
- on the laptop's run (skipped when out/server_run is absent): every adoption share equals the
  series scripts/software_vs_adoption.py tests, so the export and Phase 7 cannot drift apart.
"""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
LOCAL_SERVER = ROOT / "out/server_run/timeline_monthly.parquet"
LOCAL_PANEL = ROOT / "out/panel_run/timeline_monthly.parquet"


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


@pytest.fixture(scope="module")
def ex():
    return _load("nas_export_stats", ROOT / "scripts/nas/export_stats.py")


@pytest.fixture(autouse=True)
def _restore_run_env(monkeypatch):
    # the exporter sets these for the Phase 7 modules; make sure they are undone after each test
    # (set, then delete: the variables are absent during the test and restored afterwards)
    for var in ("DNSSEC_SERVER_RUN", "DNSSEC_PANEL_RUN"):
        monkeypatch.setenv(var, "placeholder")
        monkeypatch.delenv(var)


def _rows(source, basis, month, dim, counts: dict, days=30):
    return [dict(source=source, basis=basis, month=month, dimension=dim, value=str(v), records=n * days,
                 domain_days=n * days, domains_peak=n, measured_days=days) for v, n in counts.items()]


def _months(a="2021-01", b="2025-06"):
    return [str(p) for p in pd.period_range(a, b, freq="M")]


@pytest.fixture()
def synthetic_run(tmp_path):
    """Forward TLD 'xx': 1,000 names, DS on 300 (400 from 2024-01), DNSKEY on 320, NSEC3 names
    mostly at 10 iterations until 2024-11, then at 0. Ed25519 DS appears 2022-03 with 12 names.
    Panel: 2,000 delegations, DS on 10."""
    rows = []
    for m in _months():
        ds = 400 if m >= "2024-01" else 300
        rows += _rows("xx", "zonefile", m, "all", {"all": 1000})
        rows += _rows("xx", "zonefile", m, "rr_type", {"NS": 1000, "DS": ds, "_total": 1000})
        rows += _rows("xx", "zonefile", m, "algorithm_dnskey", {"13": 320, "_total": 320})
        rows += _rows("xx", "zonefile", m, "rrsig_type_covered", {"DNSKEY": 320, "_total": 320})
        ed = 12 if m >= "2022-03" else 0
        rows += _rows("xx", "zonefile", m, "algorithm_ds", {"13": ds - ed, **({"15": ed} if ed else {}), "_total": ds})
        it = {"0": 900, "10": 100} if m >= "2024-11" else {"0": 50, "10": 950}
        rows += _rows("xx", "zonefile", m, "nsec3_iterations", {**it, "_total": 1000})
    srv = pd.DataFrame(rows)
    pan = pd.DataFrame([r for m in _months() for r in
                        _rows("_pooled-afrinic-arin", "reverse", m, "all", {"all": 2000}, days=1)
                        + _rows("_pooled-afrinic-arin", "reverse", m, "algorithm_ds", {"8": 10, "_total": 10}, days=1)])
    (tmp_path / "run/server").mkdir(parents=True)
    (tmp_path / "run/panel").mkdir(parents=True)
    srv.to_parquet(tmp_path / "run/server/timeline_monthly.parquet", index=False)
    pan.to_parquet(tmp_path / "run/panel/timeline_monthly.parquet", index=False)
    return tmp_path


def test_synthetic_export(ex, synthetic_run):
    out = synthetic_run / "export"
    rc = ex.main(["--run-dir", str(synthetic_run / "run"), "--out", str(out), "--no-tar",
                  "--analysis-dir", str(synthetic_run / "no_analysis"),
                  "--block", "coverage", "--block", "adoption", "--block", "nsec3", "--block", "algorithms"])
    assert rc == 0
    man = json.loads((out / "manifest.json").read_text())
    assert set(man["blocks"]) == {"inputs", "coverage", "adoption", "nsec3", "algorithms"}
    assert all(b["status"] == "ok" for b in man["blocks"].values())
    assert man["inputs"]["server_timeline"]["sha256"]

    a = pd.read_csv(out / "adoption/adoption_monthly.csv")
    xx = a[(a.source == "xx")].set_index(["metric", "month"]).share_pct
    assert xx[("ds", "2023-12")] == pytest.approx(30.0)
    assert xx[("ds", "2024-01")] == pytest.approx(40.0)
    assert xx[("dnskey", "2022-06")] == pytest.approx(32.0)
    assert xx[("rrsig", "2022-06")] == pytest.approx(32.0)
    panel = a[a.corpus == "reverse_panel"].share_pct
    assert np.allclose(panel, 0.5)
    lt = pd.read_csv(out / "adoption/adoption_latest.csv").set_index(["source", "metric"])
    assert lt.loc[("xx", "ds"), "change_since_2023_12_pp"] == pytest.approx(10.0)

    dr = pd.read_csv(out / "nsec3/nsec3_drops.csv").set_index(["source", "series"])
    assert dr.loc[("xx", "iter_gt0"), "largest_1m_fall_month"] == "2024-11"
    assert dr.loc[("xx", "iter_gt0"), "largest_1m_fall_pp"] == pytest.approx(-85.0)
    assert dr.loc[("xx", "iter_gt0"), "first_month_below_half_of_pre_level"] == "2024-11"

    fs = pd.read_csv(out / "algorithms/first_seen.csv", dtype={"value": str})
    ed = fs[(fs.source == "xx") & (fs.dimension == "algorithm_ds") & (fs.value == "15")].iloc[0]
    assert ed.first_seen == "2022-03" and ed.first_month_10_names == "2022-03"
    assert ed.first_partial_1pct == "2022-03"   # 12 of 312 DS names = 3.8%
    assert "NSEC3" in (out / "SUMMARY.md").read_text()


def test_failed_block_does_not_stop_the_rest(ex, synthetic_run, monkeypatch):
    def boom(ctx):
        raise RuntimeError("deliberate")
    monkeypatch.setitem(ex.RUNNERS, "nsec3", boom)
    out = synthetic_run / "export_fail"
    rc = ex.main(["--run-dir", str(synthetic_run / "run"), "--out", str(out), "--no-tar",
                  "--block", "adoption", "--block", "nsec3"])
    assert rc == 1
    man = json.loads((out / "manifest.json").read_text())
    assert man["blocks"]["nsec3"]["status"] == "FAILED"
    assert man["blocks"]["adoption"]["status"] == "ok"
    assert (out / "errors/nsec3.txt").exists()
    assert "Failed blocks" in (out / "SUMMARY.md").read_text()


def test_check_reports_missing_run(ex, tmp_path, capsys):
    assert ex.main(["--run-dir", str(tmp_path / "nowhere"), "--check"]) == 2
    assert "[missing] server timeline" in capsys.readouterr().out


@pytest.mark.skipif(not (LOCAL_SERVER.exists() and LOCAL_PANEL.exists()), reason="laptop run not present")
def test_shares_equal_phase7_series(ex, monkeypatch):
    monkeypatch.setenv("DNSSEC_SERVER_RUN", str(LOCAL_SERVER))
    monkeypatch.setenv("DNSSEC_PANEL_RUN", str(LOCAL_PANEL))
    sva = _load("sva_for_nas_test", ROOT / "scripts/software_vs_adoption.py")
    data = sva.Data()
    srv, pan = ex.Timeline(LOCAL_SERVER), ex.Timeline(LOCAL_PANEL)
    metric = {"ds_prev": "ds", "dnskey_prev": "dnskey", "rrsig_prev": "rrsig"}
    checked = 0
    for obs, m in metric.items():
        for corpus, src in sva.corpora_for(obs):
            ref = sva.share_series(data, obs, corpus, src)
            if ref is None:
                continue
            tl, spec = (srv, ex.ADOPTION["forward"][m]) if corpus == "forward" else (pan, ex.ADOPTION["reverse"][m])
            mine = tl.share(src, *spec).share_pct
            pd.testing.assert_series_equal(mine, ref[0], check_names=False)
            checked += 1
    assert checked >= 19      # 3 counts x 6 TLDs (+ fed.us) + the reverse panel


def _git(repo, *args):
    import subprocess
    subprocess.run(["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@example.invalid", *args],
                   check=True, capture_output=True)


def test_host_block(ex, synthetic_run):
    """The host block finds the per-TLD prevalence table, copies small untracked scripts, and never
    copies a table with domain names or a file named like a secret."""
    repo = synthetic_run / "host"
    (repo / "scripts").mkdir(parents=True)
    (repo / "scripts/tracked.py").write_text("x = 1\n")
    _git(repo, "init", "-q")
    _git(repo, "add", ".")
    _git(repo, "commit", "-q", "-m", "init")
    (repo / "scripts/tracked.py").write_text("x = 2\n")                 # an uncommitted change
    (repo / "scripts/regen_timelines.py").write_text("print('regen')\n")  # exists only on the host
    (repo / "scripts/.env").write_text("TOKEN=abc\n")
    (repo / "out/rollup").mkdir(parents=True)
    pd.DataFrame({"tld": ["se", "se"], "month": ["2024-01", "2024-02"], "n_domains": [10, 10],
                  "ds_count": [5, 6], "ds_prevalence": [0.5, 0.6]}).to_parquet(repo / "out/rollup/tld_month.parquet")
    pd.DataFrame({"tld": ["se"], "month": ["2024-01"], "ds_prevalence": [1.0],
                  "domain": ["example.se"]}).to_parquet(repo / "out/with_names.parquet")
    (repo / "out/checkpoints").mkdir()
    for i in range(3):
        (repo / f"out/checkpoints/day{i}.parquet").write_bytes(b"x")
    # what Josh's checkout had: a token in the remote URL, run outputs and tables inside src/
    token = "ghp_" + "a1B2c3D4e5F6g7H8i9J0k1L2m3N4o5P6q7R8"
    _git(repo, "remote", "add", "origin", f"https://josh:{token}@github.com/x/rfc_adoption.git")
    (repo / "src/out/afrinic_checkpoints/days").mkdir(parents=True)
    (repo / "src/out/afrinic_checkpoints/days/d1.status.json").write_text('{"complete": true}')
    pd.DataFrame({"tld": ["se"], "month": ["2024-01"], "n_domains": [10],
                  "ds_prevalence": [0.5]}).to_csv(repo / "src/se_tld_month.csv", index=False)
    pd.DataFrame({"month": ["2024-01"], "domain": ["www.example.fed.us."], "tld": ["fed.us"],
                  "ds_present": [0]}).to_csv(repo / "src/fed.us_domain_month.csv", index=False)
    (repo / "scripts/notes.md").write_text(f"push with {token}\n")

    out = synthetic_run / "export_host"
    rc = ex.main(["--host-repo", str(repo), "--run-dir", str(synthetic_run / "run"), "--out", str(out),
                  "--no-tar", "--block", "host"])
    assert rc == 0
    h = out / "host"
    prev = json.loads((h / "prevalence_tables.json").read_text())
    assert [p["path"] for p in prev] == ["out/rollup/tld_month.parquet", "src/se_tld_month.csv"]
    assert prev[0]["status"] == "copied" and prev[0]["rows"] == 2 and prev[0]["tlds"] == ["se"]
    assert (h / "prevalence/out__rollup__tld_month.parquet").exists()
    assert (h / "prevalence/src__se_tld_month.csv").exists()
    assert (h / "untracked/scripts/regen_timelines.py").exists()
    assert not (h / "untracked/scripts/.env").exists()
    assert "x = 2" in (h / "uncommitted.patch").read_text()
    files = pd.read_csv(h / "files.csv")
    assert "out/checkpoints/" in set(files.path)               # counted, not listed
    assert "out/with_names.parquet" in set(files.path)        # listed by name only
    assert not any("with_names" in p.name for p in h.rglob("*.parquet"))
    state = json.loads((h / "git_state.json").read_text())
    assert "scripts/tracked.py" in state["changed_tracked"]
    assert "Look through `host/untracked/`" in (out / "SUMMARY.md").read_text()
    # no credential anywhere in the export, the remote kept without it
    for p in out.rglob("*"):
        if p.is_file():
            assert token not in p.read_text(encoding="utf-8", errors="replace"), p
    assert any("https://<redacted>@github.com/x/rfc_adoption.git" in r for r in state["remotes"])
    # run outputs, per-domain tables and files holding a token stay on the host
    copied = {p.relative_to(h / "untracked").as_posix() for p in (h / "untracked").rglob("*") if p.is_file()}
    assert copied == {"scripts/regen_timelines.py"}
    reasons = dict(pd.read_csv(h / "untracked_skipped.csv")[["path", "reason"]].values)
    assert reasons["src/out/afrinic_checkpoints/days/d1.status.json"] == "inside a run-output folder"
    assert reasons["src/fed.us_domain_month.csv"] == "has a domain-name column"
    assert reasons["src/se_tld_month.csv"] == "per-TLD table: see host/prevalence/"
    assert reasons["scripts/notes.md"] == "contains something that looks like a credential"


def test_redact(ex):
    assert ex._redact("origin\thttps://u:secret@github.com/a/b.git (fetch)") == \
        "origin\thttps://<redacted>@github.com/a/b.git (fetch)"
    assert ex._redact(["git@github.com:a/b.git"]) == ["git@github.com:a/b.git"]   # ssh form has no secret
    assert ex._redact({"k": "x github_pat_" + "A" * 30}) == {"k": "x <redacted>"}
