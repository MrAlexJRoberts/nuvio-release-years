import io
import unittest
from unittest import mock
from urllib.parse import parse_qs, urlparse

from PIL import Image

from release_years.collection import Period, periods
from release_years.tmdb import Tmdb, brightness, update_backdrops
from release_years.web import WebError
from tests.fake_server import FakeServer

NINETIES = Period(1990, 1999)


def image(path, language=None, width=3840, average=5.0, count=1):
    return {"file_path": path, "iso_639_1": language, "width": width, "vote_average": average, "vote_count": count}


def picture(shade, corner=None):
    canvas = Image.new("L", (300, 169), shade)
    if corner is not None:
        canvas.paste(corner, (0, 84, 150, 169))
    content = io.BytesIO()
    canvas.save(content, "JPEG")
    return content.getvalue()


# In the order of their votes, as TMDB returns them.
FILMS = [
    {"id": 1, "title": "Most voted", "vote_average": 7.0},
    {"id": 2, "title": "Best rated, nothing suitable", "vote_average": 9.0},
    {"id": 3, "title": "Second best rated", "vote_average": 8.5},
]
IMAGES = {
    1: [image("/first.jpg")],
    2: [image("/titled.jpg", "en", average=9.0), image("/small.jpg", width=1280), image("/white.jpg")],
    3: [image("/fair.jpg", average=5.2), image("/white.jpg", average=5.9), image("/best.jpg", average=5.6)],
}
PICTURES = {"/white.jpg": picture(240), "/best.jpg": picture(60), "/fair.jpg": picture(60), "/first.jpg": picture(60)}


def respond(method, path, headers, body):
    url = urlparse(path)
    if url.path.startswith("/w300/"):
        return 200, PICTURES[url.path.removeprefix("/w300")]
    if parse_qs(url.query).get("api_key") != ["v3key"] and headers.get("Authorization") != "Bearer eyJtoken":
        return 401, {"status_message": "Invalid API key"}
    if url.path == "/discover/movie":
        return 200, {"results": FILMS}
    return 200, {"backdrops": IMAGES[int(url.path.split("/")[2])]}


class TmdbTest(unittest.TestCase):
    def setUp(self):
        self.server = FakeServer(respond)
        self.server.__enter__()
        self.addCleanup(self.server.__exit__)
        for name in ("API_URL", "IMAGE_URL"):
            patcher = mock.patch(f"release_years.tmdb.{name}", self.server.url)
            patcher.start()
            self.addCleanup(patcher.stop)

    def discover_queries(self):
        return [parse_qs(urlparse(path).query) for _, path, _ in self.server.requests if path.startswith("/discover")]

    def test_picks_the_best_rated_film_with_a_suitable_picture(self):
        for key in ("v3key", "eyJtoken"):
            self.assertEqual(
                Tmdb(key).find_backdrop(NINETIES, 2027),
                {"film": "Second best rated", "url": f"{self.server.url}/w1280/best.jpg"},
            )

    def test_current_year_goes_by_popularity(self):
        found = Tmdb("v3key").find_backdrop(Period(2027, 2027), 2027)
        self.assertEqual(found["film"], "Most voted")
        self.assertEqual(self.discover_queries()[0]["sort_by"], ["popularity.desc"])

    def test_asks_for_the_dates_of_the_period(self):
        Tmdb("v3key").find_backdrop(NINETIES, 2027)
        (query,) = self.discover_queries()
        self.assertEqual(query["sort_by"], ["vote_count.desc"])
        self.assertEqual(query["primary_release_date.gte"], ["1990-01-01"])
        self.assertEqual(query["primary_release_date.lte"], ["1999-12-31"])

    def test_returns_nothing_when_no_picture_is_suitable(self):
        with mock.patch.dict(PICTURES, {path: picture(240) for path in PICTURES}):
            self.assertIsNone(Tmdb("v3key").find_backdrop(NINETIES, 2027))

    def test_finds_missing_and_recent_ones_and_keeps_the_rest(self):
        stored = {label: {"film": "Kept", "url": label} for label in ("2010s", "2020", "2025", "2026", "2027")}
        stored["2026"]["locked"] = True
        found = update_backdrops(Tmdb("v3key"), stored, periods(2000, 2027), 2027)
        kept = {label for label, entry in found.items() if entry["film"] == "Kept"}
        self.assertEqual(kept, {"2010s", "2020", "2025", "2026"})
        self.assertEqual(list(found), [period.label for period in periods(2000, 2027)])

    def test_finished_decade_gets_its_own_and_its_years_are_dropped(self):
        stored = {period.label: {"film": "Kept", "url": period.label} for period in periods(2000, 2029)}
        found = update_backdrops(Tmdb("v3key"), stored, periods(2000, 2030), 2030)
        self.assertEqual(list(found), ["2000s", "2010s", "2020s", "2030"])
        self.assertEqual(found["2020s"]["film"], "Second best rated")

    def test_keeps_the_stored_one_when_nothing_better_turns_up(self):
        stored = {"2027": {"film": "Kept", "url": "kept"}}
        with mock.patch.dict(PICTURES, {path: picture(240) for path in PICTURES}):
            self.assertEqual(update_backdrops(Tmdb("v3key"), stored, [Period(2027, 2027)], 2027), stored)

    def test_secrets_stay_out_of_urls_and_errors(self):
        Tmdb("eyJtoken").find_backdrop(NINETIES, 2027)
        self.assertFalse([path for _, path, _ in self.server.requests if "eyJtoken" in path])
        with self.assertRaises(WebError) as caught:
            Tmdb("private").find_backdrop(NINETIES, 2027)
        self.assertNotIn("private", str(caught.exception))


class BrightnessTest(unittest.TestCase):
    def test_a_bright_corner_counts_even_when_the_rest_is_dark(self):
        self.assertLess(brightness(picture(40)), 60)
        self.assertGreater(brightness(picture(40, corner=250)), 200)


if __name__ == "__main__":
    unittest.main()
