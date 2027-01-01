"""Builds the Nuvio collection: one folder per decade, one TMDB source per row."""

from __future__ import annotations

from typing import Any

FOLDER_PREFIX = "release-decade-"
# The single-year folders this collection used to have, which an update removes.
MANAGED_PREFIXES = (FOLDER_PREFIX, "release-year-")


def decades(first_decade: int, current_year: int) -> list[int]:
    return list(range(first_decade, current_year + 1, 10))


def label(decade: int) -> str:
    return f"{decade}s"


def date_range(decade: int) -> tuple[str, str]:
    """The whole decade, so that new years appear in the current one without the collection changing."""
    return f"{decade}-01-01", f"{decade + 9}-12-31"


def vote_floor(base: int, decade: int) -> int:
    """Older titles collect fewer votes on TMDB."""
    return base // 3 if decade < 1980 else base


def build_source(row: dict[str, Any], decade: int) -> dict[str, Any]:
    start, end = date_range(decade)
    filters: dict[str, Any] = {"releaseDateGte": start, "releaseDateLte": end}
    if "with_genres" in row:
        filters["withGenres"] = row["with_genres"]
    if "without_genres" in row:
        filters["withoutGenres"] = row["without_genres"]
    if "min_votes" in row:
        filters["voteCountGte"] = vote_floor(row["min_votes"], decade)
    return {
        "provider": "tmdb",
        "tmdbSourceType": "DISCOVER",
        "title": row["title"],
        "mediaType": row["media"],
        "sortBy": row["sort"],
        "filters": filters,
    }


def build_folder(
    decade: int,
    rows: list[dict[str, Any]],
    base_url: str,
    backdrop: str | None,
) -> dict[str, Any]:
    wordmark = f"{base_url}/images/{label(decade)}.png"
    folder = {
        "id": f"{FOLDER_PREFIX}{decade}",
        "title": label(decade),
        "coverImageUrl": wordmark,
        "titleLogoUrl": wordmark,
        "focusGifEnabled": False,
        "tileShape": "LANDSCAPE",
        "hideTitle": True,
        # Nuvio on Apple TV only draws its glass tile behind folders with a presentation style. This one has no other
        # effect here, whereas STREAMING_SERVICE adds rows and credits titles to the folder as their service.
        "presentationStyle": "STUDIO_FRANCHISE",
        "sources": [build_source(row, decade) for row in rows],
    }
    if backdrop:
        folder["heroBackdropUrl"] = backdrop
    return folder


def build_collection(
    config: dict[str, Any], current_year: int, base_url: str, backdrops: dict[str, str]
) -> dict[str, Any]:
    wanted = decades(config["first_decade"], current_year)
    if config["newest_first"]:
        wanted.reverse()
    folders = [build_folder(decade, config["rows"], base_url, backdrops.get(label(decade))) for decade in wanted]
    return {**config["collection"], "folders": folders}


def merge(existing: list[dict[str, Any]], generated: dict[str, Any]) -> list[dict[str, Any]] | None:
    """The account's collections with the decade folders replaced, or None if the collection is not among them.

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
                if not str(folder.get("id", "")).startswith(MANAGED_PREFIXES)
            ]
            collection = {**generated, **collection, "folders": generated["folders"] + extra}
        merged.append(collection)
    return merged
