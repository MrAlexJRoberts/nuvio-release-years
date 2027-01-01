from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .artwork import render_wordmark
from .collection import build_collection, periods
from .nuvio import API_URL, PUBLISHABLE_KEY, NuvioAccount, NuvioError, update_account
from .tmdb import Tmdb, update_backdrops
from .web import WebError

ROOT = Path(__file__).resolve().parent.parent
COLLECTION_FILE = "nuvio-collections.json"
BACKDROPS_FILE = "backdrops.json"


def read_json(path: Path, default: Any = None) -> Any:
    if default is not None and not path.exists():
        return default
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: Path, value: Any) -> None:
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def image_base_url(config: dict[str, Any]) -> str:
    repository = os.environ.get("GITHUB_REPOSITORY") or config["repository"]
    return f"https://raw.githubusercontent.com/{repository}/{config['branch']}"


def draw_wordmarks(root: Path, labels: list[str], redraw: bool) -> int:
    drawn = 0
    (root / "images").mkdir(exist_ok=True)
    for text in labels:
        path = root / "images" / f"{text}.png"
        if redraw or not path.exists():
            render_wordmark(text).save(path, optimize=True)
            drawn += 1
    return drawn


def find_backdrops(root: Path, current_year: int) -> None:
    key = os.environ.get("TMDB_API_KEY", "").strip()
    if not key:
        print("TMDB_API_KEY is not set, so no film backdrops were looked up.")
        return
    stored = read_json(root / BACKDROPS_FILE, default={})
    wanted = periods(read_json(root / "config.json")["first_decade"], current_year)
    found = update_backdrops(Tmdb(key), stored, wanted, current_year)
    write_json(root / BACKDROPS_FILE, found)
    for text, entry in found.items():
        print(f"{text}: {entry['film']}{'' if entry == stored.get(text) else ' (new)'}")


def build(root: Path, current_year: int, redraw: bool = False) -> None:
    config = read_json(root / "config.json")
    labels = [period.label for period in periods(config["first_decade"], current_year)]
    drawn = draw_wordmarks(root, labels, redraw)
    backdrops = {text: entry["url"] for text, entry in read_json(root / BACKDROPS_FILE, default={}).items()}
    write_json(root / COLLECTION_FILE, [build_collection(config, current_year, image_base_url(config), backdrops)])
    print(f"{len(labels)} folders, {labels[0]} to {labels[-1]}. Images drawn: {drawn}.")


def sync(root: Path, dry_run: bool) -> None:
    email, password = os.environ.get("NUVIO_EMAIL"), os.environ.get("NUVIO_PASSWORD")
    if not email or not password:
        print("NUVIO_EMAIL and NUVIO_PASSWORD are not set, so no Nuvio account was updated.")
        return
    collection = read_json(root / COLLECTION_FILE)[0]
    account = NuvioAccount(
        email, password, os.environ.get("NUVIO_API_URL") or API_URL, os.environ.get("NUVIO_API_KEY") or PUBLISHABLE_KEY
    )
    for profile in (os.environ.get("NUVIO_PROFILES") or "1").split(","):
        print(update_account(account, int(profile), collection, dry_run))


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="release_years")
    commands = parser.add_subparsers(dest="command", required=True)
    backdrops_parser = commands.add_parser("backdrops", help="find film backdrops on TMDB")
    build_parser = commands.add_parser("build", help="draw missing images and write the collection")
    for dated_parser in (backdrops_parser, build_parser):
        dated_parser.add_argument(
            "--year", type=int, default=datetime.now(timezone.utc).year, help="run as if in this year"
        )
    build_parser.add_argument("--redraw", action="store_true", help="draw every image again")
    sync_parser = commands.add_parser("sync", help="update the collection in a Nuvio account")
    sync_parser.add_argument("--dry-run", action="store_true", help="report what would change without saving it")
    options = parser.parse_args(arguments)
    try:
        if options.command == "backdrops":
            find_backdrops(ROOT, options.year)
        elif options.command == "build":
            build(ROOT, options.year, options.redraw)
        else:
            sync(ROOT, options.dry_run)
    except (NuvioError, WebError) as error:
        print(f"::error::{error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
