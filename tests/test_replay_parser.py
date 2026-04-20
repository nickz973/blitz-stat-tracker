import json
import sys
from pathlib import Path

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from app.core.config import get_settings
from app.db.models import Base, Player, ReplayUpload, Team
from app.parser.external_parser import ExternalReplayParser, replay_from_inspector_payload
from app.parser.factory import get_replay_parser
from app.parser.persistence import ParsedReplayPersistenceError, save_parsed_replay
from app.parser.replay_parser import (
    FakeReplayParser,
    ParsedBattle,
    ParsedParticipant,
    ParsedReplay,
    ReplayParserError,
)


@pytest.fixture
def db_session():
    engine = create_engine("sqlite+pysqlite:///:memory:")
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine)

    with Session() as session:
        yield session

    Base.metadata.drop_all(engine)


def create_upload(db_session) -> ReplayUpload:
    team = Team(name="Parser Test Team")
    upload = ReplayUpload(
        team=team,
        original_filename="parser-test.wotbreplay",
        storage_path="storage/replays/parser-test.wotbreplay",
    )
    db_session.add(upload)
    db_session.commit()
    db_session.refresh(upload)
    return upload


def test_fake_parser_returns_sample_replay():
    replay_path = Path("storage") / "test-fixtures" / "sample.wotbreplay"
    replay_path.parent.mkdir(parents=True, exist_ok=True)
    replay_path.write_bytes(b"fake replay bytes")

    parsed_replay = FakeReplayParser().parse(str(replay_path))

    assert parsed_replay.parser_name == "fake"
    assert parsed_replay.battle.map_name == "Middleburg"
    assert len(parsed_replay.participants) == 2
    assert parsed_replay.participants[0].nickname == "FakeHeavy"


def test_fake_parser_rejects_missing_file():
    with pytest.raises(ReplayParserError):
        FakeReplayParser().parse("missing.wotbreplay")


def test_save_parsed_replay_creates_battle_participants_and_players(db_session):
    upload = create_upload(db_session)
    parsed_replay = ParsedReplay(
        battle=ParsedBattle(
            map_name="Canal",
            result="win",
            tier=10,
            game_mode="scrim",
        ),
        participants=[
            ParsedParticipant(
                nickname="AnchorPlayer",
                wargaming_account_id="111",
                team_side="ally",
                tank_name="Maus",
                tank_class="heavy",
                damage_dealt=2800,
                kills=1,
                survived=True,
                spots=0,
                result="win",
            ),
            ParsedParticipant(
                nickname="ScoutPlayer",
                wargaming_account_id="222",
                team_side="ally",
                tank_name="T-100 LT",
                tank_class="light",
                damage_dealt=1600,
                kills=0,
                survived=False,
                spots=5,
                result="win",
            ),
        ],
        parser_name="unit-test",
    )

    battle = save_parsed_replay(
        db=db_session,
        replay_upload_id=upload.id,
        parsed_replay=parsed_replay,
    )

    stored_players = db_session.scalars(select(Player).order_by(Player.nickname)).all()

    assert battle.map_name == "Canal"
    assert battle.result == "win"
    assert battle.parser_name == "unit-test"
    assert len(battle.participants) == 2
    assert sorted(participant.damage_dealt for participant in battle.participants) == [1600, 2800]
    assert [player.nickname for player in stored_players] == ["AnchorPlayer", "ScoutPlayer"]


def test_save_parsed_replay_reuses_existing_player_by_account_id(db_session):
    upload = create_upload(db_session)
    existing_player = Player(nickname="OldName", wargaming_account_id="111")
    db_session.add(existing_player)
    db_session.commit()

    parsed_replay = ParsedReplay(
        battle=ParsedBattle(map_name="Port Bay"),
        participants=[
            ParsedParticipant(
                nickname="NewName",
                wargaming_account_id="111",
                damage_dealt=2100,
            )
        ],
    )

    battle = save_parsed_replay(
        db=db_session,
        replay_upload_id=upload.id,
        parsed_replay=parsed_replay,
    )

    players = db_session.scalars(select(Player)).all()

    assert len(players) == 1
    assert battle.participants[0].player_id == existing_player.id


def test_save_parsed_replay_requires_existing_upload(db_session):
    parsed_replay = ParsedReplay(
        battle=ParsedBattle(map_name="Ghost Factory"),
        participants=[],
    )

    with pytest.raises(ParsedReplayPersistenceError):
        save_parsed_replay(
            db=db_session,
            replay_upload_id="missing-upload-id",
            parsed_replay=parsed_replay,
        )


def test_replay_from_inspector_payload_normalizes_known_fields():
    payload = {
        "timestamp": 1670245795,
        "map_name": "Middleburg",
        "result": "win",
        "tier": "10",
        "players": [
            {
                "account_id": 595693744,
                "info": {"nickname": "InspectorPlayer"},
                "team": 1,
                "tank": {"name": "T110E5", "id": "usa-A69_T110E5", "class": "heavy"},
                "survived": True,
                "spots": 1,
            }
        ],
        "player_results": [
            {
                "info": {
                    "account_id": 595693744,
                    "tank_id": 4481,
                    "damage_dealt": "3012",
                    "n_enemies_destroyed": 2,
                }
            }
        ],
    }

    parsed_replay = replay_from_inspector_payload(
        payload,
        parser_name="wotbreplay-inspector",
        parser_version="0.1.2",
    )

    participant = parsed_replay.participants[0]

    assert parsed_replay.battle.map_name == "Middleburg"
    assert parsed_replay.battle.tier == 10
    assert parsed_replay.parser_name == "wotbreplay-inspector"
    assert parsed_replay.parser_version == "0.1.2"
    assert participant.nickname == "InspectorPlayer"
    assert participant.wargaming_account_id == "595693744"
    assert participant.tank_name == "T110E5"
    assert participant.tank_id == "4481"
    assert participant.damage_dealt == 3012
    assert participant.survived is True
    assert participant.survival_known is True
    assert participant.spots == 1
    assert participant.spots_known is True


def test_replay_from_inspector_payload_resolves_known_tank_id_without_name():
    payload = {
        "players": [
            {
                "account_id": 1029953338,
                "info": {"nickname": "lecxm", "team": 1},
            }
        ],
        "player_results": [
            {
                "info": {
                    "account_id": 1029953338,
                    "tank_id": 4481,
                    "damage_dealt": 1553,
                }
            }
        ],
    }

    parsed_replay = replay_from_inspector_payload(
        payload,
        parser_name="wotbreplay-inspector",
    )

    assert parsed_replay.participants[0].tank_name == "Kranvagn"
    assert parsed_replay.participants[0].tank_id == "4481"


def test_replay_from_inspector_payload_resolves_scrim_tank_ids():
    payload = {
        "players": [
            {"account_id": 1, "info": {"nickname": "ConceptPlayer", "team": 1}},
            {"account_id": 2, "info": {"nickname": "TVPPlayer", "team": 1}},
            {"account_id": 3, "info": {"nickname": "FelicePlayer", "team": 1}},
        ],
        "player_results": [
            {"info": {"account_id": 1, "tank_id": 24609}},
            {"info": {"account_id": 2, "tank_id": 5505}},
            {"info": {"account_id": 3, "tank_id": 20097}},
        ],
    }

    parsed_replay = replay_from_inspector_payload(payload, parser_name="wotbreplay-inspector")

    assert [participant.tank_name for participant in parsed_replay.participants] == [
        "Concept 1B",
        "TVP T 50/51",
        "Felice",
    ]


def test_replay_from_inspector_payload_labels_unknown_tank_id():
    payload = {
        "players": [
            {
                "account_id": 1,
                "info": {"nickname": "Mystery", "team": 1},
            }
        ],
        "player_results": [{"info": {"account_id": 1, "tank_id": 999999}}],
    }

    parsed_replay = replay_from_inspector_payload(payload, parser_name="wotbreplay-inspector")

    assert parsed_replay.participants[0].tank_name == "Tank 999999"


def test_replay_from_inspector_payload_skips_players_without_results_when_results_exist():
    payload = {
        "players": [
            {"account_id": 1, "info": {"nickname": "Played", "team": 1}},
            {"account_id": 2, "info": {"nickname": "RoomOnly", "team": 1}},
        ],
        "player_results": [
            {"info": {"account_id": 1, "tank_id": 4481, "damage_dealt": 1200}},
        ],
    }

    parsed_replay = replay_from_inspector_payload(payload, parser_name="wotbreplay-inspector")

    assert [participant.nickname for participant in parsed_replay.participants] == ["Played"]


def test_replay_from_inspector_payload_marks_unknown_survival_for_non_author():
    payload = {
        "author": {"account_id": 1, "hitpoints_left": 500},
        "players": [
            {"account_id": 1, "info": {"nickname": "Author", "team": 1}},
            {"account_id": 2, "info": {"nickname": "Teammate", "team": 1}},
        ],
        "player_results": [
            {"info": {"account_id": 1, "damage_dealt": 1200}},
            {"info": {"account_id": 2, "damage_dealt": 1500}},
        ],
    }

    parsed_replay = replay_from_inspector_payload(payload, parser_name="wotbreplay-inspector")
    participants = {participant.nickname: participant for participant in parsed_replay.participants}

    assert participants["Author"].survived is True
    assert participants["Author"].survival_known is True
    assert participants["Teammate"].survived is False
    assert participants["Teammate"].survival_known is False


def test_replay_from_inspector_payload_marks_missing_spots_unknown():
    payload = {
        "players": [{"account_id": 1, "info": {"nickname": "NoSpotField", "team": 1}}],
        "player_results": [{"info": {"account_id": 1, "damage_dealt": 1200}}],
    }

    parsed_replay = replay_from_inspector_payload(payload, parser_name="wotbreplay-inspector")

    assert parsed_replay.participants[0].spots == 0
    assert parsed_replay.participants[0].spots_known is False


def test_external_replay_parser_reads_json_from_command():
    payload = {
        "timestamp": 1670245795,
        "players": [
            {
                "nickname": "CommandPlayer",
                "account_id": 123,
                "damage_dealt": 2200,
            }
        ],
    }
    command = [
        sys.executable,
        "-c",
        f"import json; print(json.dumps({json.dumps(payload)}))",
    ]

    replay_path = Path("storage") / "test-fixtures" / "external-command.wotbreplay"
    replay_path.parent.mkdir(parents=True, exist_ok=True)
    replay_path.write_bytes(b"fake replay bytes")

    parsed_replay = ExternalReplayParser(command, parser_version="test").parse(str(replay_path))

    assert parsed_replay.parser_name == "wotbreplay-inspector"
    assert parsed_replay.parser_version == "test"
    assert parsed_replay.participants[0].nickname == "CommandPlayer"
    assert parsed_replay.participants[0].damage_dealt == 2200


def test_external_replay_parser_wraps_command_failure():
    parser = ExternalReplayParser([sys.executable, "-c", "import sys; sys.exit(2)"])

    with pytest.raises(ReplayParserError):
        parser.parse("example.wotbreplay")


def test_get_replay_parser_uses_configured_external_mode(monkeypatch):
    monkeypatch.setenv("REPLAY_PARSER_MODE", "external")
    monkeypatch.setenv("REPLAY_PARSER_COMMAND", "parser-command battle-results")
    monkeypatch.setenv("REPLAY_PARSER_VERSION", "1.2.3")
    get_settings.cache_clear()

    try:
        parser = get_replay_parser()
    finally:
        get_settings.cache_clear()

    assert isinstance(parser, ExternalReplayParser)
    assert parser.command == ["parser-command", "battle-results"]
    assert parser.parser_version == "1.2.3"


def test_get_replay_parser_preserves_windows_style_command_path(monkeypatch):
    command = r"C:\Users\nicho\.cargo\bin\wotbreplay-inspector.exe battle-results"
    monkeypatch.setenv("REPLAY_PARSER_MODE", "external")
    monkeypatch.setenv("REPLAY_PARSER_COMMAND", command)
    get_settings.cache_clear()

    try:
        parser = get_replay_parser()
    finally:
        get_settings.cache_clear()

    assert isinstance(parser, ExternalReplayParser)
    assert parser.command == [
        r"C:\Users\nicho\.cargo\bin\wotbreplay-inspector.exe",
        "battle-results",
    ]
