import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import build


class VenueBuildTests(unittest.TestCase):
    def test_parse_issue_reads_venue_relation(self):
        issue = build.parse_issue({
            "properties": {
                "号": {"title": [{"plain_text": "vol.13"}]},
                "テーマ": {"rich_text": [{"plain_text": "テーマ"}]},
                "開催場所": {
                    "relation": [{"id": "venue-1"}, {"id": "venue-2"}]
                },
            }
        })

        self.assertTrue(issue["venue_property_present"])
        self.assertEqual(issue["venue_ids"], ["venue-1", "venue-2"])

    def test_parse_issue_detects_missing_venue_property(self):
        issue = build.parse_issue({
            "properties": {
                "号": {"title": [{"plain_text": "vol.13"}]},
                "テーマ": {"rich_text": [{"plain_text": "テーマ"}]},
            }
        })

        self.assertFalse(issue["venue_property_present"])
        self.assertEqual(issue["venue_ids"], [])

    def test_get_notion_property_text_reads_select_values(self):
        self.assertEqual(
            build.get_notion_property_text({
                "type": "select",
                "select": {"name": "戸越"},
            }),
            "戸越",
        )
        self.assertEqual(
            build.get_notion_property_text({
                "type": "multi_select",
                "multi_select": [{"name": "戸越"}, {"name": "大崎"}],
            }),
            "戸越, 大崎",
        )

    @patch("build.requests.get")
    def test_fetch_venue_reads_name_and_map_url(self, get):
        response = get.return_value
        response.json.return_value = {
            "properties": {
                "会場名": {"title": [{"plain_text": "橙"}]},
                "最寄り駅": {
                    "type": "rich_text",
                    "rich_text": [{"plain_text": "戸越"}],
                },
                "駅から徒歩": {"type": "number", "number": 6},
                "位置情報": {"url": "https://share.google/example"},
            }
        }

        venue = build.fetch_venue("venue-1")

        self.assertEqual(venue, {
            "name": "橙",
            "station": "戸越",
            "walking_minutes": "6",
            "map_url": "https://share.google/example",
        })
        get.assert_called_once_with(
            "https://api.notion.com/v1/pages/venue-1",
            headers=build.HEADERS,
            timeout=30,
        )
        response.raise_for_status.assert_called_once_with()

    def test_build_venue_html_escapes_data_and_links_maps(self):
        markup = build.build_venue_html([{
            "name": '橙 <Hall & "Cafe">',
            "station": "戸越",
            "walking_minutes": "6",
            "map_url": "https://share.google/example?a=1&b=2",
        }])

        self.assertIn("橙 &lt;Hall &amp; &quot;Cafe&quot;&gt;", markup)
        self.assertIn("場所: 橙 &lt;Hall &amp; &quot;Cafe&quot;&gt;（戸越駅-徒歩6分）", markup)
        self.assertIn("戸越 station, 6 min walk", markup)
        self.assertIn(
            'href="https://share.google/example?a=1&amp;b=2"',
            markup,
        )
        self.assertIn("Googleマップ", markup)
        self.assertIn("Google Maps", markup)

    def test_build_venue_html_without_venues_is_empty(self):
        self.assertEqual(build.build_venue_html([]), "")

    @patch("build.fetch_venue", return_value={
        "name": "橙",
        "station": "戸越",
        "map_url": "https://share.google/example",
    })
    def test_update_index_logs_venue_after_successful_output(self, fetch_venue):
        with TemporaryDirectory() as temp_dir:
            index_file = Path(temp_dir) / "index.html"
            index_file.write_text(
                "<!-- NEXT_EVENT_START -->old<!-- NEXT_EVENT_END -->",
                encoding="utf-8",
            )
            issue = {
                "vol": "vol.13",
                "theme": "テーマ",
                "date": "2027.01.31",
                "venue_ids": ["venue-1"],
            }
            output = StringIO()

            with patch.object(build, "OUT_DIR", Path(temp_dir)):
                with redirect_stdout(output):
                    build.update_index_html([issue])

            self.assertIn("会場情報を出力しました: 橙", output.getvalue())
            self.assertIn("最寄り駅情報: 1/1件", output.getvalue())
            self.assertIn("GoogleマップURL: 1/1件", output.getvalue())
            self.assertIn("https://share.google/example", index_file.read_text(encoding="utf-8"))

    def test_update_index_logs_when_venue_relation_is_empty(self):
        with TemporaryDirectory() as temp_dir:
            index_file = Path(temp_dir) / "index.html"
            index_file.write_text(
                "<!-- NEXT_EVENT_START -->old<!-- NEXT_EVENT_END -->",
                encoding="utf-8",
            )
            issue = {
                "vol": "vol.13",
                "theme": "テーマ",
                "date": "2027.01.31",
                "venue_property_present": True,
                "venue_ids": [],
            }
            output = StringIO()

            with patch.object(build, "OUT_DIR", Path(temp_dir)):
                with redirect_stdout(output):
                    build.update_index_html([issue])

            self.assertIn("開催場所リレーションと、Integrationの会場マスタ共有", output.getvalue())
            self.assertNotIn("会場情報を出力しました", output.getvalue())


if __name__ == "__main__":
    unittest.main()
