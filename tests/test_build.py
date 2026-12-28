import unittest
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

        self.assertEqual(issue["venue_ids"], ["venue-1", "venue-2"])

    @patch("build.requests.get")
    def test_fetch_venue_reads_name_and_map_url(self, get):
        response = get.return_value
        response.json.return_value = {
            "properties": {
                "会場名": {"title": [{"plain_text": "橙"}]},
                "位置情報": {"url": "https://share.google/example"},
            }
        }

        venue = build.fetch_venue("venue-1")

        self.assertEqual(venue, {
            "name": "橙",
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
            "map_url": "https://share.google/example?a=1&b=2",
        }])

        self.assertIn("橙 &lt;Hall &amp; &quot;Cafe&quot;&gt;", markup)
        self.assertIn(
            'href="https://share.google/example?a=1&amp;b=2"',
            markup,
        )
        self.assertIn("Googleマップ", markup)
        self.assertIn("Google Maps", markup)

    def test_build_venue_html_without_venues_is_empty(self):
        self.assertEqual(build.build_venue_html([]), "")


if __name__ == "__main__":
    unittest.main()
