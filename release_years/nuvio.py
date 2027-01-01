"""Updates the collection in a Nuvio account. API reference: https://nuvio.tv/docs/server-api"""

from __future__ import annotations

import json
from typing import Any

from .collection import merge
from .web import request_json

API_URL = "https://api.nuvio.tv"
# Nuvio's public client key, as published in its API documentation.
PUBLISHABLE_KEY = "sb_publishable_1Clq8rlTVACkdcZuqr6_AD__xUUC_EN"


class NuvioError(Exception):
    pass


class NuvioAccount:
    """A signed-in session.

    It is left to expire rather than signed out, because Supabase's logout ends every session of the account by default.
    """

    def __init__(self, email: str, password: str, api_url: str = API_URL, key: str = PUBLISHABLE_KEY) -> None:
        self._api_url = api_url.rstrip("/")
        self._headers = {"apikey": key}
        session = request_json(
            f"{self._api_url}/auth/v1/token?grant_type=password",
            headers=self._headers,
            body={"email": email, "password": password},
        )
        self._headers["Authorization"] = f"Bearer {session['access_token']}"

    def _rpc(self, name: str, **params: Any) -> Any:
        return request_json(f"{self._api_url}/rest/v1/rpc/{name}", headers=self._headers, body=params)

    def profile_indexes(self) -> list[int]:
        return [profile["profile_index"] for profile in self._rpc("sync_pull_profiles") or []]

    def collections(self, profile: int) -> list[dict[str, Any]]:
        rows = self._rpc("sync_pull_collections", p_profile_id=profile) or []
        blob = rows[0].get("collections_json") if rows else None
        # Some clients have stored the array as a JSON string.
        if isinstance(blob, str):
            blob = json.loads(blob or "null")
        if blob is None:
            return []
        if not isinstance(blob, list) or not all(isinstance(item, dict) for item in blob):
            raise NuvioError(
                "The account's collections are not in a format this tool understands. Nothing was changed."
            )
        return blob

    def replace_collections(self, profile: int, collections: list[dict[str, Any]]) -> None:
        self._rpc("sync_push_collections", p_profile_id=profile, p_collections_json=collections)


def _outline(collections: list[dict[str, Any]]) -> list[tuple[Any, list[Any]]]:
    return [
        (collection.get("id"), [folder.get("id") for folder in collection.get("folders") or []])
        for collection in collections
    ]


def update_account(account: NuvioAccount, profile: int, generated: dict[str, Any], dry_run: bool = False) -> str:
    if profile not in account.profile_indexes():
        raise NuvioError(f"The account has no profile {profile}. Nothing was changed.")
    existing = account.collections(profile)
    merged = merge(existing, generated)
    if merged is None:
        return f"Profile {profile} does not have this collection. Import it in Nuvio first."
    if merged == existing:
        return f"Profile {profile} is already up to date."
    if dry_run:
        return f"Profile {profile} would be updated."
    # The push replaces every collection in the profile, so it always carries the full list.
    account.replace_collections(profile, merged)
    if _outline(account.collections(profile)) != _outline(merged):
        raise NuvioError(f"Profile {profile} does not match what was sent. Check its collections in Nuvio.")
    return f"Profile {profile} updated."
