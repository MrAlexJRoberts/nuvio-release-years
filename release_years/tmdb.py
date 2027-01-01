"""Picks a film backdrop for each decade from TMDB."""

from __future__ import annotations

import urllib.parse
from typing import Any

from .collection import date_range, label
from .web import request_json

API_URL = "https://api.themoviedb.org/3"
IMAGE_URL = "https://image.tmdb.org/t/p/w1280"
MIN_WIDTH = 1920


class Tmdb:
    def __init__(self, key: str) -> None:
        self._key = key

    def _get(self, path: str, **params: str) -> Any:
        headers = {}
        # v4 read access tokens are JWTs; v3 keys go in the query string.
        if self._key.startswith("eyJ"):
            headers["Authorization"] = f"Bearer {self._key}"
        else:
            params["api_key"] = self._key
        return request_json(f"{API_URL}/{path}?{urllib.parse.urlencode(params)}", headers=headers)

    def pick_backdrop(self, decade: int) -> dict[str, str] | None:
        """A backdrop without a title on it, from the best known film of the decade that has one."""
        start, end = date_range(decade)
        films = self._get(
            "discover/movie",
            sort_by="vote_count.desc",
            **{"primary_release_date.gte": start, "primary_release_date.lte": end},
        )["results"]
        for film in films[:10]:
            images = self._get(f"movie/{film['id']}/images", include_image_language="null")["backdrops"]
            textless = [image for image in images if image["iso_639_1"] is None and image["width"] >= MIN_WIDTH]
            if textless:
                best = max(textless, key=lambda image: (image["vote_average"], image["vote_count"]))
                return {"film": film["title"], "url": f"{IMAGE_URL}{best['file_path']}"}
        return None


def add_missing_backdrops(
    tmdb: Tmdb, stored: dict[str, dict[str, str]], decades: list[int]
) -> dict[str, dict[str, str]]:
    backdrops = {}
    for decade in decades:
        entry = stored.get(label(decade)) or tmdb.pick_backdrop(decade)
        if entry:
            backdrops[label(decade)] = entry
    return backdrops
