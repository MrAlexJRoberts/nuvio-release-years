"""Builds the Nuvio collection: one folder per period, one TMDB source per row."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

# Folders with these prefixes belong to this tool and are replaced by an update.
DECADE_PREFIX = "release-decade-"
YEAR_PREFIX = "release-year-"


@dataclass(frozen=True)
class Period:
    """A whole decade, or a single year of the current one."""

    first: int
    last: int

    @property
    def is_decade(self) -> bool:
        return self.first != self.last

    @property
    def label(self) -> str:
        return f"{self.first}s" if self.is_decade else str(self.first)

    @property
    def folder_id(self) -> str:
        return f"{DECADE_PREFIX if self.is_decade else YEAR_PREFIX}{self.first}"

    @property
    def dates(self) -> tuple[str, str]:
        return f"{self.first}-01-01", f"{self.last}-12-31"


def periods(first_decade: int, current_year: int) -> list[Period]:
    """Oldest first: finished decades whole, then the current decade year by year."""
    current_decade = current_year // 10 * 10
    finished = [Period(decade, decade + 9) for decade in range(first_decade, current_decade, 10)]
    return finished + [Period(year, year) for year in range(current_decade, current_year + 1)]


def vote_floor(base: int, period: Period, current_year: int) -> int:
    """`base` suits a recent decade. Older titles collect fewer votes on TMDB, and a single year has fewer titles."""
    if period.is_decade:
        return base // 3 if period.first < 1980 else base
    return base // 20 if period.first == current_year else base // 4


def build_source(row: dict[str, Any], period: Period, current_year: int) -> dict[str, Any]:
    start, end = period.dates
    # A date range rather than TMDB's `year`, which also matches re-releases of older films.
    filters: dict[str, Any] = {"releaseDateGte": start, "releaseDateLte": end}
    if "with_genres" in row:
        filters["withGenres"] = row["with_genres"]
    if "without_genres" in row:
        filters["withoutGenres"] = row["without_genres"]
    if "min_votes" in row:
        filters["voteCountGte"] = vote_floor(row["min_votes"], period, current_year)
    return {
        "provider": "tmdb",
        "tmdbSourceType": "DISCOVER",
        "title": row["title"],
        "mediaType": row["media"],
        "sortBy": row["sort"],
        "filters": filters,
    }


def build_folder(
    period: Period, current_year: int, rows: list[dict[str, Any]], base_url: str, backdrop: str | None
) -> dict[str, Any]:
    wordmark = f"{base_url}/images/{period.label}.png"
    folder = {
        "id": period.folder_id,
        "title": period.label,
        "coverImageUrl": wordmark,
        "titleLogoUrl": wordmark,
        "focusGifEnabled": False,
        "tileShape": "SQUARE",
        "hideTitle": True,
        # Nuvio on Apple TV only draws its glass tile behind folders with a presentation style. This one has no other
        # effect here, whereas STREAMING_SERVICE adds rows and credits titles to the folder as their service.
        "presentationStyle": "STUDIO_FRANCHISE",
        "sources": [build_source(row, period, current_year) for row in rows],
    }
    if backdrop:
        folder["heroBackdropUrl"] = backdrop
    return folder


def build_collection(
    config: dict[str, Any], current_year: int, base_url: str, backdrops: dict[str, str]
) -> dict[str, Any]:
    wanted = periods(config["first_decade"], current_year)
    if config["newest_first"]:
        wanted.reverse()
    folders = [
        build_folder(period, current_year, config["rows"], base_url, backdrops.get(period.label)) for period in wanted
    ]
    return {**config["collection"], "folders": folders}


def merge(existing: list[dict[str, Any]], generated: dict[str, Any]) -> list[dict[str, Any]] | None:
    """The account's collections with this tool's folders replaced, or None if the collection is not among them.

    Everything set in the app is kept: other collections, this collection's own settings and any extra folders in it.
    """
    if not any(collection.get("id") == generated["id"] for collection in existing):
        return None
    merged = []
    for collection in existing:
        if collection.get("id") == generated["id"]:
            extra = [
                folder
                for folder in collection.get("folders") or []
                if not str(folder.get("id", "")).startswith((DECADE_PREFIX, YEAR_PREFIX))
            ]
            collection = {**generated, **collection, "folders": generated["folders"] + extra}
        merged.append(collection)
    return merged
