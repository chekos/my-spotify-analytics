# my-spotify-analytics

Static GitHub Pages analytics for the public canonical data in
`chekos/my-spotify-data`.

This repo builds generated artifacts from canonical JSONL source data:

- `build/spotify.db`: local SQLite analytics database.
- `site/index.html`: GitHub Pages dashboard.

Generated files are intentionally ignored. Rebuild them from source instead of
committing them to `main`.

`my-spotify-data` is the source of truth for listening events and catalog
metadata. This repo owns presentation, visualizations, the local SQLite build,
and the GitHub Pages artifact.

## Listening Atlas

`site/atlas.html` is the primary editorial artifact: a guided story and
interactive explorer organized around five evidence-led artist eras. It uses
artist share and turnover for the narrative, while treating monthly event
volume as capture context because the canonical record changes from account
export to API-only coverage during 2023. The methodology, chart contract,
uncertainty, and privacy review live in
[`docs/listening-atlas.md`](docs/listening-atlas.md).

## Local Build

From the grouped workspace layout:

```shell
uv run --python 3.12 python scripts/build_site.py
uv run --python 3.12 python -m unittest discover -s tests -p 'test_*.py'
```

The default data directory is `../my-spotify-data/data`. Override it with:

```shell
uv run --python 3.12 python scripts/build_site.py --data-dir /path/to/my-spotify-data/data
```

Preview the generated site locally:

```shell
uv run --python 3.12 python -m http.server 8765 --directory site
```

## Publish

GitHub Actions builds the SQLite database and uploads `site/` as the Pages
artifact. The workflow checks out `chekos/my-spotify-data` as a sibling repo and
does not commit generated files.

The workflow is scheduled and can also be dispatched manually after a canonical
data rebuild. The live site is:

https://chekos.github.io/my-spotify-analytics/

A push to `main` also runs the Pages workflow and deploys the generated site.
Review-only work that does not have publication approval must therefore stop at
a pull request.
