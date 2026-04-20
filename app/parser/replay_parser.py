from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Protocol


@dataclass(frozen=True)
class ParsedBattle:
    map_name: str | None = None
    battle_started_at: datetime | None = None
    result: str | None = None
    tier: int | None = None
    game_mode: str | None = None


@dataclass(frozen=True)
class ParsedParticipant:
    nickname: str
    wargaming_account_id: str | None = None
    team_side: str | None = None
    tank_name: str | None = None
    tank_id: str | None = None
    tank_class: str | None = None
    damage_dealt: int = 0
    kills: int = 0
    survived: bool = False
    survival_known: bool = True
    spots: int = 0
    spots_known: bool = True
    result: str | None = None


@dataclass(frozen=True)
class ParsedReplay:
    battle: ParsedBattle
    participants: list[ParsedParticipant] = field(default_factory=list)
    parser_name: str = "unknown"
    parser_version: str | None = None
    own_team_side: str | None = None


class ReplayParser(Protocol):
    def parse(self, file_path: str) -> ParsedReplay:
        ...


class ReplayParserError(RuntimeError):
    pass


class FakeReplayParser:
    parser_name = "fake"
    parser_version = "0.1.0"

    def parse(self, file_path: str) -> ParsedReplay:
        path = Path(file_path)
        if not path.exists():
            raise ReplayParserError(f"Replay file does not exist: {file_path}")

        return ParsedReplay(
            battle=ParsedBattle(
                map_name="Middleburg",
                battle_started_at=datetime(2026, 4, 14, 20, 5, tzinfo=UTC),
                result="win",
                tier=10,
                game_mode="scrim",
            ),
            participants=[
                ParsedParticipant(
                    nickname="FakeHeavy",
                    wargaming_account_id="1001",
                    team_side="ally",
                    tank_name="T110E5",
                    tank_id="usa-A69_T110E5",
                    tank_class="heavy",
                    damage_dealt=3210,
                    kills=2,
                    survived=True,
                    spots=1,
                    result="win",
                ),
                ParsedParticipant(
                    nickname="FakeScout",
                    wargaming_account_id="1002",
                    team_side="ally",
                    tank_name="Vickers Light",
                    tank_id="uk-GB70_N_FV4202_105",
                    tank_class="light",
                    damage_dealt=1840,
                    kills=0,
                    survived=False,
                    spots=4,
                    result="win",
                ),
            ],
            parser_name=self.parser_name,
            parser_version=self.parser_version,
            own_team_side="ally",
        )
