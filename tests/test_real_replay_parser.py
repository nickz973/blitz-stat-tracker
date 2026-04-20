from pathlib import Path

import pytest

from app.parser.external_parser import ExternalReplayParser

REAL_REPLAY_PATH = Path(
    "20260413_2206__KroKoDiIiLY_DZhaviLy_G125_Spz_57_Rh_14182228600660285.wotbreplay"
)
INSPECTOR_PATH = Path.home() / ".cargo" / "bin" / "wotbreplay-inspector.exe"


@pytest.mark.skipif(not REAL_REPLAY_PATH.exists(), reason="Real replay fixture is not present")
@pytest.mark.skipif(not INSPECTOR_PATH.exists(), reason="wotbreplay-inspector is not installed")
def test_real_replay_can_be_parsed_with_inspector():
    parser = ExternalReplayParser(
        [str(INSPECTOR_PATH), "battle-results"],
        parser_version="0.1.2",
    )

    parsed_replay = parser.parse(str(REAL_REPLAY_PATH))
    participants_by_nickname = {
        participant.nickname: participant for participant in parsed_replay.participants
    }

    author = participants_by_nickname["KroKoDiIiLY_DZhaviLy"]

    assert parsed_replay.parser_name == "wotbreplay-inspector"
    assert parsed_replay.parser_version == "0.1.2"
    assert parsed_replay.battle.battle_started_at is not None
    assert parsed_replay.battle.result == "win"
    assert parsed_replay.own_team_side == "1"
    assert len(parsed_replay.participants) == 14
    assert author.wargaming_account_id == "1015031106"
    assert author.team_side == "1"
    assert author.tank_id == "28689"
    assert author.damage_dealt == 3267
    assert author.kills == 1
    assert author.survived is True
    assert author.survival_known is True
    assert author.result == "win"
