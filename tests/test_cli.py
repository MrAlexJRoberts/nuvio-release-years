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

    def test_new_decade_draws_only_its_own_image(self):
        self.build(2029)
        before = {path: path.stat().st_mtime_ns for path in self.root.glob("images/*")}
        collection, output = self.build(2030)
        self.assertEqual([folder["title"] for folder in collection["folders"]], ["2030s", "2020s", "2010s"])
        self.assertIn("Images drawn: 1", output)
        self.assertEqual({path: path.stat().st_mtime_ns for path in before}, before)
        self.assertTrue((self.root / "images" / "2030s.png").is_file())

    def test_later_years_in_a_decade_change_nothing(self):
        self.build(2027)
        content = (self.root / "nuvio-collections.json").read_bytes()
        _, output = self.build(2029)
        self.assertIn("Images drawn: 0", output)
        self.assertEqual((self.root / "nuvio-collections.json").read_bytes(), content)

    def test_image_urls_follow_the_repository_running_the_workflow(self):
        os.environ["GITHUB_REPOSITORY"] = "someone/fork"
        collection, _ = self.build(2027)
        self.assertEqual(
            collection["folders"][0]["coverImageUrl"],
            "https://raw.githubusercontent.com/someone/fork/main/images/2020s.png",
        )

    def test_new_decade_is_added_when_tmdb_fails(self):
        os.environ["TMDB_API_KEY"] = "key"
        stored = {"2020s": {"film": "Film", "url": "https://image.example/a.jpg"}}
        (self.root / "backdrops.json").write_text(json.dumps(stored), encoding="utf-8")
        with mock.patch.object(
            cli, "add_missing_backdrops", side_effect=WebError("api.themoviedb.org returned HTTP 401")
        ):
            collection, output = self.build(2030)
        self.assertIn("::warning::", output)
        self.assertNotIn("heroBackdropUrl", collection["folders"][0])
        self.assertEqual(collection["folders"][1]["heroBackdropUrl"], "https://image.example/a.jpg")

    def test_sync_without_credentials_does_nothing(self):
        with mock.patch.object(cli, "NuvioAccount") as account, contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(cli.main(["sync"]), 0)
        account.assert_not_called()


if __name__ == "__main__":
    unittest.main()
