from __future__ import annotations

import json
import subprocess
from collections.abc import Mapping, Sequence
from datetime import UTC, datetime
from typing import Any

from app.parser.replay_parser import (
    ParsedBattle,
    ParsedParticipant,
    ParsedReplay,
    ReplayParserError,
)
from app.parser.tank_names import resolve_tank_name


class ExternalReplayParser:
    parser_name = "wotbreplay-inspector"

    def __init__(
        self,
        command: Sequence[str],
        *,
        parser_version: str | None = None,
        timeout_seconds: int = 30,
    ) -> None:
        if not command:
            raise ValueError("External replay parser command cannot be empty.")
        self.command = list(command)
        self.parser_version = parser_version
        self.timeout_seconds = timeout_seconds

    def parse(self, file_path: str) -> ParsedReplay:
        try:
            result = subprocess.run(
                [*self.command, file_path],
                check=False,
                capture_output=True,
                text=True,
                timeout=self.timeout_seconds,
            )
        except OSError as exc:
            raise ReplayParserError(f"Replay parser command failed to start: {exc}") from exc
        except subprocess.TimeoutExpired as exc:
            raise ReplayParserError("Replay parser command timed out.") from exc

        if result.returncode != 0:
            detail = result.stderr.strip() or result.stdout.strip() or "unknown parser error"
            raise ReplayParserError(f"Replay parser command failed: {detail}")

        try:
            payload = json.loads(result.stdout)
        except json.JSONDecodeError as exc:
            raise ReplayParserError("Replay parser command did not return valid JSON.") from exc

        if not isinstance(payload, Mapping):
            raise ReplayParserError("Replay parser JSON root must be an object.")

        return replay_from_inspector_payload(
            payload,
            parser_name=self.parser_name,
            parser_version=self.parser_version,
        )


def replay_from_inspector_payload(
    payload: Mapping[str, Any],
    *,
    parser_name: str,
    parser_version: str | None = None,
) -> ParsedReplay:
    players = payload.get("players", [])
    if not isinstance(players, list):
        raise ReplayParserError("Replay parser JSON field 'players' must be a list.")
    player_results = payload.get("player_results", [])
    if not isinstance(player_results, list):
        player_results = []

    results_by_account_id = keyed_by_account_id(player_results)
    author = payload.get("author", {})
    if not isinstance(author, Mapping):
        author = {}
    winner_team_number = int_or_none(payload.get("winner_team_number"))
    own_team_side = own_team_side_from_payload(players=players, author_payload=author)

    result_account_ids = set(results_by_account_id)
    players_with_results = [
        player
        for player in players
        if not result_account_ids or account_id_from_payload(player) in result_account_ids
    ]

    return ParsedReplay(
        battle=ParsedBattle(
            map_name=string_or_none(first_present(payload, "map_name", "map", "arena_name")),
            battle_started_at=parse_timestamp(
                first_present(payload, "timestamp_secs", "timestamp", "battle_started_at")
            ),
            result=battle_result_for_team(
                own_team_side=own_team_side,
                winner_team_number=winner_team_number,
                fallback=first_present(payload, "result", "winner", "battle_result"),
            ),
            tier=int_or_none(first_present(payload, "tier", "battle_tier")),
            game_mode=string_or_none(first_present(payload, "game_mode", "mode")),
        ),
        participants=[
            participant_from_payload(
                player,
                result_payload=results_by_account_id.get(account_id_from_payload(player), {}),
                winner_team_number=winner_team_number,
                author_payload=author,
            )
            for player in players_with_results
        ],
        parser_name=parser_name,
        parser_version=parser_version,
        own_team_side=own_team_side,
    )


def own_team_side_from_payload(
    *,
    players: list[Any],
    author_payload: Mapping[str, Any],
) -> str | None:
    author_account_id = string_or_none(
        first_present(author_payload, "account_id", "wargaming_account_id")
    )
    if author_account_id is None:
        return None

    for player in players:
        if not isinstance(player, Mapping):
            continue
        if account_id_from_payload(player) != author_account_id:
            continue
        info = player.get("info", {})
        if not isinstance(info, Mapping):
            info = {}
        team_number = int_or_none(first_present(player, "team_number", "team") or info.get("team"))
        return string_or_none(team_number or first_present(player, "team_side"))
    return None


def battle_result_for_team(
    *,
    own_team_side: str | None,
    winner_team_number: int | None,
    fallback: Any,
) -> str | None:
    if own_team_side is not None and winner_team_number is not None:
        return "win" if own_team_side == str(winner_team_number) else "loss"
    return string_or_none(fallback)


def participant_from_payload(
    payload: Mapping[str, Any],
    *,
    result_payload: Mapping[str, Any] | None = None,
    winner_team_number: int | None = None,
    author_payload: Mapping[str, Any] | None = None,
) -> ParsedParticipant:
    result_payload = result_payload or {}
    result_info = result_payload.get("info", {})
    if not isinstance(result_info, Mapping):
        result_info = {}
    info = payload.get("info", {})
    if not isinstance(info, Mapping):
        info = {}

    nickname = string_or_none(first_present(payload, "nickname", "name"))
    nickname = nickname or string_or_none(first_present(info, "nickname", "name"))
    if not nickname:
        raise ReplayParserError("Replay parser player is missing a nickname.")

    account_id = first_present(payload, "account_id", "wargaming_account_id")
    tank = payload.get("tank") or payload.get("vehicle") or {}
    if not isinstance(tank, Mapping):
        tank = {}
    team_number = int_or_none(first_present(payload, "team_number", "team") or info.get("team"))
    participant_result = None
    if team_number is not None and winner_team_number is not None:
        participant_result = "win" if team_number == winner_team_number else "loss"
    tank_id = string_or_none(
        first_present(payload, "tank_id", "vehicle_id")
        or first_present(result_info, "tank_id", "vehicle_id")
        or first_present(tank, "id", "vehicle_id")
    )
    explicit_tank_name = string_or_none(
        first_present(payload, "tank_name", "vehicle_name")
        or first_present(tank, "name", "vehicle_name")
    )
    survived, survival_known = survival_from_payload(
        account_id=account_id,
        payload=payload,
        result_info=result_info,
        author_payload=author_payload or {},
    )
    spots, spots_known = spots_from_payload(payload=payload, result_info=result_info)

    return ParsedParticipant(
        nickname=nickname,
        wargaming_account_id=string_or_none(account_id),
        team_side=string_or_none(team_number or first_present(payload, "team_side")),
        tank_name=resolve_tank_name(tank_id, explicit_tank_name),
        tank_id=tank_id,
        tank_class=string_or_none(
            first_present(payload, "tank_class", "vehicle_type")
            or first_present(tank, "class", "type")
        ),
        damage_dealt=int_or_zero(
            first_present(result_info, "damage_dealt", "damage_made", "damage")
            or first_present(payload, "damage_dealt", "damage_made", "damage")
        ),
        kills=int_or_zero(
            first_present(result_info, "n_enemies_destroyed", "kills", "frags")
            or first_present(payload, "kills", "frags")
        ),
        survived=survived,
        survival_known=survival_known,
        spots=spots,
        spots_known=spots_known,
        result=participant_result
        or string_or_none(first_present(payload, "result", "battle_result")),
    )


def keyed_by_account_id(items: list[Any]) -> dict[str, Mapping[str, Any]]:
    keyed: dict[str, Mapping[str, Any]] = {}
    for item in items:
        if not isinstance(item, Mapping):
            continue
        account_id = account_id_from_payload(item)
        if account_id is not None:
            keyed[str(account_id)] = item
    return keyed


def account_id_from_payload(payload: Mapping[str, Any]) -> str | None:
    account_id = first_present(payload, "account_id", "wargaming_account_id")
    info = payload.get("info", {})
    if account_id is None and isinstance(info, Mapping):
        account_id = first_present(info, "account_id", "wargaming_account_id")
    return string_or_none(account_id)


def survival_from_payload(
    *,
    account_id: Any,
    payload: Mapping[str, Any],
    result_info: Mapping[str, Any],
    author_payload: Mapping[str, Any],
) -> tuple[bool, bool]:
    explicit = (
        first_present(payload, "survived", "alive", "is_alive")
        if isinstance(payload, Mapping)
        else None
    )
    if explicit is None:
        explicit = first_present(result_info, "survived", "alive", "is_alive")
    if explicit is not None:
        return bool_value(explicit), True

    hitpoints_left = first_present(payload, "hitpoints_left", "hp_left", "health_left")
    if hitpoints_left is None:
        hitpoints_left = first_present(result_info, "hitpoints_left", "hp_left", "health_left")
    if hitpoints_left is not None:
        return int_or_zero(hitpoints_left) > 0, True

    author_account_id = first_present(author_payload, "account_id", "wargaming_account_id")
    if string_or_none(account_id) == string_or_none(author_account_id):
        return int_or_zero(author_payload.get("hitpoints_left")) > 0, True

    return False, False


def spots_from_payload(
    *,
    payload: Mapping[str, Any],
    result_info: Mapping[str, Any],
) -> tuple[int, bool]:
    value = first_present(
        result_info,
        "spots",
        "spotted",
        "spotted_count",
        "n_spotted",
        "n_enemies_spotted",
    )
    if value is None:
        value = first_present(
            payload,
            "spots",
            "spotted",
            "spotted_count",
            "n_spotted",
            "n_enemies_spotted",
        )
    if value is None:
        return 0, False
    return int_or_zero(value), True


def first_present(mapping: Mapping[str, Any], *keys: str) -> Any:
    for key in keys:
        if key in mapping:
            return mapping[key]
    return None


def string_or_none(value: Any) -> str | None:
    if value is None:
        return None
    return str(value)


def int_or_zero(value: Any) -> int:
    parsed = int_or_none(value)
    return parsed if parsed is not None else 0


def int_or_none(value: Any) -> int | None:
    if value is None:
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def bool_value(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        return value.strip().lower() in {"1", "true", "yes", "alive", "survived"}
    return bool(value)


def parse_timestamp(value: Any) -> datetime | None:
    if value is None:
        return None
    if isinstance(value, int | float):
        return datetime.fromtimestamp(value, tz=UTC)
    if isinstance(value, str):
        try:
            return datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError:
            parsed_int = int_or_none(value)
            if parsed_int is not None:
                return datetime.fromtimestamp(parsed_int, tz=UTC)
    return None
