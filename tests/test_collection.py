import json
import unittest
from pathlib import Path

from release_years.collection import build_collection, decades, merge, vote_floor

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


class DecadesTest(unittest.TestCase):
    def test_runs_to_the_current_decade(self):
        self.assertEqual(decades(1960, 2029), [1960, 1970, 1980, 1990, 2000, 2010, 2020])
        self.assertEqual(decades(1960, 2030)[-1], 2030)

    def test_nothing_changes_until_the_decade_does(self):
        self.assertEqual(build(2020), build(2029))

    def test_new_decade_only_adds_a_folder(self):
        before, after = build(2029)["folders"], build(2030)["folders"]
        self.assertEqual(after[0]["title"], "2030s")
        self.assertEqual(after[1:], before)

    def test_order(self):
        self.assertEqual(build()["folders"][0]["title"], "2020s")
        self.assertEqual(build(newest_first=False)["folders"][0]["title"], "1960s")


class FolderTest(unittest.TestCase):
    def test_passes_the_import_checks(self):
        self.assertIsNone(import_error([build()]))

    def test_every_year_falls_in_exactly_one_folder(self):
        ranges = {
            (source["filters"]["releaseDateGte"], source["filters"]["releaseDateLte"])
            for folder in build()["folders"]
            for source in folder["sources"]
        }
        self.assertEqual(len(ranges), 7)
        for year in range(1960, 2030):
            for day in (f"{year}-01-01", f"{year}-12-31"):
                self.assertEqual(sum(start <= day <= end for start, end in ranges), 1, day)

    def test_rows_use_the_range_of_their_own_folder(self):
        for folder in build()["folders"]:
            start = int(folder["title"][:4])
            for source in folder["sources"]:
                self.assertEqual(source["filters"]["releaseDateGte"], f"{start}-01-01")
                self.assertEqual(source["filters"]["releaseDateLte"], f"{start + 9}-12-31")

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
            self.assertEqual(folder["tileShape"], "LANDSCAPE")
            self.assertEqual(folder["coverImageUrl"], f"{BASE_URL}/images/{folder['title']}.png")

    def test_backdrop_is_only_set_when_there_is_one(self):
        folders = {
            folder["title"]: folder for folder in build(backdrops={"1990s": "https://image.example/a.jpg"})["folders"]
        }
        self.assertEqual(folders["1990s"]["heroBackdropUrl"], "https://image.example/a.jpg")
        self.assertNotIn("heroBackdropUrl", folders["1980s"])

    def test_vote_floor_by_age(self):
        self.assertEqual([vote_floor(300, decade) for decade in (1960, 1970, 1980, 2020)], [100, 100, 300, 300])


class MergeTest(unittest.TestCase):
    def test_returns_none_when_not_imported(self):
        self.assertIsNone(merge([], build()))
        self.assertIsNone(merge([{"id": "other", "folders": []}], build()))

    def test_keeps_everything_set_in_the_app_and_drops_the_old_year_folders(self):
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
            "folders": [{"id": "release-year-2026"}, {"id": "release-decade-2020"}, extra],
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


if __name__ == "__main__":
    unittest.main()
