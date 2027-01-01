"""Finds a film backdrop for each folder on TMDB."""

from __future__ import annotations

import io
import urllib.parse
from typing import Any

from PIL import Image, ImageStat

from .collection import Period
from .web import request_bytes, request_json

API_URL = "https://api.themoviedb.org/3"
IMAGE_URL = "https://image.tmdb.org/t/p"
MIN_WIDTH = 1920
# Mean luminance out of 255 above which white lettering is hard to read over the picture.
MAX_BRIGHTNESS = 140
CANDIDATES_PER_FILM = 5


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

    def _films(self, period: Period, current_year: int) -> list[dict[str, Any]]:
        """The period's 20 most voted films, best rated first.

        Ranking on the rating alone would favour films that few people have voted on. The same goes for everything in
        the current year, so that is ranked by popularity instead.
        """
        is_current = period.last >= current_year
        start, end = period.dates
        films = self._get(
            "discover/movie",
            sort_by="popularity.desc" if is_current else "vote_count.desc",
            **{"primary_release_date.gte": start, "primary_release_date.lte": end},
        )["results"]
        return films if is_current else sorted(films, key=lambda film: film["vote_average"], reverse=True)

    def _backdrop_path(self, film_id: int) -> str | None:
        """The film's best voted backdrop that has no title on it and is dark enough for the lettering."""
        images = self._get(f"movie/{film_id}/images", include_image_language="null")["backdrops"]
        textless = [image for image in images if image["iso_639_1"] is None and image["width"] >= MIN_WIDTH]
        textless.sort(key=lambda image: (image["vote_average"], image["vote_count"]), reverse=True)
        for image in textless[:CANDIDATES_PER_FILM]:
            if brightness(request_bytes(f"{IMAGE_URL}/w300{image['file_path']}")) <= MAX_BRIGHTNESS:
                return image["file_path"]
        return None

    def find_backdrop(self, period: Period, current_year: int) -> dict[str, str] | None:
        for film in self._films(period, current_year):
            path = self._backdrop_path(film["id"])
            if path:
                return {"film": film["title"], "url": f"{IMAGE_URL}/w1280{path}"}
        return None


def brightness(content: bytes) -> float:
    """The brighter of the whole picture and its lower left, where Nuvio puts the lettering."""
    image = Image.open(io.BytesIO(content)).convert("L")
    corner = image.crop((0, image.height // 2, image.width // 2, image.height))
    return max(ImageStat.Stat(image).mean[0], ImageStat.Stat(corner).mean[0])


def update_backdrops(
    tmdb: Tmdb, stored: dict[str, dict[str, Any]], periods: list[Period], current_year: int
) -> dict[str, dict[str, Any]]:
    """Finds the missing ones, and looks again at this year and last year while their films still gather votes."""
    backdrops = {}
    for period in periods:
        entry = stored.get(period.label)
        if not entry or (period.last >= current_year - 1 and not period.is_decade and not entry.get("locked")):
            entry = tmdb.find_backdrop(period, current_year) or entry
        if entry:
            backdrops[period.label] = entry
    return backdrops
