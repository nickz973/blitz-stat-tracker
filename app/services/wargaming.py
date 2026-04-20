from __future__ import annotations

from dataclasses import dataclass
from time import monotonic
from typing import Any

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.db.models import Player


class WargamingAPIError(RuntimeError):
    pass


@dataclass(frozen=True)
class AccountResolution:
    player: Player
    account_id: str
    nickname: str
    matched_from_cache: bool = False


@dataclass
class CacheEntry:
    expires_at: float
    data: Any


class WargamingClient:
    def __init__(
        self,
        *,
        application_id: str,
        base_url: str,
        cache_ttl_seconds: int,
        http_client: httpx.Client | None = None,
    ) -> None:
        self.application_id = application_id.strip()
        self.base_url = base_url.rstrip("/")
        self.cache_ttl_seconds = cache_ttl_seconds
        self.http_client = http_client or httpx.Client(timeout=10.0)
        self._cache: dict[tuple[str, tuple[tuple[str, str], ...]], CacheEntry] = {}

    def search_accounts(self, search: str, limit: int = 10) -> list[dict[str, Any]]:
        data = self._get(
            "/account/list/",
            {
                "search": search,
                "limit": str(limit),
            },
        )
        if not isinstance(data, list):
            raise WargamingAPIError("Wargaming account search returned an unexpected response.")
        return data

    def get_account_info(self, account_id: str) -> dict[str, Any]:
        data = self._get("/account/info/", {"account_id": account_id})
        if not isinstance(data, dict):
            raise WargamingAPIError("Wargaming account info returned an unexpected response.")
        account = data.get(str(account_id))
        if not isinstance(account, dict):
            raise WargamingAPIError("Wargaming account info did not include the requested account.")
        return account

    def get_vehicle_stats(self, account_id: str) -> list[dict[str, Any]]:
        data = self._get("/tanks/stats/", {"account_id": account_id})
        if not isinstance(data, dict):
            raise WargamingAPIError("Wargaming tank stats returned an unexpected response.")
        stats = data.get(str(account_id), [])
        if not isinstance(stats, list):
            raise WargamingAPIError("Wargaming tank stats did not include the requested account.")
        return stats

    def get_vehicle_encyclopedia(self, tank_id: str | None = None) -> dict[str, Any]:
        params: dict[str, str] = {}
        if tank_id:
            params["tank_id"] = tank_id
        data = self._get("/encyclopedia/vehicles/", params)
        if not isinstance(data, dict):
            raise WargamingAPIError(
                "Wargaming vehicle encyclopedia returned an unexpected response."
            )
        return data

    def public_account_summary(self, account_id: str) -> dict[str, Any]:
        account = self.get_account_info(account_id)
        all_stats = account.get("statistics", {}).get("all", {})
        battles = int(all_stats.get("battles") or 0)
        wins = int(all_stats.get("wins") or 0)
        damage_dealt = int(all_stats.get("damage_dealt") or 0)
        return {
            "account_id": str(account.get("account_id") or account_id),
            "nickname": account.get("nickname"),
            "total_battles": battles,
            "win_rate": round(wins / battles, 4) if battles else 0.0,
            "average_damage": round(damage_dealt / battles, 2) if battles else 0.0,
            "raw": account,
        }

    def _get(self, path: str, params: dict[str, str]) -> Any:
        if not self.application_id:
            raise WargamingAPIError("WARGAMING_APPLICATION_ID is not configured.")

        request_params = {"application_id": self.application_id, **params}
        cache_key = (path, tuple(sorted(request_params.items())))
        now = monotonic()
        cached = self._cache.get(cache_key)
        if cached and cached.expires_at > now:
            return cached.data

        try:
            response = self.http_client.get(f"{self.base_url}{path}", params=request_params)
            response.raise_for_status()
            payload = response.json()
        except httpx.HTTPError as error:
            raise WargamingAPIError(f"Wargaming API request failed: {error}") from error
        except ValueError as error:
            raise WargamingAPIError("Wargaming API returned invalid JSON.") from error

        if payload.get("status") != "ok":
            error = payload.get("error") or {}
            message = error.get("message") or payload.get("status") or "unknown error"
            raise WargamingAPIError(f"Wargaming API error: {message}")

        data = payload.get("data")
        self._cache[cache_key] = CacheEntry(expires_at=now + self.cache_ttl_seconds, data=data)
        return data


def create_wargaming_client(settings: Settings | None = None) -> WargamingClient:
    settings = settings or get_settings()
    return WargamingClient(
        application_id=settings.wargaming_application_id,
        base_url=settings.wargaming_api_base_url,
        cache_ttl_seconds=settings.wargaming_cache_ttl_seconds,
    )


def resolve_player_account(
    *,
    db: Session,
    nickname: str,
    client: WargamingClient,
) -> AccountResolution:
    matches = client.search_accounts(nickname)
    if not matches:
        raise WargamingAPIError(f"No Wargaming account found for nickname '{nickname}'.")

    match = next(
        (
            candidate
            for candidate in matches
            if candidate.get("nickname", "").casefold() == nickname.casefold()
        ),
        matches[0],
    )
    account_id = str(match.get("account_id") or "")
    matched_nickname = str(match.get("nickname") or nickname)
    if not account_id:
        raise WargamingAPIError("Wargaming account search did not return an account ID.")

    player = db.execute(
        select(Player).where(Player.wargaming_account_id == account_id)
    ).scalar_one_or_none()
    if player is None:
        player = db.execute(
            select(Player).where(Player.nickname == matched_nickname)
        ).scalar_one_or_none()
    if player is None and matched_nickname != nickname:
        player = db.execute(select(Player).where(Player.nickname == nickname)).scalar_one_or_none()

    if player is None:
        player = Player(nickname=matched_nickname, wargaming_account_id=account_id)
        db.add(player)
    else:
        player.nickname = matched_nickname
        player.wargaming_account_id = account_id

    db.commit()
    db.refresh(player)
    return AccountResolution(player=player, account_id=account_id, nickname=matched_nickname)
