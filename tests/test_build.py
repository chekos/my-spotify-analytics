from __future__ import annotations

import json
import sqlite3
import tempfile
import unittest
from pathlib import Path

from my_spotify_analytics.build import build, load_jsonl
from my_spotify_analytics.listening_atlas import (
    build_era_summaries,
    render_listening_atlas_page,
)


def write_jsonl(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        "".join(json.dumps(row, sort_keys=True) + "\n" for row in rows),
        encoding="utf-8",
    )


class BuildAnalyticsTest(unittest.TestCase):
    def test_build_creates_sqlite_and_static_index(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            data = root / "data"
            write_jsonl(
                data / "listening_events.jsonl",
                [
                    {
                        "played_at": "2024-01-01T00:00:00Z",
                        "track_id": "track-1",
                        "sources": ["my-spotify-data_api_recently_played"],
                    },
                    {
                        "played_at": "2024-01-02T00:00:00Z",
                        "track_id": "track-1",
                        "sources": ["my-esporifai_spotify_account_export"],
                    },
                ],
            )
            write_jsonl(
                data / "track_catalog.jsonl",
                [
                    {
                        "id": "track-1",
                        "name": "Track One",
                        "artist_ids": ["artist-1"],
                        "metadata_status": "complete",
                    }
                ],
            )
            write_jsonl(data / "album_catalog.jsonl", [])
            write_jsonl(
                data / "artist_catalog.jsonl",
                [{"id": "artist-1", "name": "Artist One"}],
            )
            (data / "audit").mkdir()
            (data / "audit" / "canonical_data_audit.json").write_text(
                json.dumps(
                    {
                        "source_ref": "origin/main",
                        "union": {"event_set_hash": "abc123"},
                    }
                )
            )

            summary = build(data, root / "build" / "spotify.db", root / "site")

            self.assertEqual(2, summary["events"])
            self.assertTrue((root / "build" / "spotify.db").exists())
            self.assertTrue((root / "site" / "index.html").exists())
            index_html = (root / "site" / "index.html").read_text()
            self.assertIn("My Spotify Analytics", index_html)
            self.assertIn("--c-paper: #F7F5F1", index_html)
            self.assertIn("Data Provenance", index_html)
            self.assertIn("Coverage", index_html)
            self.assertIn("Listening Atlas", index_html)
            self.assertIn("almanac.html", index_html)
            self.assertEqual(10, len(summary["page_paths"]))
            self.assertTrue((root / "site" / "almanac.html").exists())
            self.assertTrue((root / "site" / "atlas.html").exists())
            atlas_html = (root / "site" / "atlas.html").read_text()
            self.assertIn("Five eras in one listening record", atlas_html)
            self.assertIn('role="tablist"', atlas_html)
            self.assertIn("Aggregates in; raw history out.", atlas_html)
            self.assertIn("artist-eras.html", atlas_html)
            self.assertIn("repetition-map.html", atlas_html)
            self.assertNotIn("track-1", atlas_html)
            self.assertNotIn("fonts.googleapis.com", atlas_html)

            con = sqlite3.connect(root / "build" / "spotify.db")
            self.assertEqual(
                2,
                con.execute(
                    "select plays from top_tracks where id = 'track-1'"
                ).fetchone()[0],
            )

    def test_load_jsonl_skips_blank_lines(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "data.jsonl"
            path.write_text('{"a": 1}\n\n{"a": 2}\n')
            self.assertEqual([{"a": 1}, {"a": 2}], load_jsonl(path))

    def test_era_summary_uses_all_events_as_the_share_denominator(self):
        context = {
            "events": [
                {
                    "played_at": "2018-01-01T12:00:00Z",
                    "track_id": "track-a",
                    "source_label": "export",
                },
                {
                    "played_at": "2018-02-01T12:00:00Z",
                    "track_id": "track-a",
                    "source_label": "export",
                },
                {
                    "played_at": "2019-01-01T12:00:00Z",
                    "track_id": "track-b",
                    "source_label": "export",
                },
            ],
            "tracks": {
                "track-a": {"artist_name": "Artist A"},
                "track-b": {"artist_name": "Artist B"},
            },
        }

        summaries = build_era_summaries(context)

        self.assertEqual(1, len(summaries))
        self.assertEqual(3, summaries[0]["events"])
        self.assertAlmostEqual(2 / 3, summaries[0]["top_artists"][0]["share"])
        self.assertEqual(1.0, summaries[0]["top_five_share"])
        self.assertEqual("Account export", summaries[0]["sources"][0]["name"])

    def test_atlas_has_an_empty_state_and_escapes_embedded_data(self):
        empty_html = render_listening_atlas_page({"events": [], "tracks": {}})
        self.assertIn("No listening events were available", empty_html)
        self.assertIn('role="status"', empty_html)

        hostile_name = "</script><script>alert(1)</script>"
        page_html = render_listening_atlas_page(
            {
                "events": [
                    {
                        "played_at": "2025-01-01T12:00:00Z",
                        "track_id": "safe-track",
                        "source_label": "api",
                    }
                ],
                "tracks": {"safe-track": {"artist_name": hostile_name}},
            }
        )
        self.assertNotIn(hostile_name, page_html)
        self.assertIn("\\u003c/script\\u003e", page_html)


if __name__ == "__main__":
    unittest.main()
