from __future__ import annotations

import html
import json
import math
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import datetime
from typing import Any


Json = dict[str, Any]


@dataclass(frozen=True)
class EraSpec:
    id: str
    start_year: int
    end_year: int | None
    label: str
    title: str
    deck: str


ERA_SPECS = (
    EraSpec(
        "core-constellation",
        2018,
        2019,
        "2018–2019",
        "A core constellation forms",
        "A broad opening year tightens around a durable group of recurring artists.",
    ),
    EraSpec(
        "wider-field",
        2020,
        2021,
        "2020–2021",
        "The field widens",
        "Familiar names remain, but no small group holds the record as tightly.",
    ),
    EraSpec(
        "obsession-peak",
        2022,
        2022,
        "2022",
        "An obsession peak",
        "One year stands apart for concentrated attention around a small set of artists.",
    ),
    EraSpec(
        "rapid-handoffs",
        2023,
        2024,
        "2023–2024",
        "Rapid handoffs",
        "The lead changes quickly while the archive crosses from export history to API capture.",
    ),
    EraSpec(
        "open-field",
        2025,
        None,
        "2025–present",
        "An open field, with returns",
        "Attention spreads out again while earlier anchors remain visible in the leading group.",
    ),
)


DEEP_DIVES = (
    ("almanac.html", "Listening Almanac", "Day-by-day activity"),
    ("midnight-index.html", "Midnight Index", "Weekday and hour rhythm"),
    ("artist-eras.html", "Artist Eras", "Quarterly artist small multiples"),
    ("taste-river.html", "Taste River", "Caveated genre signals"),
    ("comeback-tracks.html", "Comeback Tracks", "Songs returning after long gaps"),
    ("streaks.html", "Listening Streaks", "Active runs and quiet gaps"),
    ("provenance.html", "Data Provenance", "Sources, overlap, and coverage"),
    ("year-covers.html", "Yearly Album Covers", "Generated yearly fingerprints"),
    ("repetition-map.html", "Repetition Map", "Track lifespan and repeat behavior"),
)


def escape(value: Any) -> str:
    return html.escape(str(value), quote=True)


def parse_dt(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def _source_name(source_label: str) -> str:
    return {
        "export": "Account export",
        "api": "API capture",
        "export+api": "Export + API overlap",
    }.get(source_label, source_label.replace("_", " ").title())


def _top_overlap(
    left: Counter[str], right: Counter[str], count: int = 10
) -> int | None:
    if not left or not right:
        return None
    return len(
        {name for name, _plays in left.most_common(count)}
        & {name for name, _plays in right.most_common(count)}
    )


def _jensen_shannon(left: Counter[str], right: Counter[str]) -> float | None:
    if not left or not right:
        return None
    keys = set(left) | set(right)
    left_total = sum(left.values())
    right_total = sum(right.values())
    left_share = {key: left[key] / left_total for key in keys}
    right_share = {key: right[key] / right_total for key in keys}
    midpoint = {key: (left_share[key] + right_share[key]) / 2 for key in keys}

    def divergence(shares: dict[str, float]) -> float:
        return sum(
            share * math.log2(share / midpoint[key])
            for key, share in shares.items()
            if share
        )

    return (divergence(left_share) + divergence(right_share)) / 2


def _era_contains(spec: EraSpec, year: int) -> bool:
    return year >= spec.start_year and (spec.end_year is None or year <= spec.end_year)


def build_era_summaries(context: Json) -> list[Json]:
    events = context.get("events") or []
    tracks = context.get("tracks") or {}
    if not events:
        return []

    rows: list[Json] = []
    yearly_artists: dict[int, Counter[str]] = defaultdict(Counter)
    for event in events:
        played_at = parse_dt(event["played_at"])
        track = tracks.get(event["track_id"], {})
        artist = track.get("artist_name") or "Unknown"
        row = {
            "played_at": played_at,
            "artist": artist,
            "source": event.get("source_label") or "unknown",
        }
        rows.append(row)
        yearly_artists[played_at.year][artist] += 1

    summaries: list[Json] = []
    for spec in ERA_SPECS:
        era_rows = [row for row in rows if _era_contains(spec, row["played_at"].year)]
        if not era_rows:
            continue

        artist_counts = Counter(row["artist"] for row in era_rows)
        source_counts = Counter(row["source"] for row in era_rows)
        day_counts = Counter(row["played_at"].date().isoformat() for row in era_rows)
        month_counts: Counter[str] = Counter()
        month_days: dict[str, set[str]] = defaultdict(set)
        for row in era_rows:
            month = row["played_at"].strftime("%Y-%m")
            month_counts[month] += 1
            month_days[month].add(row["played_at"].date().isoformat())

        total = len(era_rows)
        top_artists = [
            {
                "name": name,
                "plays": plays,
                "share": plays / total,
            }
            for name, plays in artist_counts.most_common(8)
        ]
        top_five_share = (
            sum(plays for _name, plays in artist_counts.most_common(5)) / total
        )
        start = min(row["played_at"] for row in era_rows)
        end = max(row["played_at"] for row in era_rows)
        era_label = spec.label
        if spec.end_year is None:
            era_label = f"{spec.start_year}–{end.strftime('%b %Y')}"

        summaries.append(
            {
                "id": spec.id,
                "label": era_label,
                "title": spec.title,
                "deck": spec.deck,
                "events": total,
                "active_days": len(day_counts),
                "unique_artists": len(artist_counts),
                "top_five_share": top_five_share,
                "top_artists": top_artists,
                "months": [
                    {
                        "month": month,
                        "events": month_counts[month],
                        "active_days": len(month_days[month]),
                    }
                    for month in sorted(month_counts)
                ],
                "sources": [
                    {
                        "name": _source_name(source),
                        "events": count,
                        "share": count / total,
                    }
                    for source, count in source_counts.most_common()
                ],
                "start": start.date().isoformat(),
                "end": end.date().isoformat(),
                "yearly_artists": {
                    year: yearly_artists[year]
                    for year in range(spec.start_year, (spec.end_year or end.year) + 1)
                    if yearly_artists[year]
                },
            }
        )

    by_id = {summary["id"]: summary for summary in summaries}
    for summary in summaries:
        summary["interpretation"], summary["boundary_note"] = _era_copy(
            summary,
            by_id,
            yearly_artists,
        )
        summary.pop("yearly_artists", None)
    return summaries


def _era_copy(
    summary: Json,
    by_id: dict[str, Json],
    yearly_artists: dict[int, Counter[str]],
) -> tuple[str, str]:
    top_artist = summary["top_artists"][0] if summary["top_artists"] else None
    top_name = top_artist["name"] if top_artist else "No named artist"
    top_share = top_artist["share"] if top_artist else 0
    top_five = summary["top_five_share"]

    if summary["id"] == "core-constellation":
        overlap = _top_overlap(yearly_artists[2018], yearly_artists[2019])
        overlap_text = (
            f"{overlap} of the top 10 artists carry across both years"
            if overlap is not None
            else "the two years share a visible core"
        )
        return (
            f"{top_name} leads the combined period at {top_share:.1%} of captured plays; "
            f"the top five account for {top_five:.1%}. {overlap_text.capitalize()}.",
            "The first boundary is structural: 2019 concentrates around the opening record’s recurring names before the mix spreads out in 2020.",
        )

    if summary["id"] == "wider-field":
        previous = by_id.get("core-constellation", {})
        previous_share = previous.get("top_five_share")
        comparison = (
            f", down from {previous_share:.1%} in 2018–2019"
            if previous_share is not None
            else ""
        )
        return (
            f"The top-five share falls to {top_five:.1%}{comparison}. {top_name} leads, "
            f"but at only {top_share:.1%}: this is breadth in the observed record, not a claim about a life change.",
            "The next boundary is unusually clear: 2022 pulls attention back into a much smaller circle.",
        )

    if summary["id"] == "obsession-peak":
        overlap = _top_overlap(yearly_artists[2021], yearly_artists[2022])
        return (
            f"The top five reach {top_five:.1%} of captured plays, led by {top_name} at {top_share:.1%}. "
            f"Only {overlap if overlap is not None else 'a few'} of 2021’s top 10 remain in 2022’s top 10.",
            "This is an editorial era because concentration and turnover move together; no external event is inferred as the cause.",
        )

    if summary["id"] == "rapid-handoffs":
        return (
            f"No artist reaches 6% across the two-year period. {top_name} leads at {top_share:.1%}, "
            f"and the top five hold {top_five:.1%}—far below the 2022 peak.",
            "Account-export coverage ends during 2023 and the record becomes API-only. Artist shares remain useful; raw volume before and after that boundary is not treated as directly comparable.",
        )

    divergence = _jensen_shannon(yearly_artists[2024], yearly_artists[2025])
    overlap = _top_overlap(yearly_artists[2024], yearly_artists[2025])
    shift = (
        f"The 2024→2025 artist-distribution distance is {divergence:.3f} on a 0–1 Jensen–Shannon scale"
        if divergence is not None
        else "The 2025 mix changes sharply from the prior year"
    )
    overlap_text = (
        f"; only {overlap} of the top 10 carry over" if overlap is not None else ""
    )
    return (
        f"{shift}{overlap_text}. The top five now hold {top_five:.1%}, while {top_name} leads at {top_share:.1%}.",
        "The final period is open-ended. Its latest year is partial, so the page describes the record through its last captured event rather than declaring a finished era.",
    )


def _source_profile(summary: Json) -> str:
    sources = [
        source
        for source in summary["sources"]
        if source["name"] != "Export + API overlap" or len(summary["sources"]) == 1
    ]
    if len(sources) == 1:
        return sources[0]["name"]
    return " + ".join(source["name"] for source in sources)


def _artist_bars(summary: Json, limit: int = 6) -> str:
    artists = summary["top_artists"][:limit]
    if not artists:
        return '<p class="empty-inline">No named artists are available for this period.</p>'
    scale = max(0.25, max(artist["share"] for artist in artists))
    bars = []
    for artist in artists:
        width = min(100, (artist["share"] / scale) * 100)
        bars.append(
            f"""
            <li class="artist-bar">
              <div class="bar-label"><span>{escape(artist["name"])}</span><strong>{artist["share"]:.1%}</strong></div>
              <div class="bar-track" aria-hidden="true"><span style="width:{width:.2f}%"></span></div>
              <small>{artist["plays"]:,} captured plays</small>
            </li>
            """
        )
    return f"""
    <div class="chart-head">
      <div>
        <h3>Top artists in captured events</h3>
        <p>Share of all captured plays in this era · zero-based scale to {scale:.0%}</p>
      </div>
    </div>
    <ol class="artist-bars">{"".join(bars)}</ol>
    """


def _monthly_strip(summary: Json) -> str:
    months = summary["months"]
    if not months:
        return '<p class="empty-inline">No monthly observations are available.</p>'
    maximum = max(month["events"] for month in months) or 1
    bars = []
    for month in months:
        height = max(4, round((month["events"] / maximum) * 76))
        label = (
            f"{month['month']}: {month['events']:,} captured plays "
            f"across {month['active_days']:,} active days"
        )
        bars.append(
            f'<span class="month-bar" style="height:{height}px" role="img" tabindex="0" aria-label="{escape(label)}" title="{escape(label)}"></span>'
        )
    return f"""
    <div class="chart-head compact">
      <div>
        <h3>Monthly capture rhythm</h3>
        <p>Height is normalized within this era; exact values are available on focus or hover.</p>
      </div>
    </div>
    <div class="month-strip" style="--months:{len(months)}">{"".join(bars)}</div>
    <div class="month-axis"><span>{escape(months[0]["month"])}</span><span>{escape(months[-1]["month"])}</span></div>
    """


def _era_chapter(summary: Json, index: int) -> str:
    return f"""
    <article class="era-chapter" id="era-{escape(summary["id"])}">
      <div class="era-copy">
        <p class="era-number">Era {index:02d} · {escape(summary["label"])}</p>
        <h2>{escape(summary["title"])}</h2>
        <p class="era-deck">{escape(summary["deck"])}</p>
        <p>{escape(summary["interpretation"])}</p>
        <aside class="boundary-note">
          <span>Why the line is here</span>
          <p>{escape(summary["boundary_note"])}</p>
        </aside>
        <dl class="era-facts">
          <div><dt>Top-five share</dt><dd>{summary["top_five_share"]:.1%}</dd></div>
          <div><dt>Artists observed</dt><dd>{summary["unique_artists"]:,}</dd></div>
          <div><dt>Source regime</dt><dd>{escape(_source_profile(summary))}</dd></div>
        </dl>
      </div>
      <div class="era-charts">
        <section class="chart-card">{_artist_bars(summary)}</section>
        <section class="chart-card rhythm-card">{_monthly_strip(summary)}</section>
      </div>
    </article>
    """


def _deep_dive_cards() -> str:
    return "".join(
        f"""
        <a href="{escape(href)}" class="deep-card">
          <span>{index:02d}</span>
          <strong>{escape(title)}</strong>
          <small>{escape(detail)}</small>
        </a>
        """
        for index, (href, title, detail) in enumerate(DEEP_DIVES, start=1)
    )


def _fallback_era_table(summaries: list[Json]) -> str:
    rows = "".join(
        f"""
        <tr>
          <th scope="row">{escape(summary["label"])}</th>
          <td>{escape(summary["title"])}</td>
          <td>{summary["top_five_share"]:.1%}</td>
          <td>{summary["unique_artists"]:,}</td>
          <td>{escape(_source_profile(summary))}</td>
        </tr>
        """
        for summary in summaries
    )
    return f"""
    <div class="table-wrap">
      <table>
        <thead><tr><th>Period</th><th>Reading</th><th>Top-five share</th><th>Artists</th><th>Source</th></tr></thead>
        <tbody>{rows}</tbody>
      </table>
    </div>
    """


def _safe_json(value: Any) -> str:
    return (
        json.dumps(value, ensure_ascii=False, separators=(",", ":"))
        .replace("<", "\\u003c")
        .replace(">", "\\u003e")
        .replace("&", "\\u0026")
    )


def _empty_page() -> str:
    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Listening Atlas · No data</title>
  <link rel="icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 64 64'%3E%3Crect width='64' height='64' fill='%23181713'/%3E%3Ctext x='32' y='43' text-anchor='middle' font-size='38' fill='%23f1ecdf'%3EA%3C/text%3E%3C/svg%3E">
  <style>{_css()}</style>
</head>
<body>
  <a class="skip-link" href="#content">Skip to content</a>
  <main id="content" class="empty-page">
    <p class="overline">Listening Atlas</p>
    <h1>No listening events were available.</h1>
    <p role="status">The artifact could not calculate eras because the canonical event file was empty. Rebuild after the source data is restored.</p>
    <a class="text-link" href="provenance.html">Inspect data provenance</a>
  </main>
</body>
</html>
"""


def render_listening_atlas_page(context: Json) -> str:
    summaries = build_era_summaries(context)
    if not summaries:
        return _empty_page()

    events = context["events"]
    earliest = min(parse_dt(event["played_at"]) for event in events)
    latest = max(parse_dt(event["played_at"]) for event in events)
    era_options = "".join(
        f'<option value="{escape(summary["id"])}">{escape(summary["label"])} · {escape(summary["title"])}</option>'
        for summary in summaries
    )
    rail = "".join(
        f"""
        <li>
          <a href="#era-{escape(summary["id"])}">
            <span>{index:02d}</span><strong>{escape(summary["label"])}</strong><small>{escape(summary["title"])}</small>
          </a>
        </li>
        """
        for index, summary in enumerate(summaries, start=1)
    )
    chapters = "".join(
        _era_chapter(summary, index) for index, summary in enumerate(summaries, start=1)
    )
    first = summaries[0]
    payload = [
        {
            key: summary[key]
            for key in (
                "id",
                "label",
                "title",
                "deck",
                "events",
                "active_days",
                "unique_artists",
                "top_five_share",
                "top_artists",
                "months",
                "sources",
                "start",
                "end",
                "interpretation",
            )
        }
        | {"source_profile": _source_profile(summary)}
        for summary in summaries
    ]
    raw_source_labels = {event.get("source_label") for event in events}
    source_regimes = int(bool(raw_source_labels & {"export", "export+api"})) + int(
        bool(raw_source_labels & {"api", "export+api"})
    )

    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="description" content="A source-grounded guided atlas of five artist eras in one Spotify listening record.">
  <title>Listening Atlas · Five eras in one listening record</title>
  <link rel="icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 64 64'%3E%3Crect width='64' height='64' fill='%23181713'/%3E%3Ctext x='32' y='43' text-anchor='middle' font-size='38' fill='%23f1ecdf'%3EA%3C/text%3E%3C/svg%3E">
  <script>document.documentElement.classList.add("js");</script>
  <style>{_css()}</style>
</head>
<body>
  <a class="skip-link" href="#content">Skip to content</a>
  <header class="masthead">
    <nav class="utility-nav" aria-label="Site">
      <a href="index.html">Spotify Analytics</a>
      <span aria-hidden="true">/</span>
      <a href="provenance.html">Provenance</a>
    </nav>
    <div class="hero-grid">
      <div class="hero-copy">
        <p class="overline">Guided Listening Atlas · Edition 01</p>
        <h1>Five eras in one listening record.</h1>
        <p class="hero-deck">Not a biography. Not a mood detector. A careful reading of which artists held attention, when the field widened, and where the record itself becomes less certain.</p>
        <div class="mode-switch" role="tablist" aria-label="Atlas mode">
          <button type="button" role="tab" aria-selected="true" aria-controls="guided-mode" data-mode="guided">Guided reading</button>
          <button type="button" role="tab" aria-selected="false" aria-controls="explore-mode" data-mode="explore">Explore the eras</button>
        </div>
      </div>
      <aside class="edition-note" aria-label="Archive coverage">
        <span class="edition-mark" aria-hidden="true">A</span>
        <dl>
          <div><dt>Captured plays</dt><dd>{len(events):,}</dd></div>
          <div><dt>Coverage</dt><dd>{earliest.strftime("%b %Y")}–{latest.strftime("%b %Y")}</dd></div>
          <div><dt>Source regimes</dt><dd>{source_regimes}</dd></div>
          <div><dt>Time basis</dt><dd>UTC</dd></div>
        </dl>
      </aside>
    </div>
    <ol class="era-rail" aria-label="Five listening eras">{rail}</ol>
  </header>

  <main id="content">
    <section class="method-banner" aria-labelledby="method-title">
      <div>
        <p class="overline">How to read this</p>
        <h2 id="method-title">Shares reveal taste structure. Counts reveal only what was captured.</h2>
      </div>
      <p>Eras are editorial periods chosen from annual top-five concentration, top-ten artist carryover, and artist-distribution change. The source switches from account-export history to API-only capture during 2023, so the atlas does not interpret lower later counts as less listening. The final era is partial.</p>
    </section>

    <section id="guided-mode" class="mode-panel" role="tabpanel" aria-label="Guided reading">
      {chapters}
      <section class="deep-dives" aria-labelledby="deep-title">
        <p class="overline">Continue exploring</p>
        <h2 id="deep-title">Nine views, one archive</h2>
        <p>Each study keeps its own definition and caveat. Use them as evidence, not personality tests.</p>
        <div class="deep-grid">{_deep_dive_cards()}</div>
      </section>
    </section>

    <section id="explore-mode" class="mode-panel explorer" role="tabpanel" aria-label="Era explorer">
      <header class="explore-head">
        <div>
          <p class="overline">Exploratory mode</p>
          <h2>Inspect an era without leaving the page.</h2>
          <p>Choose a period to compare artist share, monthly capture, active days, and source mix.</p>
        </div>
        <label for="era-select">Era
          <select id="era-select">{era_options}</select>
        </label>
      </header>
      <p id="explorer-status" class="status" role="status" hidden></p>
      <div class="explore-layout">
        <section class="explore-summary" aria-live="polite">
          <p id="explore-label" class="era-number">{escape(first["label"])}</p>
          <h3 id="explore-title">{escape(first["title"])}</h3>
          <p id="explore-deck">{escape(first["interpretation"])}</p>
          <dl class="era-facts explore-facts">
            <div><dt>Captured plays</dt><dd id="explore-events">{first["events"]:,}</dd></div>
            <div><dt>Active days</dt><dd id="explore-days">{first["active_days"]:,}</dd></div>
            <div><dt>Top-five share</dt><dd id="explore-share">{first["top_five_share"]:.1%}</dd></div>
            <div><dt>Artists observed</dt><dd id="explore-artists">{first["unique_artists"]:,}</dd></div>
          </dl>
          <p class="source-line"><span>Source</span> <strong id="explore-source">{escape(_source_profile(first))}</strong></p>
        </section>
        <section class="chart-card explore-chart" aria-labelledby="explore-chart-title">
          <div class="chart-head"><div><h3 id="explore-chart-title">Top artists in captured events</h3><p id="explore-chart-note">Share of all captured plays in the selected era.</p></div></div>
          <ol id="explore-bars" class="artist-bars">{_artist_bars(first).split('<ol class="artist-bars">', 1)[-1].rsplit("</ol>", 1)[0]}</ol>
        </section>
      </div>
      <section class="chart-card explore-months" aria-labelledby="explore-month-title">
        <div class="chart-head"><div><h3 id="explore-month-title">Captured plays by month</h3><p>Bars use a zero baseline and a within-era maximum. Exact values remain in the table below.</p></div></div>
        <div id="explore-month-bars" class="explore-month-bars" role="img" aria-label="Monthly captured plays for the selected era"></div>
        <details>
          <summary>Exact month values</summary>
          <div class="table-wrap"><table><thead><tr><th>Month</th><th>Captured plays</th><th>Active days</th></tr></thead><tbody id="explore-month-table"></tbody></table></div>
        </details>
      </section>
      <details class="no-js-only" open>
        <summary>All era definitions</summary>
        {_fallback_era_table(summaries)}
      </details>
    </section>

    <section class="provenance-note" aria-labelledby="provenance-title">
      <p class="overline">Provenance & privacy</p>
      <h2 id="provenance-title">Aggregates in; raw history out.</h2>
      <p>This page is rebuilt from the public canonical JSONL in <a href="https://github.com/chekos/my-spotify-data">my-spotify-data</a>. It ships artist names and aggregate counts only—no tokens, raw export files, exact event rows, track IDs, device details, or inferred life events. Definitions and source coverage are documented on the <a href="provenance.html">provenance page</a>.</p>
      <p class="hash-note">Data window: {earliest.date().isoformat()} through {latest.date().isoformat()} UTC · generated from the latest checked-out canonical source.</p>
    </section>
  </main>

  <footer>
    <span>Listening Atlas</span>
    <p>Built as a source-grounded reading of a changing record. <a href="https://github.com/chekos/my-spotify-analytics/issues/11">Editorial brief and review notes</a>.</p>
  </footer>

  <script type="application/json" id="era-data">{_safe_json(payload)}</script>
  <script>{_javascript()}</script>
</body>
</html>
"""


def _css() -> str:
    return r"""
    :root {
      --paper: #f1ecdf;
      --paper-bright: #faf7ef;
      --ink: #181713;
      --ink-soft: #454137;
      --line: #c9c0ad;
      --line-dark: #8d8576;
      --ember: #bd472d;
      --ember-dark: #82301f;
      --moss: #68745b;
      --moss-open: #d9ddcf;
      --display: "Iowan Old Style", "Palatino Linotype", "Book Antiqua", Palatino, Georgia, serif;
      --body: "Avenir Next", Avenir, "Trebuchet MS", sans-serif;
      --mono: "SFMono-Regular", Consolas, "Liberation Mono", monospace;
      --radius: 3px;
      --shadow: 0 18px 50px rgba(24, 23, 19, 0.10);
    }
    * { box-sizing: border-box; }
    html { scroll-behavior: smooth; background: var(--ink); }
    body {
      margin: 0;
      color: var(--ink);
      background-color: var(--paper);
      background-image: radial-gradient(rgba(24,23,19,.055) .65px, transparent .65px);
      background-size: 6px 6px;
      font-family: var(--body);
      font-size: 16px;
      line-height: 1.65;
      text-rendering: optimizeLegibility;
      -webkit-font-smoothing: antialiased;
    }
    a { color: inherit; text-underline-offset: 3px; }
    a:hover { color: var(--ember-dark); }
    :focus-visible { outline: 3px solid var(--ember); outline-offset: 4px; }
    .skip-link {
      position: fixed; top: 12px; left: 12px; z-index: 20; transform: translateY(-160%);
      padding: 10px 14px; color: var(--paper-bright); background: var(--ink); border-radius: var(--radius);
    }
    .skip-link:focus { transform: translateY(0); }
    .masthead { color: var(--paper-bright); background: var(--ink); padding: 22px max(24px, calc((100vw - 1240px) / 2)); overflow: hidden; }
    .utility-nav { display: flex; align-items: center; gap: 10px; color: #d6cfbf; font-family: var(--mono); font-size: 12px; text-transform: uppercase; }
    .utility-nav a { text-decoration: none; }
    .hero-grid { display: grid; grid-template-columns: minmax(0, 1.5fr) minmax(280px, .55fr); gap: clamp(42px, 8vw, 120px); padding: clamp(70px, 10vw, 130px) 0 74px; align-items: end; }
    .overline, .era-number {
      margin: 0 0 14px; color: var(--ember); font-family: var(--mono); font-size: 12px;
      letter-spacing: .08em; text-transform: uppercase; font-weight: 700;
    }
    .masthead .overline { color: #e98168; }
    h1, h2, h3 { font-family: var(--display); font-weight: 600; letter-spacing: -.025em; text-wrap: balance; }
    h1 { max-width: 900px; margin: 0; font-size: clamp(58px, 9vw, 124px); line-height: .87; }
    h2 { margin: 0; font-size: clamp(40px, 5vw, 72px); line-height: .98; }
    h3 { margin: 0; font-size: clamp(24px, 3vw, 38px); line-height: 1.05; }
    .hero-deck { max-width: 760px; margin: 34px 0 0; color: #d4cdbc; font-family: var(--display); font-size: clamp(20px, 2.2vw, 29px); line-height: 1.35; }
    .edition-note { position: relative; min-height: 310px; border: 1px solid #5b584f; padding: 28px; overflow: hidden; }
    .edition-mark { position: absolute; right: -12px; top: -58px; color: #2f2c25; font-family: var(--display); font-size: 230px; line-height: 1; }
    .edition-note dl { position: relative; margin: 92px 0 0; }
    .edition-note dl div { display: flex; justify-content: space-between; gap: 16px; padding: 10px 0; border-top: 1px solid #5b584f; }
    .edition-note dt { color: #aaa494; font-family: var(--mono); font-size: 11px; text-transform: uppercase; }
    .edition-note dd { margin: 0; text-align: right; font-variant-numeric: tabular-nums; }
    .mode-switch { display: none; gap: 8px; margin-top: 40px; }
    .js .mode-switch { display: flex; }
    .mode-switch button { border: 1px solid #6c675c; padding: 12px 17px; color: #ddd6c5; background: transparent; font: 700 12px/1 var(--mono); letter-spacing: .04em; text-transform: uppercase; cursor: pointer; }
    .mode-switch button[aria-selected="true"] { color: var(--ink); border-color: var(--paper-bright); background: var(--paper-bright); }
    .era-rail { display: grid; grid-template-columns: repeat(5, 1fr); margin: 0; padding: 0 0 16px; list-style: none; border-top: 1px solid #5b584f; }
    .era-rail li { border-right: 1px solid #5b584f; }
    .era-rail li:last-child { border-right: 0; }
    .era-rail a { display: grid; min-height: 118px; padding: 18px; color: #e7dfce; text-decoration: none; }
    .era-rail span { color: #e98168; font-family: var(--mono); font-size: 11px; }
    .era-rail strong { align-self: end; font-family: var(--display); font-size: 20px; }
    .era-rail small { color: #aaa494; font-size: 12px; }
    main { max-width: 1320px; margin: 0 auto; padding: 0 28px 120px; }
    .method-banner { display: grid; grid-template-columns: minmax(0, .9fr) minmax(0, 1.1fr); gap: clamp(40px, 9vw, 130px); padding: 86px 0; border-bottom: 1px solid var(--line-dark); }
    .method-banner h2 { font-size: clamp(34px, 4vw, 57px); }
    .method-banner > p { margin: 24px 0 0; color: var(--ink-soft); font-family: var(--display); font-size: 21px; line-height: 1.5; }
    .era-chapter { display: grid; grid-template-columns: minmax(280px, .72fr) minmax(0, 1.28fr); gap: clamp(38px, 8vw, 110px); padding: 112px 0; border-bottom: 1px solid var(--line-dark); scroll-margin-top: 18px; }
    .era-chapter:nth-child(even) .era-copy { order: 2; }
    .era-chapter:nth-child(even) .era-charts { order: 1; }
    .era-copy { align-self: start; position: sticky; top: 30px; }
    .era-copy h2 { max-width: 620px; }
    .era-deck { margin: 24px 0 0; color: var(--ember-dark); font-family: var(--display); font-size: 23px; line-height: 1.4; }
    .era-copy > p:not(.era-number):not(.era-deck) { color: var(--ink-soft); font-size: 17px; }
    .boundary-note { margin: 32px 0; padding: 22px 0 0 24px; border-top: 1px solid var(--line); border-left: 5px solid var(--moss); }
    .boundary-note span { color: var(--moss); font: 700 11px/1 var(--mono); letter-spacing: .05em; text-transform: uppercase; }
    .boundary-note p { margin: 9px 0 0; color: var(--ink-soft); }
    .era-facts { display: grid; grid-template-columns: repeat(3, 1fr); margin: 28px 0 0; border-top: 1px solid var(--line); }
    .era-facts div { padding: 13px 12px 0 0; }
    .era-facts dt { color: var(--ink-soft); font: 700 10px/1.3 var(--mono); text-transform: uppercase; }
    .era-facts dd { margin: 7px 0 0; font-family: var(--display); font-size: 19px; line-height: 1.2; }
    .era-charts { display: grid; gap: 18px; align-self: start; }
    .chart-card { border: 1px solid var(--line-dark); background: rgba(250,247,239,.68); padding: clamp(22px, 3vw, 38px); box-shadow: var(--shadow); }
    .chart-head { display: flex; justify-content: space-between; gap: 20px; padding-bottom: 22px; border-bottom: 1px solid var(--line); }
    .chart-head.compact { padding-bottom: 14px; }
    .chart-head h3 { font-size: 25px; letter-spacing: -.01em; }
    .chart-head p { margin: 7px 0 0; color: var(--ink-soft); font-size: 12px; }
    .artist-bars { display: grid; gap: 16px; margin: 25px 0 0; padding: 0; list-style: none; }
    .bar-label { display: flex; justify-content: space-between; gap: 18px; align-items: baseline; }
    .bar-label span { overflow-wrap: anywhere; }
    .bar-label strong { color: var(--ember-dark); font-family: var(--mono); font-size: 12px; font-variant-numeric: tabular-nums; }
    .bar-track { height: 9px; margin-top: 6px; background: #ded6c6; }
    .bar-track span { display: block; height: 100%; background: var(--ember); border-right: 2px solid var(--ember-dark); }
    .artist-bar small { color: var(--ink-soft); font-family: var(--mono); font-size: 10px; }
    .rhythm-card { box-shadow: none; }
    .month-strip { display: grid; grid-template-columns: repeat(var(--months), minmax(5px, 1fr)); align-items: end; gap: 3px; min-width: max(100%, calc(var(--months) * 8px)); height: 104px; padding-top: 20px; border-bottom: 1px solid var(--ink); overflow: hidden; }
    .month-bar { display: block; min-width: 4px; background-color: var(--moss); background-image: repeating-linear-gradient(135deg, transparent 0 4px, rgba(250,247,239,.25) 4px 6px); }
    .month-bar:focus-visible { outline-offset: 2px; }
    .month-axis { display: flex; justify-content: space-between; margin-top: 8px; color: var(--ink-soft); font: 10px/1 var(--mono); }
    .deep-dives { padding: 112px 0; }
    .deep-dives > p:not(.overline) { max-width: 650px; color: var(--ink-soft); font-family: var(--display); font-size: 21px; }
    .deep-grid { display: grid; grid-template-columns: repeat(3, 1fr); margin-top: 44px; border-top: 1px solid var(--line-dark); border-left: 1px solid var(--line-dark); }
    .deep-card { display: grid; min-height: 170px; padding: 22px; border-right: 1px solid var(--line-dark); border-bottom: 1px solid var(--line-dark); text-decoration: none; background: rgba(250,247,239,.28); transition: color 180ms ease, background 180ms ease; }
    .deep-card:hover { color: var(--ink); background: var(--paper-bright); }
    .deep-card span { color: var(--ember); font-family: var(--mono); font-size: 11px; }
    .deep-card strong { align-self: end; font-family: var(--display); font-size: 24px; }
    .deep-card small { color: var(--ink-soft); }
    .explorer { padding: 100px 0 40px; }
    .explore-head { display: flex; justify-content: space-between; gap: 50px; align-items: end; padding-bottom: 44px; }
    .explore-head > div { max-width: 760px; }
    .explore-head p:not(.overline) { color: var(--ink-soft); font-family: var(--display); font-size: 20px; }
    .explore-head label { display: grid; min-width: min(100%, 390px); gap: 7px; color: var(--ink-soft); font: 700 11px/1 var(--mono); text-transform: uppercase; }
    select { width: 100%; border: 1px solid var(--ink); border-radius: 0; padding: 14px 42px 14px 14px; color: var(--ink); background: var(--paper-bright); font: 600 15px/1.3 var(--body); }
    .status { border-left: 5px solid var(--ember); padding: 15px 20px; background: #f4dfd8; }
    .explore-layout { display: grid; grid-template-columns: minmax(280px, .7fr) minmax(0, 1.3fr); gap: 20px; }
    .explore-summary { border: 1px solid var(--ink); padding: clamp(26px, 4vw, 48px); color: var(--paper-bright); background: var(--ink); }
    .explore-summary h3 { font-size: 44px; }
    .explore-summary > p:not(.era-number):not(.source-line) { color: #cfc7b6; }
    .explore-summary .era-facts { grid-template-columns: repeat(2, 1fr); border-color: #5b584f; }
    .explore-summary .era-facts dt { color: #aaa494; }
    .explore-summary .source-line { margin-top: 30px; padding-top: 14px; border-top: 1px solid #5b584f; }
    .source-line span { color: #aaa494; font: 700 10px/1 var(--mono); text-transform: uppercase; }
    .source-line strong { display: block; margin-top: 5px; font-family: var(--display); font-size: 20px; }
    .explore-months { margin-top: 20px; box-shadow: none; }
    .explore-month-bars { display: grid; grid-auto-flow: column; grid-auto-columns: minmax(18px, 1fr); align-items: end; gap: 4px; min-height: 210px; margin: 22px 0 12px; padding: 20px 4px 0; border-bottom: 1px solid var(--ink); overflow-x: auto; }
    .explore-month { min-width: 16px; background: var(--moss); border: 0; border-top: 3px solid #46503d; cursor: help; }
    details { margin-top: 18px; }
    summary { cursor: pointer; font-weight: 700; }
    .table-wrap { width: 100%; overflow-x: auto; margin-top: 12px; }
    table { width: 100%; border-collapse: collapse; font-size: 13px; }
    th, td { padding: 11px 12px; border-bottom: 1px solid var(--line); text-align: left; }
    thead th { color: var(--ink-soft); font: 700 10px/1 var(--mono); text-transform: uppercase; }
    tbody td:nth-child(n+2) { font-family: var(--mono); font-variant-numeric: tabular-nums; }
    .js .no-js-only { display: none; }
    .provenance-note { max-width: 930px; margin: 100px 0 0 auto; padding: 50px; border: 1px solid var(--line-dark); background: var(--paper-bright); }
    .provenance-note h2 { font-size: 50px; }
    .provenance-note p { color: var(--ink-soft); }
    .hash-note { padding-top: 18px; border-top: 1px solid var(--line); font: 11px/1.6 var(--mono); }
    footer { display: flex; justify-content: space-between; gap: 30px; padding: 42px max(24px, calc((100vw - 1240px) / 2)); color: #cfc7b6; background: var(--ink); }
    footer span { color: var(--paper-bright); font-family: var(--display); font-size: 24px; }
    footer p { max-width: 620px; margin: 0; text-align: right; }
    .empty-page { min-height: 100vh; display: grid; align-content: center; max-width: 760px; }
    .empty-page h1 { color: var(--ink); font-size: clamp(48px, 8vw, 90px); }
    .text-link { margin-top: 18px; font-weight: 700; }
    .empty-inline { color: var(--ink-soft); }
    @media (max-width: 900px) {
      .masthead { padding-inline: 20px; }
      .hero-grid, .method-banner, .era-chapter, .explore-layout { grid-template-columns: 1fr; }
      .hero-grid { padding: 70px 0 55px; gap: 40px; }
      .edition-note { min-height: 230px; }
      .edition-note dl { margin-top: 45px; }
      .era-rail { grid-template-columns: 1fr; border-bottom: 1px solid #5b584f; }
      .era-rail li { border-right: 0; border-bottom: 1px solid #5b584f; }
      .era-rail li:last-child { border-bottom: 0; }
      .era-rail a { grid-template-columns: 34px 100px 1fr; min-height: 0; align-items: center; gap: 8px; }
      main { padding-inline: 18px; }
      .method-banner { gap: 20px; padding: 70px 0; }
      .era-chapter { gap: 46px; padding: 82px 0; }
      .era-chapter:nth-child(even) .era-copy, .era-chapter:nth-child(even) .era-charts { order: initial; }
      .era-copy { position: static; }
      .deep-grid { grid-template-columns: repeat(2, 1fr); }
      .explore-head { display: grid; }
      .provenance-note { margin-top: 70px; padding: 28px; }
      footer { display: grid; }
      footer p { text-align: left; }
    }
    @media (max-width: 560px) {
      body { font-size: 15px; }
      h1 { font-size: 56px; }
      .hero-deck { font-size: 20px; }
      .mode-switch { flex-direction: column; }
      .mode-switch button { width: 100%; }
      .era-rail a { grid-template-columns: 28px 82px 1fr; padding-inline: 8px; }
      .era-rail strong { font-size: 16px; }
      .era-rail small { font-size: 10px; }
      .era-facts { grid-template-columns: 1fr 1fr; }
      .era-facts div:last-child { grid-column: 1 / -1; }
      .chart-card { padding: 20px 16px; box-shadow: none; }
      .deep-grid { grid-template-columns: 1fr; }
      .deep-card { min-height: 135px; }
      .explore-summary h3 { font-size: 36px; }
      .provenance-note h2 { font-size: 38px; }
    }
    @media (prefers-reduced-motion: reduce) {
      html { scroll-behavior: auto; }
      *, *::before, *::after { animation-duration: .01ms !important; transition-duration: .01ms !important; }
    }
    @media print {
      body { background: white; }
      .masthead { color: black; background: white; }
      .masthead .overline, .utility-nav, .mode-switch { color: black; }
      .era-copy { position: static; }
      .chart-card { box-shadow: none; break-inside: avoid; }
      .era-chapter { break-before: page; }
      .explorer { display: none !important; }
      footer { color: black; background: white; }
    }
    """


def _javascript() -> str:
    return r"""
    (() => {
      const modeButtons = [...document.querySelectorAll("[data-mode]")];
      const guided = document.getElementById("guided-mode");
      const explore = document.getElementById("explore-mode");
      const select = document.getElementById("era-select");
      const status = document.getElementById("explorer-status");
      let eras = [];

      function setMode(mode, focusPanel = false) {
        const showExplore = mode === "explore";
        guided.hidden = showExplore;
        explore.hidden = !showExplore;
        modeButtons.forEach((button) => {
          const selected = button.dataset.mode === mode;
          button.setAttribute("aria-selected", String(selected));
          button.tabIndex = selected ? 0 : -1;
        });
        if (focusPanel) (showExplore ? explore : guided).focus({preventScroll: true});
      }

      function text(id, value) {
        const node = document.getElementById(id);
        if (node) node.textContent = value;
      }

      function renderArtists(era) {
        const list = document.getElementById("explore-bars");
        list.replaceChildren();
        const scale = Math.max(.25, ...era.top_artists.map((artist) => artist.share));
        text("explore-chart-note", `Share of captured plays · zero-based scale to ${Math.round(scale * 100)}%.`);
        era.top_artists.slice(0, 8).forEach((artist) => {
          const item = document.createElement("li");
          item.className = "artist-bar";
          const label = document.createElement("div");
          label.className = "bar-label";
          const name = document.createElement("span");
          name.textContent = artist.name;
          const share = document.createElement("strong");
          share.textContent = `${(artist.share * 100).toFixed(1)}%`;
          label.append(name, share);
          const track = document.createElement("div");
          track.className = "bar-track";
          track.setAttribute("aria-hidden", "true");
          const fill = document.createElement("span");
          fill.style.width = `${Math.min(100, (artist.share / scale) * 100)}%`;
          track.append(fill);
          const detail = document.createElement("small");
          detail.textContent = `${artist.plays.toLocaleString()} captured plays`;
          item.append(label, track, detail);
          list.append(item);
        });
      }

      function renderMonths(era) {
        const chart = document.getElementById("explore-month-bars");
        const table = document.getElementById("explore-month-table");
        chart.replaceChildren();
        table.replaceChildren();
        const maximum = Math.max(1, ...era.months.map((month) => month.events));
        era.months.forEach((month) => {
          const bar = document.createElement("span");
          bar.className = "explore-month";
          bar.style.height = `${Math.max(4, (month.events / maximum) * 170)}px`;
          const label = `${month.month}: ${month.events.toLocaleString()} captured plays across ${month.active_days.toLocaleString()} active days`;
          bar.title = label;
          bar.setAttribute("aria-label", label);
          bar.setAttribute("role", "img");
          bar.tabIndex = 0;
          chart.append(bar);

          const row = document.createElement("tr");
          [month.month, month.events.toLocaleString(), month.active_days.toLocaleString()].forEach((value) => {
            const cell = document.createElement("td");
            cell.textContent = value;
            row.append(cell);
          });
          table.append(row);
        });
        chart.setAttribute("aria-label", `Captured plays by month for ${era.label}. Maximum ${maximum.toLocaleString()} in one month.`);
      }

      function renderEra(id) {
        const era = eras.find((candidate) => candidate.id === id);
        if (!era) throw new Error("The selected era is not available.");
        text("explore-label", era.label);
        text("explore-title", era.title);
        text("explore-deck", era.interpretation);
        text("explore-events", era.events.toLocaleString());
        text("explore-days", era.active_days.toLocaleString());
        text("explore-share", `${(era.top_five_share * 100).toFixed(1)}%`);
        text("explore-artists", era.unique_artists.toLocaleString());
        text("explore-source", era.source_profile);
        renderArtists(era);
        renderMonths(era);
        status.hidden = true;
      }

      try {
        eras = JSON.parse(document.getElementById("era-data").textContent);
        if (!eras.length) throw new Error("No era summaries were generated.");
        renderEra(eras[0].id);
        setMode(location.hash === "#explore" ? "explore" : "guided");
        modeButtons.forEach((button, index) => {
          button.addEventListener("click", () => {
            const mode = button.dataset.mode;
            setMode(mode);
            history.replaceState(null, "", mode === "explore" ? "#explore" : location.pathname);
          });
          button.addEventListener("keydown", (event) => {
            if (!['ArrowLeft', 'ArrowRight'].includes(event.key)) return;
            event.preventDefault();
            modeButtons[(index + (event.key === 'ArrowRight' ? 1 : -1) + modeButtons.length) % modeButtons.length].focus();
          });
        });
        select.addEventListener("change", () => {
          try { renderEra(select.value); }
          catch (error) { status.textContent = error.message; status.hidden = false; }
        });
      } catch (error) {
        status.textContent = `The explorer could not load: ${error.message}`;
        status.hidden = false;
        setMode("guided");
      }
    })();
    """
