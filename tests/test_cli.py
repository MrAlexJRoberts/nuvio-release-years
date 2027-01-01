import contextlib
import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from release_years import __main__ as cli
from release_years.web import WebError

ROOT = Path(__file__).resolve().parent.parent


class BuildTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        config = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
        config["first_decade"] = 2010
        (self.root / "config.json").write_text(json.dumps(config), encoding="utf-8")
        environment = mock.patch.dict(os.environ)
        environment.start()
        self.addCleanup(environment.stop)
        for name in ("GITHUB_REPOSITORY", "TMDB_API_KEY", "NUVIO_EMAIL", "NUVIO_PASSWORD"):
            os.environ.pop(name, None)

    def build(self, year):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            cli.build(self.root, year)
        return json.loads((self.root / "nuvio-collections.json").read_text(encoding="utf-8"))[0], output.getvalue()

    def titles(self, year):
        collection, output = self.build(year)
        return [folder["title"] for folder in collection["folders"]], output

    def test_new_year_draws_only_its_own_image(self):
        self.build(2027)
        before = {path: path.stat().st_mtime_ns for path in self.root.glob("images/*")}
        folders, output = self.titles(2028)
        self.assertEqual(folders[:2], ["2028", "2027"])
        self.assertIn("Images drawn: 1", output)
        self.assertEqual({path: path.stat().st_mtime_ns for path in before}, before)
        self.assertTrue((self.root / "images" / "2028.png").is_file())

    def test_new_decade(self):
        self.build(2029)
        folders, output = self.titles(2030)
        self.assertEqual(folders, ["2030", "2020s", "2010s"])
        self.assertIn("Images drawn: 2", output)

    def test_second_run_changes_nothing(self):
        self.build(2027)
        content = (self.root / "nuvio-collections.json").read_bytes()
        _, output = self.build(2027)
        self.assertIn("Images drawn: 0", output)
        self.assertEqual((self.root / "nuvio-collections.json").read_bytes(), content)

    def test_image_urls_follow_the_repository_running_the_workflow(self):
        os.environ["GITHUB_REPOSITORY"] = "someone/fork"
        collection, _ = self.build(2027)
        self.assertEqual(
            collection["folders"][0]["coverImageUrl"],
            "https://raw.githubusercontent.com/someone/fork/main/images/2027.png",
        )

    def test_found_backdrops_end_up_in_the_collection(self):
        os.environ["TMDB_API_KEY"] = "key"
        entry = {"film": "Film", "url": "https://image.example/a.jpg"}
        with (
            mock.patch.object(cli.Tmdb, "find_backdrop", return_value=entry),
            contextlib.redirect_stdout(io.StringIO()) as output,
        ):
            cli.find_backdrops(self.root, 2027)
        self.assertIn("2027: Film (new)", output.getvalue())
        collection, _ = self.build(2027)
        self.assertEqual({folder["heroBackdropUrl"] for folder in collection["folders"]}, {entry["url"]})

    def test_backdrops_are_left_alone_without_a_key_or_when_tmdb_fails(self):
        stored = json.dumps({"2010s": {"film": "Film", "url": "https://image.example/a.jpg"}})
        (self.root / "backdrops.json").write_text(stored, encoding="utf-8")
        with (
            mock.patch.object(cli, "ROOT", self.root),
            mock.patch.object(cli.Tmdb, "find_backdrop", side_effect=WebError("TMDB returned HTTP 401")),
            contextlib.redirect_stdout(io.StringIO()),
            contextlib.redirect_stderr(io.StringIO()),
        ):
            self.assertEqual(cli.main(["backdrops"]), 0)
            os.environ["TMDB_API_KEY"] = "key"
            self.assertEqual(cli.main(["backdrops"]), 1)
        self.assertEqual((self.root / "backdrops.json").read_text(encoding="utf-8"), stored)

    def test_sync_without_credentials_does_nothing(self):
        with mock.patch.object(cli, "NuvioAccount") as account, contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(cli.main(["sync"]), 0)
        account.assert_not_called()


if __name__ == "__main__":
    unittest.main()
