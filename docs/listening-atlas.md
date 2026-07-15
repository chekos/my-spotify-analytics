# Listening Atlas editorial rationale

The Listening Atlas is a hybrid: a guided visual essay whose chapters are five
artist eras, followed by an era explorer. The almanac rhythm appears inside each
chapter as supporting context rather than the main story.

That form follows the data. Artist share, top-ten carryover, and adjacent-year
distribution change expose durable shifts in the listening record. A pure
Listening Almanac would overemphasize event volume even though the source regime
changes from account-export history to API-only capture during 2023. A standalone
Artist Eras grid would show the shifts but would not explain their evidence or
uncertainty. The guided hybrid can do both.

## Selection evidence — 2026-07-15 snapshot

The selection was made against the canonical `my-spotify-data` main branch at
commit `63d6abf4a`, covering 68,621 captured events from 2018-01-10 through
2026-07-15 UTC with zero tracks missing catalog metadata.

The five editorial periods are:

1. **2018–2019 — A core constellation forms.** Seven of 2018's top ten artists
   remain in the 2019 top ten, while annual top-five share rises from 19.9% to
   39.1%.
2. **2020–2021 — The field widens.** Combined top-five share falls to 21.5%; no
   artist holds more than 5.5% across the period.
3. **2022 — An obsession peak.** The top five account for 42.0% of captured
   plays, and only three of 2021's top ten carry into 2022's top ten.
4. **2023–2024 — Rapid handoffs.** Combined top-five share falls to 22.1%, and
   no artist reaches 6% across the period. This chapter also contains the source
   transition, so it avoids raw-volume claims.
5. **2025–present — An open field, with returns.** The 2024-to-2025 artist-share
   Jensen–Shannon distance is 0.337 on a 0–1 scale, the highest adjacent-year
   value in the snapshot; only three top-ten artists carry over. The 2026 data
   is explicitly partial.

These are editorial definitions, not algorithmically detected life stages. The
page does not infer a cause, mood, location, relationship, or biographical event.

## Definitions and chart contract

- **Captured play:** one canonical listening event, unique on timestamp and
  track ID in the source builder.
- **Artist attribution:** the first artist ID in the canonical track catalog.
- **Top-five share:** captured plays for the five leading artists divided by all
  captured plays in the period, including any event whose artist is unknown.
- **Artist turnover:** overlap between the ten leading artists in adjacent years.
- **Distribution distance:** Jensen–Shannon divergence across all observed
  artist shares. Zero means identical distributions; one means fully separate
  distributions.
- **Active day:** a UTC calendar date with at least one captured event.
- **Monthly capture rhythm:** monthly captured-event counts normalized within a
  single era. It is not used to compare listening volume across source regimes.

The ranked artist bars use a zero baseline and direct percentage labels. Their
default scale is 0–25% across eras, expanding only if a future period exceeds
that range. The monthly strips are explicitly normalized within each era and
pair their visual shape with exact accessible labels. Ember encodes artist
share; moss and a stripe texture encode capture rhythm, so meaning does not
depend on color alone.

## Provenance and uncertainty

The build reads only the canonical JSONL and audit files in the sibling
`my-spotify-data` repository. Account-export events cover the early record;
scheduled API capture contributes from 2022 and becomes the only source during
2023. The API record can be incomplete if more listening occurs between fetches
than the recently-played window retains. Artist-share claims therefore describe
the captured archive, not an exhaustive diary.

All dates are interpreted in UTC because the canonical event rows do not include
a trustworthy listener-local timezone. The artifact avoids claims about time of
day beyond what its separate Midnight Index page labels as UTC.

## Privacy and accessibility review

The generated atlas embeds only aggregate era, artist, source, and monthly
counts. It excludes raw event rows, exact timestamps, track IDs, Spotify URIs,
tokens, device details, raw export files, and unnecessary identifying details.
Artist names are public catalog metadata. Embedded JSON escapes HTML-significant
characters and client rendering uses `textContent`.

The guided story works without JavaScript. JavaScript adds the mode tabs and era
selector with a readable error state. The page includes a skip link, semantic
headings, keyboard-operable tabs, exact-value tables, visible focus states,
direct chart labels, reduced-motion support, print styles, and responsive layouts
for desktop and mobile.
