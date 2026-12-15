"""Timeline plot: DS/DNSKEY/RRSIG prevalence over time, RFC/software dates marked.

Reads the per-(tld, month) table ``prevalence.rollup_tld_month_prevalence``
produces for one TLD and draws a connected line per record type (the actual
monthly values -- no fitting, unlike ``segmented_regression``), then overlays
a vertical line for every event that falls within the plotted date range:

* every RFC publication month in ``data/dnssec_rfc_categories.csv``, labelled
  with its category -- RFCs sharing a publication month are combined onto one
  line/label rather than drawn on top of each other;
* every ``data/software/software_support.json`` entry -- the date each DNS
  implementation first supported/signed/validated a capability tied to one of
  those RFCs. Entries sharing an exact release date are likewise combined.
* every ``data/software/distro_ships.json`` "ships" entry -- when a major OS
  release (Ubuntu/Debian/RHEL) shipped which DNS software version. A distinct
  signal from software_support: "upstream could do it" vs. "an operator's
  `apt upgrade` actually delivered it," which this project's own data shows
  can be years apart.
* every CVE in ``data/software/cve_inventory.json`` at or above
  ``cve_min_severity`` (default "CRITICAL" -- the inventory has 344 entries
  total, most of them not overlay-sized).
* every entry in ``data/sentiments/positive_sentiments.json`` and
  ``negative_sentiments.json`` -- publication dates of articles/events judged
  to have moved DNSSEC's public legitimacy up or down.
* every paper in ``data/papers/cve_papers.json`` that maps to at least one
  CVE -- the paper's own dates (vendor disclosure, preprint, publication) and
  its CVEs' publication dates, each label prefixed with the paper's ID. Each
  paper also gets a connector lane near the bottom of every panel: a
  horizontal bar spanning that paper's dates, with a square at each paper
  date and an X at each CVE date, so it's clear which CVEs belong to which
  paper even when two papers' events interleave.
* every paper in ``data/papers/cve_papers.json``, CVE or not (measurement
  studies, operator studies, attack papers with no CVE) -- one line at the
  paper's earliest public date: preprint, else venue publication, else
  ``approx_date``. A paper with no date at all is skipped. When ``paper_cve``
  is drawn too, papers it already shows in a lane are left out here.

Event categories each get one fixed color from EVENT_COLORS, so a reader can
tell "this is an RFC" from "this is a CVE" at a glance, however many
categories eventually overlay onto the same timeline (CVEs are meant to join
later). Labels from every category share one height-staggering pass so two
events close in time -- whichever categories they belong to -- don't overlap.
``plot_tld_timeline(events=...)`` restricts the overlay to a chosen subset of
those categories (e.g. RFCs only, or sentiments only).

Uses a real date axis, not the categorical string-month axis
``segmented_regression`` uses -- that one can get away with it only because it
requires a gap-free series first. This plot has no such requirement, so an
event date has to be placeable (and a gap has to be visually a gap) regardless
of whether the exact month it falls in has an observed data point.
"""

from __future__ import annotations

import csv
import json
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Sequence

import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import pandas as pd

from openintel_rfc import config
from openintel_rfc.utils import PipelineError

__all__ = [
    "DEFAULT_METRICS",
    "DEFAULT_RFC_CATEGORIES_PATH",
    "DEFAULT_SOFTWARE_SUPPORT_PATH",
    "DEFAULT_DISTRO_SHIPS_PATH",
    "DEFAULT_CVE_INVENTORY_PATH",
    "DEFAULT_POSITIVE_SENTIMENTS_PATH",
    "DEFAULT_NEGATIVE_SENTIMENTS_PATH",
    "DEFAULT_PAPER_CVES_PATH",
    "CVE_SEVERITY_ORDER",
    "EVENT_COLORS",
    "EVENT_ALIASES",
    "expand_event_names",
    "default_timeline_filename",
    "load_rfc_events",
    "load_software_support_events",
    "load_distro_ship_events",
    "load_cve_events",
    "load_positive_sentiment_events",
    "load_negative_sentiment_events",
    "PaperCveMapping",
    "load_paper_cve_mappings",
    "paper_cve_events",
    "load_paper_cve_events",
    "load_paper_events",
    "plot_tld_timeline",
]

DEFAULT_METRICS: tuple[str, ...] = ("ds_prevalence", "dnskey_prevalence", "rrsig_prevalence")

#: Point size of an event label and the DPI it's rendered/saved at -- shared by
#: the lane-assignment math below (which needs to know how many pixels a
#: label actually occupies) and the final plt.savefig call, so the two never
#: silently disagree about scale.
LABEL_FONTSIZE: int = 6
SAVE_DPI: int = 150

#: Per-attempt downward nudge when resolving a label collision, as a fraction
#: of the axis's y-range, and how many times to try before giving up and
#: accepting the overlap (a pathological cluster, not a crash).
LABEL_NUDGE_FRACTION: float = 0.015
MAX_LABEL_NUDGES: int = 150

#: These aren't part of openintel_rfc's own inputs, so their defaults live
#: here rather than in that package's config.
DEFAULT_RFC_CATEGORIES_PATH: Path = config.PROJECT_ROOT / "data" / "dnssec_rfc_categories.csv"
DEFAULT_SOFTWARE_SUPPORT_PATH: Path = (
    config.PROJECT_ROOT / "data" / "software" / "software_support.json"
)
DEFAULT_DISTRO_SHIPS_PATH: Path = config.PROJECT_ROOT / "data" / "software" / "distro_ships.json"
DEFAULT_CVE_INVENTORY_PATH: Path = (
    config.PROJECT_ROOT / "data" / "software" / "cve_inventory.json"
)
DEFAULT_POSITIVE_SENTIMENTS_PATH: Path = (
    config.PROJECT_ROOT / "data" / "sentiments" / "positive_sentiments.json"
)
DEFAULT_NEGATIVE_SENTIMENTS_PATH: Path = (
    config.PROJECT_ROOT / "data" / "sentiments" / "negative_sentiments.json"
)
DEFAULT_PAPER_CVES_PATH: Path = config.PROJECT_ROOT / "data" / "papers" / "cve_papers.json"

#: Where the paper->CVE connector lanes sit, in axes-fraction y: the first
#: lane's height above the panel's bottom edge and the gap between lanes.
PAPER_LANE_BASE: float = 0.05
PAPER_LANE_STEP: float = 0.06

#: Low-to-high, matching the strings cve_inventory.json uses.
CVE_SEVERITY_ORDER: tuple[str, ...] = ("LOW", "MEDIUM", "HIGH", "CRITICAL")

#: One fixed color per event category. Keep existing entries where they are so
#: a category already in use never changes color just because another one was
#: added. "sentiment_positive" is deliberately not tab:blue -- that's already
#: the prevalence line's own color, and reusing it would make an event marker
#: hard to tell apart from the data at a glance. "sentiment_negative" is
#: deliberately not a plain yellow -- yellow text on a white plot background
#: is a legibility problem, not just an aesthetic one.
EVENT_COLORS: dict[str, str] = {
    "rfc": "tab:red",
    "software_support": "tab:purple",
    "distro_ship": "tab:green",
    "cve": "tab:orange",
    "sentiment_positive": "tab:cyan",
    "sentiment_negative": "tab:olive",
    "paper_cve": "tab:brown",
    "paper": "tab:pink",
}


def _format_rfc_month_label(rfcs: list[tuple[int, str]]) -> str:
    """One month's RFCs as a label, grouped by category.

    ``rfcs`` is (rfc_number, category) pairs; an empty category gets no
    bracket. Groups are ordered by their lowest RFC number, e.g.
    [(4033, "validation"), (4034, "signing"), (4035, "validation")] ->
    "RFC 4033/4035 [validation], 4034 [signing]".
    """
    by_category: dict[str, list[int]] = defaultdict(list)
    for number, category in sorted(rfcs):
        by_category[category].append(number)
    parts = [
        "/".join(str(n) for n in numbers) + (f" [{category}]" if category else "")
        for category, numbers in by_category.items()
    ]
    return "RFC " + ", ".join(parts)


def load_rfc_events(path: Path | str | None = None) -> list[tuple[pd.Timestamp, str]]:
    """Every RFC's (publication month, label), one entry per distinct month.

    Reads a CSV with ``rfc_number``, ``release_date`` (YYYY-MM) and
    ``category`` columns. RFCs sharing a publication month (e.g.
    4033/4034/4035) are combined into one label instead of overlapping lines
    at one date; see ``_format_rfc_month_label`` for the label format.
    """
    file_path = Path(path) if path else DEFAULT_RFC_CATEGORIES_PATH
    if not file_path.is_file():
        raise PipelineError(f"RFC categories file not found: {file_path}")

    by_month: dict[pd.Timestamp, list[tuple[int, str]]] = defaultdict(list)
    with file_path.open(newline="", encoding="utf-8-sig") as handle:
        for row in csv.DictReader(handle):
            number = (row.get("rfc_number") or "").strip()
            raw_date = (row.get("release_date") or "").strip()
            if not number or not raw_date:
                raise PipelineError(
                    f"Row {row!r} in {file_path} is missing rfc_number or release_date."
                )
            month = pd.Timestamp(raw_date).replace(day=1)
            by_month[month].append((int(number), (row.get("category") or "").strip()))
    return [(month, _format_rfc_month_label(rfcs)) for month, rfcs in sorted(by_month.items())]


def load_software_support_events(
    path: Path | str | None = None,
) -> list[tuple[pd.Timestamp, str]]:
    """Every software_support.json entry's (release date, label).

    Entries that share an exact release date (three groups do, e.g. unbound
    0.7.1 on 2009-11-23 both gaining algorithm-12 validation and trust-anchor
    rollover on the same day) are combined onto one label rather than drawn as
    separate overlapping lines.
    """
    file_path = Path(path) if path else DEFAULT_SOFTWARE_SUPPORT_PATH
    if not file_path.is_file():
        raise PipelineError(f"Software support file not found: {file_path}")
    payload = json.loads(file_path.read_text(encoding="utf-8"))

    by_date: dict[pd.Timestamp, list[str]] = defaultdict(list)
    for entry in payload.get("support", []):
        day = pd.Timestamp(entry["released"])
        label = f"{entry['implementation']} {entry['capability']} {entry['observable']}"
        by_date[day].append(label)
    return [(day, "; ".join(labels)) for day, labels in sorted(by_date.items())]


def load_distro_ship_events(path: Path | str | None = None) -> list[tuple[pd.Timestamp, str]]:
    """Every distro_ships.json "ships" entry's (release date, label).

    Only ``ships`` (the dated OS releases that also record which DNS software
    version they carried) is used -- ``major_releases`` in the same file is a
    broader, undated-DNS-version list kept for that file's own chance-rate
    statistics, not an event worth marking here.
    """
    file_path = Path(path) if path else DEFAULT_DISTRO_SHIPS_PATH
    if not file_path.is_file():
        raise PipelineError(f"Distro ships file not found: {file_path}")
    payload = json.loads(file_path.read_text(encoding="utf-8"))

    by_date: dict[pd.Timestamp, list[str]] = defaultdict(list)
    for entry in payload.get("ships", []):
        day = pd.Timestamp(entry["released"])
        by_date[day].append(str(entry.get("name", entry.get("distribution", "?"))))
    return [(day, "; ".join(labels)) for day, labels in sorted(by_date.items())]


def load_cve_events(
    path: Path | str | None = None,
    *,
    min_severity: str = "HIGH",
) -> list[tuple[pd.Timestamp, str]]:
    """Every CVE in cve_inventory.json at or above ``min_severity``.

    An entry with no recorded severity is always excluded -- there is nothing
    to compare against a threshold. 344 CVEs total across the 8 programs; at
    the default "CRITICAL" that is 12, which is what makes this usable as a
    timeline overlay at all.
    """
    if min_severity not in CVE_SEVERITY_ORDER:
        raise PipelineError(
            f"min_severity must be one of {CVE_SEVERITY_ORDER}, got {min_severity!r}."
        )
    threshold = CVE_SEVERITY_ORDER.index(min_severity)

    file_path = Path(path) if path else DEFAULT_CVE_INVENTORY_PATH
    if not file_path.is_file():
        raise PipelineError(f"CVE inventory file not found: {file_path}")
    payload = json.loads(file_path.read_text(encoding="utf-8"))

    by_date: dict[pd.Timestamp, list[str]] = defaultdict(list)
    for product, cves in payload.get("by_product", {}).items():
        for entry in cves:
            severity = entry.get("severity")
            if severity not in CVE_SEVERITY_ORDER or CVE_SEVERITY_ORDER.index(severity) < threshold:
                continue
            day = pd.Timestamp(entry["published"])
            by_date[day].append(f"{product} {entry['cve']}")

    events: list[tuple[pd.Timestamp, str]] = []
    for day, labels in sorted(by_date.items()):
        if len(labels) <= 3:
            events.append((day, "; ".join(labels)))
            continue
        # A handful of CVEs sharing a date reads fine as a joined list; a batch
        # disclosure does not -- 7 CRITICAL unbound CVEs all carry a published
        # date of 2021-04-27 (NVD backdating a late batch review), and joining
        # all 7 into one label is long enough to break the plot's layout.
        # Past 3, summarize instead of listing every one.
        products = sorted({label.split(" ", 1)[0] for label in labels})
        summary = (
            f"{products[0]}: {len(labels)} CVEs"
            if len(products) == 1
            else f"{len(labels)} CVEs ({', '.join(products)})"
        )
        events.append((day, summary))
    return events


def _load_sentiment_entries(path: Path) -> list[tuple[pd.Timestamp, str]]:
    """Shared loader for positive_sentiments.json / negative_sentiments.json.

    Both files share one schema, but the hand-maintained date field's name
    isn't even consistent *within* one file: negative_sentiments.json spells
    it "Publicatiion Date" (double i) for its first entry and "Publiction
    Date" (the same typo positive_sentiments.json uses throughout) for the
    rest. Every plausible spelling is tried per entry rather than assuming
    one -- a KeyError here would silently drop the whole file's events.
    """
    if not path.is_file():
        raise PipelineError(f"Sentiments file not found: {path}")
    payload = json.loads(path.read_text(encoding="utf-8"))

    date_keys = ("Publiction Date", "Publicatiion Date", "Publication Date")
    by_date: dict[pd.Timestamp, list[str]] = defaultdict(list)
    for entry in payload.get("sentiments", []):
        raw_date = next((entry[key] for key in date_keys if key in entry), None)
        if raw_date is None:
            raise PipelineError(
                f"Sentiment entry {entry.get('sentimentID', '?')!r} in {path} has none of "
                f"the expected date fields {date_keys}."
            )
        day = pd.Timestamp(raw_date)
        label = str(entry.get("sentimentID") or entry.get("Title") or "?")
        by_date[day].append(label)
    return [(day, "; ".join(labels)) for day, labels in sorted(by_date.items())]


def load_positive_sentiment_events(
    path: Path | str | None = None,
) -> list[tuple[pd.Timestamp, str]]:
    """Every positive_sentiments.json entry's (publication date, label)."""
    return _load_sentiment_entries(Path(path) if path else DEFAULT_POSITIVE_SENTIMENTS_PATH)


def load_negative_sentiment_events(
    path: Path | str | None = None,
) -> list[tuple[pd.Timestamp, str]]:
    """Every negative_sentiments.json entry's (publication date, label)."""
    return _load_sentiment_entries(Path(path) if path else DEFAULT_NEGATIVE_SENTIMENTS_PATH)


#: cve_papers.json date fields, in the order they're labelled, and the word
#: each gets in an event label.
_PAPER_DATE_FIELDS: tuple[tuple[str, str], ...] = (
    ("disclosure_date", "disclosed to vendors"),
    ("preprint_date", "preprint"),
    ("publication_date", "published"),
)

#: Suffix marking a paper->CVE link weaker than the paper naming the CVE
#: itself (see cve_papers.json's link_basis_values).
_LINK_BASIS_SUFFIX: dict[str, str] = {
    "named_in_paper": "",
    "vendor_credit": " (vendor credit)",
    "unverified": " (unverified)",
}


@dataclass(frozen=True)
class PaperCveMapping:
    """One paper and the CVEs mapped to it, with every date already parsed.

    ``paper_dates`` is (date, kind) with kind from _PAPER_DATE_FIELDS;
    ``cves`` is (published date, CVE ID, link_basis).
    """

    paper_id: str
    paper_dates: tuple[tuple[pd.Timestamp, str], ...]
    cves: tuple[tuple[pd.Timestamp, str, str], ...]

    @property
    def span(self) -> tuple[pd.Timestamp, pd.Timestamp]:
        """Earliest and latest date across the paper and its CVEs."""
        dates = [d for d, _ in self.paper_dates] + [d for d, _, _ in self.cves]
        return min(dates), max(dates)


def load_paper_cve_mappings(path: Path | str | None = None) -> list[PaperCveMapping]:
    """Every cve_papers.json paper that maps to at least one CVE.

    A paper with an empty ``cves`` list (kept in the file as a record that it
    was checked and has no CVE) isn't a mapping, so it's skipped. A paper
    needs at least one of its own dates, and every CVE a ``published`` date --
    without them there's nothing to connect.
    """
    file_path = Path(path) if path else DEFAULT_PAPER_CVES_PATH
    if not file_path.is_file():
        raise PipelineError(f"Paper/CVE mapping file not found: {file_path}")
    payload = json.loads(file_path.read_text(encoding="utf-8"))

    mappings: list[PaperCveMapping] = []
    for paper in payload.get("papers", []):
        paper_id = paper.get("paper_id")
        if not paper_id:
            raise PipelineError(f"Paper {paper.get('title', '?')!r} in {file_path} has no paper_id.")
        if not paper.get("cves"):
            continue
        paper_dates = tuple(
            (pd.Timestamp(paper[field]), kind)
            for field, kind in _PAPER_DATE_FIELDS
            if paper.get(field)
        )
        if not paper_dates:
            raise PipelineError(
                f"Paper {paper_id!r} in {file_path} has none of the date fields "
                f"{[field for field, _ in _PAPER_DATE_FIELDS]}."
            )
        cves = []
        for entry in paper["cves"]:
            if not entry.get("cve") or not entry.get("published"):
                raise PipelineError(
                    f"A CVE under paper {paper_id!r} in {file_path} is missing cve or published."
                )
            basis = entry.get("link_basis", "unverified")
            if basis not in _LINK_BASIS_SUFFIX:
                raise PipelineError(
                    f"{entry['cve']} under paper {paper_id!r} has link_basis {basis!r}; "
                    f"expected one of {list(_LINK_BASIS_SUFFIX)}."
                )
            cves.append((pd.Timestamp(entry["published"]), entry["cve"], basis))
        mappings.append(PaperCveMapping(paper_id, paper_dates, tuple(sorted(cves))))
    return mappings


def paper_cve_events(mappings: Sequence[PaperCveMapping]) -> list[tuple[pd.Timestamp, str]]:
    """(date, label) events for each mapping's paper dates and CVE dates.

    Every label starts with the paper ID so a CVE line names the paper it
    belongs to. Within one paper, same-day dates share a label (the three
    BIND CVEs of 2026-07-22, say); two *different* papers' events on the same
    day (KeyTrap's and the NSEC3 paper's CVEs, both 2024-02-14) stay separate
    so each label still names one paper.
    """
    events: list[tuple[pd.Timestamp, str]] = []
    for mapping in mappings:
        kinds_by_date: dict[pd.Timestamp, list[str]] = defaultdict(list)
        for day, kind in mapping.paper_dates:
            kinds_by_date[day].append(kind)
        for day, kinds in kinds_by_date.items():
            events.append((day, f"{mapping.paper_id} {' + '.join(kinds)}"))

        cves_by_date: dict[pd.Timestamp, dict[str, list[str]]] = defaultdict(
            lambda: defaultdict(list)
        )
        for day, cve, basis in mapping.cves:
            cves_by_date[day][basis].append(cve)
        for day, by_basis in cves_by_date.items():
            parts = [
                _compact_cve_ids(cves) + _LINK_BASIS_SUFFIX[basis]
                for basis, cves in by_basis.items()
            ]
            events.append((day, f"{mapping.paper_id} → {', '.join(parts)}"))
    return sorted(events, key=lambda event: event[0])


def _compact_cve_ids(cves: Sequence[str]) -> str:
    """Same-year CVE IDs share their prefix: CVE-2026-10723/13204/13321.

    A vertical label longer than the panel is tall runs off the plot, which
    three full IDs each followed by "(vendor credit)" already did.
    """
    prefixes = {cve.rsplit("-", 1)[0] for cve in cves}
    if len(cves) > 1 and len(prefixes) == 1:
        return f"{prefixes.pop()}-" + "/".join(cve.rsplit("-", 1)[1] for cve in cves)
    return ", ".join(cves)


def load_paper_cve_events(path: Path | str | None = None) -> list[tuple[pd.Timestamp, str]]:
    """cve_papers.json as (date, label) events; see ``paper_cve_events``."""
    return paper_cve_events(load_paper_cve_mappings(path))


#: cve_papers.json fields tried, earliest first, for a paper's own marker date.
_PAPER_MARKER_DATE_FIELDS: tuple[str, ...] = ("preprint_date", "publication_date", "approx_date")


def load_paper_events(
    path: Path | str | None = None, *, skip_ids: Sequence[str] = ()
) -> list[tuple[pd.Timestamp, str]]:
    """Every cve_papers.json paper as one (earliest public date, paper_id) event.

    Unlike ``load_paper_cve_mappings`` this keeps papers with no CVE, so
    measurement and operator studies get a marker too. ``skip_ids`` leaves out
    papers already drawn elsewhere (the paper_cve lanes).
    """
    file_path = Path(path) if path else DEFAULT_PAPER_CVES_PATH
    with open(file_path, encoding="utf-8") as fh:
        payload = json.load(fh)
    skip = set(skip_ids)
    events: list[tuple[pd.Timestamp, str]] = []
    for paper in payload.get("papers", []):
        paper_id = paper.get("paper_id")
        if not paper_id:
            raise PipelineError(f"Paper {paper.get('title', '?')!r} in {file_path} has no paper_id.")
        if paper_id in skip:
            continue
        dates = [pd.Timestamp(paper[f]) for f in _PAPER_MARKER_DATE_FIELDS if paper.get(f)]
        if dates:
            events.append((min(dates), str(paper_id)))
    return sorted(events)


def _draw_paper_cve_lanes(
    ax,
    mappings: Sequence[PaperCveMapping],
    window_start: pd.Timestamp,
    window_end: pd.Timestamp,
) -> list:
    """Draw one connector lane per paper near the panel's bottom edge.

    Each lane is a bar from the paper's earliest to latest date (clipped to
    the plotted window, with an ellipsis on a clipped side), a square at each
    paper date, an X at each CVE date, and the paper ID at its left end.
    Returns the ID labels' display-space boxes so event labels nudged down
    from the top steer around them.
    """
    color = EVENT_COLORS["paper_cve"]
    transform = ax.get_xaxis_transform()  # x in data units, y in axes fraction
    renderer = ax.figure.canvas.get_renderer()
    boxes: list = []
    lane = 0
    for mapping in mappings:
        first, last = mapping.span
        if last < window_start or first > window_end:
            continue
        y = PAPER_LANE_BASE + lane * PAPER_LANE_STEP
        lane += 1
        lo, hi = max(first, window_start), min(last, window_end)
        ax.plot([lo, hi], [y, y], transform=transform, color=color, linewidth=1.5,
                solid_capstyle="butt", scalex=False, scaley=False)
        for dates, marker in (
            ([d for d, _ in mapping.paper_dates], "s"),
            ([d for d, _, _ in mapping.cves], "X"),
        ):
            shown = [d for d in dates if window_start <= d <= window_end]
            if shown:
                ax.plot(shown, [y] * len(shown), transform=transform, linestyle="none",
                        marker=marker, markersize=5, color=color, scalex=False, scaley=False)
        clipped_prefix = "… " if first < window_start else ""
        text = ax.text(
            lo, y, f"{clipped_prefix}{mapping.paper_id} ",
            transform=transform, ha="right", va="center", fontsize=LABEL_FONTSIZE,
            color=color, fontweight="bold",
        )
        boxes.append(text.get_window_extent(renderer=renderer))
        if last > window_end:
            ax.text(hi, y, " …", transform=transform, ha="left", va="center",
                    fontsize=LABEL_FONTSIZE, color=color)
    return boxes


#: Shorthands accepted wherever event categories are chosen by name.
EVENT_ALIASES: dict[str, tuple[str, ...]] = {
    "all": tuple(EVENT_COLORS),
    "sentiment": ("sentiment_positive", "sentiment_negative"),
}


def expand_event_names(names: Sequence[str]) -> list[str]:
    """Resolve aliases ("all", "sentiment") into EVENT_COLORS keys, deduplicated.

    Returned in EVENT_COLORS order, so the same selection always yields the
    same default filename regardless of the order it was typed in.
    """
    wanted: set[str] = set()
    for name in names:
        if name in EVENT_ALIASES:
            wanted.update(EVENT_ALIASES[name])
        elif name in EVENT_COLORS:
            wanted.add(name)
        else:
            raise PipelineError(
                f"Unknown event category {name!r}; expected one of "
                f"{list(EVENT_COLORS) + list(EVENT_ALIASES)}."
            )
    return [name for name in EVENT_COLORS if name in wanted]


def default_timeline_filename(tld: str, events: Sequence[str]) -> str:
    """``<tld>_timeline.png`` for every category, else a suffix naming the subset.

    E.g. RFCs + both sentiment kinds -> ``se_timeline_rfc_sentiment.png``, so
    plots of different subsets don't overwrite each other.
    """
    chosen = [name for name in EVENT_COLORS if name in set(events)]
    if chosen == list(EVENT_COLORS):
        return f"{tld}_timeline.png"
    if not chosen:
        return f"{tld}_timeline_no_events.png"
    tokens: list[str] = []
    for name in chosen:
        if name.startswith("sentiment_") and set(EVENT_ALIASES["sentiment"]) <= set(chosen):
            if "sentiment" not in tokens:
                tokens.append("sentiment")
        else:
            tokens.append(name)
    return f"{tld}_timeline_{'_'.join(tokens)}.png"


def _overlaps(a, b) -> bool:
    """Whether two matplotlib display-space bounding boxes intersect."""
    return a.x0 < b.x1 and b.x0 < a.x1 and a.y0 < b.y1 and b.y0 < a.y1


def plot_tld_timeline(
    input_path: Path | str,
    tld: str,
    *,
    metrics: Sequence[str] = DEFAULT_METRICS,
    events: Sequence[str] | None = None,
    rfc_categories_path: Path | str | None = None,
    software_support_path: Path | str | None = None,
    distro_ships_path: Path | str | None = None,
    cve_path: Path | str | None = None,
    cve_min_severity: str = "CRITICAL",
    positive_sentiments_path: Path | str | None = None,
    negative_sentiments_path: Path | str | None = None,
    paper_cves_path: Path | str | None = None,
    out_path: Path | str | None = None,
) -> Path:
    """Plot DS/DNSKEY/RRSIG prevalence over time for one TLD, events marked.

    ``events`` picks which EVENT_COLORS categories to overlay (None = all of
    them; an empty sequence = data lines only). Unselected categories' source
    files aren't read at all.
    """
    selected = list(EVENT_COLORS) if events is None else list(dict.fromkeys(events))
    unknown = [name for name in selected if name not in EVENT_COLORS]
    if unknown:
        raise PipelineError(
            f"Unknown event categories {unknown}; expected some of {list(EVENT_COLORS)}."
        )

    df = pd.read_parquet(input_path)
    tld_df = df[df["tld"] == tld].copy()
    if tld_df.empty:
        raise PipelineError(f"No rows for tld={tld!r} in {input_path}")

    tld_df["month"] = pd.PeriodIndex(tld_df["month"], freq="M").to_timestamp()
    tld_df = tld_df.sort_values("month").reset_index(drop=True)
    window_start, window_end = tld_df["month"].min(), tld_df["month"].max()
    span_months = max(len(tld_df), 1)

    paper_cve_mappings = (
        load_paper_cve_mappings(paper_cves_path) if "paper_cve" in selected else []
    )

    # One combined, time-sorted list across every category, so the height
    # staggering below (which exists to keep close-together labels legible)
    # sees all of them together rather than restarting per category.
    loaders: dict[str, Callable[[], list[tuple[pd.Timestamp, str]]]] = {
        "rfc": lambda: load_rfc_events(rfc_categories_path),
        "software_support": lambda: load_software_support_events(software_support_path),
        "distro_ship": lambda: load_distro_ship_events(distro_ships_path),
        "cve": lambda: load_cve_events(cve_path, min_severity=cve_min_severity),
        "sentiment_positive": lambda: load_positive_sentiment_events(positive_sentiments_path),
        "sentiment_negative": lambda: load_negative_sentiment_events(negative_sentiments_path),
        "paper_cve": lambda: paper_cve_events(paper_cve_mappings),
        "paper": lambda: load_paper_events(
            paper_cves_path, skip_ids=[m.paper_id for m in paper_cve_mappings]
        ),
    }
    categorized: list[tuple[pd.Timestamp, str, str]] = [
        (when, label, category)
        for category in selected
        for when, label in loaders[category]()
        if window_start <= when <= window_end
    ]
    categorized.sort(key=lambda item: item[0])

    metrics = list(metrics)
    # Width scales with the data's actual time span (not a fixed 11in) so a
    # multi-year timeline with a dense stretch of events gets proportionally
    # more horizontal room for labels to spread out, instead of staying as
    # cramped as a 2-year plot would be.
    fig_width = max(11.0, span_months * 0.18)
    fig, axes = plt.subplots(len(metrics), 1, figsize=(fig_width, 4.5 * len(metrics)), sharex=True)
    if len(metrics) == 1:
        axes = [axes]

    for ax, metric in zip(axes, metrics):
        ax.plot(tld_df["month"], tld_df[metric], "o-", markersize=3, linewidth=1, color="tab:blue")
        ax.set_title(f"{tld}: {metric}")
        ax.set_ylabel("prevalence")

    axes[-1].set_xlabel("month")
    # Explicit month ticks instead of matplotlib's default (which collapses to
    # bare years over a long span). The interval scales with the span so a
    # multi-decade plot still gets month-labelled ticks without cramming in
    # one per calendar month.
    interval = max(1, round(span_months / 20))
    for ax in axes:
        ax.xaxis.set_major_locator(mdates.MonthLocator(interval=interval))
    axes[-1].xaxis.set_major_formatter(mdates.DateFormatter("%Y-%m"))
    fig.autofmt_xdate()
    # Finalize the layout (axis positions, margins) before placing event
    # labels below -- ax.text() annotations don't participate in tight_layout
    # at all, so doing this first means the collision detection measures
    # against the exact geometry the figure will actually be saved with,
    # rather than an approximation that layout could still shift afterward.
    plt.tight_layout()

    fig.canvas.draw()
    renderer = fig.canvas.get_renderer()

    for ax in axes:
        bottom, top = ax.get_ylim()
        step = LABEL_NUDGE_FRACTION * (top - bottom)
        # Lanes first, so labels nudged down from the top avoid their IDs.
        placed_boxes: list = _draw_paper_cve_lanes(
            ax, paper_cve_mappings, window_start, window_end
        )
        for when, label, category in categorized:
            color = EVENT_COLORS[category]
            ax.axvline(when, color=color, linestyle="--", linewidth=0.8, alpha=0.7)
            y = top
            text_obj = ax.text(
                when, y, label, rotation=90, fontsize=LABEL_FONTSIZE,
                color=color, ha="right", va="top",
            )
            # Real collision avoidance: nudge the label down, by an amount
            # measured against its *actual rendered size* (not an estimate of
            # how many pixels a label "should" take), until it clears every
            # label already placed on this axis or we run out of room/patience
            # -- at which point the overlap is accepted as the least-bad
            # option for however dense that stretch genuinely is.
            bbox = text_obj.get_window_extent(renderer=renderer)
            attempts = 0
            while (
                any(_overlaps(bbox, other) for other in placed_boxes)
                and y - step > bottom
                and attempts < MAX_LABEL_NUDGES
            ):
                y -= step
                text_obj.set_position((when, y))
                bbox = text_obj.get_window_extent(renderer=renderer)
                attempts += 1
            placed_boxes.append(bbox)

    out_path = Path(out_path) if out_path else Path(default_timeline_filename(tld, selected))
    plt.savefig(out_path, dpi=SAVE_DPI)
    plt.close(fig)
    return out_path
