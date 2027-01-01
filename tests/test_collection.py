import json
import unittest
from pathlib import Path

from release_years.collection import Period, build_collection, merge, periods, vote_floor

ROOT = Path(__file__).resolve().parent.parent
CONFIG = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
BASE_URL = "https://example.com/repo"


def build(current_year=2027, backdrops=None, **config):
    return build_collection({**CONFIG, **config}, current_year, BASE_URL, backdrops or {})


def import_error(collections):
    """The checks Nuvio for Android TV makes on import, plus the duplicate checks made on mobile."""
    if not isinstance(collections, list) or not collections:
        return "expected a non-empty array"
    if len({collection.get("id") for collection in collections}) != len(collections):
        return "duplicate collection id"
    for collection in collections:
        if (
            not collection.get("id")
            or not isinstance(collection.get("title"), str)
            or not isinstance(collection.get("folders"), list)
        ):
            return "invalid collection"
        if len({folder.get("id") for folder in collection["folders"]}) != len(collection["folders"]):
            return "duplicate folder id"
        for folder in collection["folders"]:
            if (
                not folder.get("id")
                or not isinstance(folder.get("title"), str)
                or not isinstance(folder.get("sources"), list)
            ):
                return f"invalid folder {folder.get('id')}"
            if folder.get("tileShape") not in {"POSTER", "LANDSCAPE", "SQUARE", "poster", "wide", "square"}:
                return f"invalid shape in {folder['id']}"
            for source in folder["sources"]:
                if source.get("provider") != "tmdb" or source.get("tmdbSourceType") != "DISCOVER":
                    return f"invalid source in {folder['id']}"
    return None


def titles(collection):
    return [folder["title"] for folder in collection["folders"]]


class PeriodsTest(unittest.TestCase):
    def test_current_decade_is_split_into_years(self):
        self.assertEqual(
            [period.label for period in periods(1990, 2027)],
            ["1990s", "2000s", "2010s", "2020", "2021", "2022", "2023", "2024", "2025", "2026", "2027"],
        )

    def test_new_year_only_adds_a_folder(self):
        for year in (2027, 2028):
            self.assertEqual(titles(build(year + 1)), [str(year + 1), *titles(build(year))])

    def test_finished_decade_is_gathered_into_one_folder(self):
        self.assertEqual(titles(build(2029))[:4], ["2029", "2028", "2027", "2026"])
        self.assertEqual(titles(build(2030))[:3], ["2030", "2020s", "2010s"])
        self.assertEqual(titles(build(2031))[:3], ["2031", "2030", "2020s"])

    def test_every_day_falls_in_exactly_one_folder(self):
        for current_year in (2027, 2029, 2030, 2040):
            ranges = [period.dates for period in periods(1960, current_year)]
            for year in range(1960, current_year + 1):
                for day in (f"{year}-01-01", f"{year}-12-31"):
                    self.assertEqual(sum(start <= day <= end for start, end in ranges), 1, (current_year, day))

    def test_order(self):
        self.assertEqual(titles(build(newest_first=False)), titles(build())[::-1])


class FolderTest(unittest.TestCase):
    def test_passes_the_import_checks(self):
        for year in (2027, 2029, 2030):
            self.assertIsNone(import_error([build(year)]))

    def test_rows_use_the_dates_of_their_own_folder(self):
        for folder in build()["folders"]:
            first = int(folder["title"][:4])
            last = first + 9 if folder["title"].endswith("s") else first
            for source in folder["sources"]:
                self.assertEqual(source["filters"]["releaseDateGte"], f"{first}-01-01")
                self.assertEqual(source["filters"]["releaseDateLte"], f"{last}-12-31")

    def test_has_the_requested_rows_and_opens_as_rows(self):
        collection = build()
        self.assertEqual(collection["viewMode"], "ROWS")
        for folder in collection["folders"]:
            rows = {source["title"]: (source["mediaType"], source["sortBy"]) for source in folder["sources"]}
            self.assertEqual(rows["Popular Movies"], ("movie", "vote_count.desc"))
            self.assertEqual(rows["Popular Series"], ("tv", "vote_count.desc"))
            self.assertEqual(rows["Trending Movies"], ("movie", "popularity.desc"))
            self.assertEqual(rows["Trending Series"], ("tv", "popularity.desc"))

    def test_rows_are_distinct(self):
        # The apps identify a row by its source settings without the title, so two alike would clash.
        for folder in build()["folders"]:
            keys = [
                json.dumps({key: value for key, value in source.items() if key != "title"}, sort_keys=True)
                for source in folder["sources"]
            ]
            self.assertEqual(len(set(keys)), len(keys))

    def test_tile_settings_that_show_the_glass(self):
        for folder in build()["folders"]:
            self.assertEqual(folder["presentationStyle"], "STUDIO_FRANCHISE")
            self.assertEqual(folder["tileShape"], "SQUARE")
            self.assertEqual(folder["coverImageUrl"], f"{BASE_URL}/images/{folder['title']}.png")

    def test_backdrop_is_only_set_when_there_is_one(self):
        folders = {
            folder["title"]: folder for folder in build(backdrops={"1990s": "https://image.example/a.jpg"})["folders"]
        }
        self.assertEqual(folders["1990s"]["heroBackdropUrl"], "https://image.example/a.jpg")
        self.assertNotIn("heroBackdropUrl", folders["1980s"])

    def test_vote_floor(self):
        floors = [
            vote_floor(1000, period, 2027)
            for period in (Period(1970, 1979), Period(1980, 1989), Period(2026, 2026), Period(2027, 2027))
        ]
        self.assertEqual(floors, [333, 1000, 250, 50])


class MergeTest(unittest.TestCase):
    def test_returns_none_when_not_imported(self):
        self.assertIsNone(merge([], build()))
        self.assertIsNone(merge([{"id": "other", "folders": []}], build()))

    def test_keeps_everything_set_in_the_app_and_drops_folders_no_longer_used(self):
        other = {
            "id": "other",
            "title": "Other",
            "folders": [{"id": "release-decade-1990", "title": "Mine"}],
            "futureField": 1,
        }
        extra = {"id": "my-folder", "title": "Mine", "sources": []}
        mine = {
            "id": "release-years",
            "title": "Renamed",
            "pinToTop": True,
            "futureField": 2,
            "folders": [{"id": "release-year-1999"}, {"id": "release-decade-2020"}, extra],
        }
        last = {"id": "last", "title": "Last", "folders": []}
        merged = merge([other, mine, last], build(2030))
        self.assertEqual([merged[0], merged[2]], [other, last])
        self.assertEqual((merged[1]["title"], merged[1]["pinToTop"], merged[1]["futureField"]), ("Renamed", True, 2))
        self.assertEqual(merged[1]["folders"], build(2030)["folders"] + [extra])

    def test_is_stable(self):
        once = merge([build(2027)], build(2030))
        self.assertEqual(merge(once, build(2030)), once)


class PublishedFileTest(unittest.TestCase):
    def setUp(self):
        self.collections = json.loads((ROOT / "nuvio-collections.json").read_text(encoding="utf-8"))

    def test_passes_the_import_checks(self):
        self.assertIsNone(import_error(self.collections))

    def test_every_repository_image_exists(self):
        for folder in self.collections[0]["folders"]:
            for field in ("coverImageUrl", "titleLogoUrl"):
                path = ROOT / "images" / folder[field].split("/images/")[1]
                self.assertTrue(path.is_file(), path)

    def test_every_stored_backdrop_is_used(self):
        stored = json.loads((ROOT / "backdrops.json").read_text(encoding="utf-8"))
        folders = {folder["title"]: folder for folder in self.collections[0]["folders"]}
        for title, entry in stored.items():
            self.assertTrue(entry["url"].startswith("https://"), title)
            self.assertEqual(folders[title]["heroBackdropUrl"], entry["url"])


if __name__ == "__main__":
    unittest.main()
