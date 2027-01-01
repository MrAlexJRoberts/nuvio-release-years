import unittest
from unittest import mock
from urllib.parse import parse_qs, urlparse

from release_years.tmdb import Tmdb, add_missing_backdrops
from release_years.web import WebError
from tests.fake_server import FakeServer


def image(path, language=None, width=3840, average=5.0, count=1):
    return {"file_path": path, "iso_639_1": language, "width": width, "vote_average": average, "vote_count": count}


IMAGES = {
    1: [image("/titled.jpg", "en", average=9.0), image("/small.jpg", width=1280, average=9.0)],
    2: [image("/good.jpg", average=5.2), image("/best.jpg", average=5.6), image("/titled.jpg", "en", average=9.0)],
}


def respond(method, path, headers, body):
    url = urlparse(path)
    if parse_qs(url.query).get("api_key") != ["v3key"] and headers.get("Authorization") != "Bearer eyJtoken":
        return 401, {"status_message": "Invalid API key"}
    if url.path == "/discover/movie":
        return 200, {"results": [{"id": 1, "title": "First"}, {"id": 2, "title": "Second"}]}
    return 200, {"backdrops": IMAGES[int(url.path.split("/")[2])]}


class TmdbTest(unittest.TestCase):
    def setUp(self):
        self.server = FakeServer(respond)
        self.server.__enter__()
        self.addCleanup(self.server.__exit__)
        patcher = mock.patch("release_years.tmdb.API_URL", self.server.url)
        patcher.start()
        self.addCleanup(patcher.stop)

    def discover_queries(self):
        return [parse_qs(urlparse(path).query) for _, path, _ in self.server.requests if path.startswith("/discover")]

    def test_picks_the_best_textless_backdrop(self):
        for key in ("v3key", "eyJtoken"):
            self.assertEqual(
                Tmdb(key).pick_backdrop(1990),
                {"film": "Second", "url": "https://image.tmdb.org/t/p/w1280/best.jpg"},
            )

    def test_token_stays_out_of_the_query(self):
        Tmdb("eyJtoken").pick_backdrop(1990)
        self.assertFalse([path for _, path, _ in self.server.requests if "eyJtoken" in path])

    def test_asks_for_the_decade(self):
        Tmdb("v3key").pick_backdrop(1990)
        (query,) = self.discover_queries()
        self.assertEqual(query["primary_release_date.gte"], ["1990-01-01"])
        self.assertEqual(query["primary_release_date.lte"], ["1999-12-31"])

    def test_keeps_stored_choices_and_drops_labels_no_longer_used(self):
        stored = {"1990s": {"film": "Kept", "url": "kept"}, "1999": {"film": "Old", "url": "old"}}
        backdrops = add_missing_backdrops(Tmdb("v3key"), stored, [1980, 1990])
        self.assertEqual(
            {text: entry["film"] for text, entry in backdrops.items()}, {"1980s": "Second", "1990s": "Kept"}
        )
        self.assertEqual(len(self.discover_queries()), 1)

    def test_error_does_not_show_the_key(self):
        with self.assertRaises(WebError) as caught:
            Tmdb("private").pick_backdrop(1990)
        self.assertNotIn("private", str(caught.exception))


if __name__ == "__main__":
    unittest.main()
