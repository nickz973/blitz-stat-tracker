from collections.abc import Generator
from datetime import UTC, datetime
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.dependencies import get_db
from app.db.models import Base, Battle, BattleParticipant, Player, ReplayUpload, Team
from app.main import app


@pytest.fixture
def report_api_context() -> Generator[tuple[TestClient, Team, Player, Player]]:
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    TestingSessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    Base.metadata.create_all(engine)

    with TestingSessionLocal() as db:
        team = Team(name="Report API Team")
        player_a = Player(nickname="Alpha", wargaming_account_id="123")
        player_b = Player(nickname="Bravo")
        upload = ReplayUpload(
            team=team,
            original_filename="report-api.wotbreplay",
            storage_path="storage/replays/report-api.wotbreplay",
            status="processed",
        )
        battle_one = Battle(
            replay_upload=upload,
            battle_started_at=datetime(2026, 4, 14, 20, 0, tzinfo=UTC),
            result="win",
        )
        battle_one.participants = [
            BattleParticipant(
                player=player_a,
                tank_name="Maus",
                damage_dealt=3000,
                kills=2,
                survived=True,
                spots=1,
                result="win",
            ),
            BattleParticipant(
                player=player_b,
                tank_name="Vickers Light",
                damage_dealt=1200,
                kills=0,
                survived=False,
                spots=4,
                result="win",
            ),
        ]
        battle_two = Battle(
            replay_upload=upload,
            battle_started_at=datetime(2026, 4, 15, 20, 0, tzinfo=UTC),
            result="loss",
        )
        battle_two.participants = [
            BattleParticipant(
                player=player_a,
                tank_name="Maus",
                damage_dealt=1000,
                kills=0,
                survived=False,
                spots=0,
                result="loss",
            ),
            BattleParticipant(
                player=player_b,
                tank_name="Vickers Light",
                damage_dealt=2200,
                kills=1,
                survived=True,
                spots=2,
                result="loss",
            ),
        ]
        db.add_all([team, player_a, player_b, upload, battle_one, battle_two])
        db.commit()
        team_id = team.id
        player_a_id = player_a.id
        player_b_id = player_b.id

    def override_get_db() -> Generator[Session]:
        with TestingSessionLocal() as db:
            yield db

    app.dependency_overrides[get_db] = override_get_db

    try:
        with TestingSessionLocal() as db:
            team = db.get(Team, team_id)
            player_a = db.get(Player, player_a_id)
            player_b = db.get(Player, player_b_id)
            assert team is not None
            assert player_a is not None
            assert player_b is not None
            yield TestClient(app), team, player_a, player_b
    finally:
        app.dependency_overrides.clear()


def test_player_stats_endpoint_returns_stats_and_score(report_api_context):
    client, team, player_a, _player_b = report_api_context

    response = client.get(f"/teams/{team.id}/players/{player_a.id}/stats?minimum_battles=2")

    assert response.status_code == 200
    body = response.json()
    assert body["stats"]["nickname"] == "Alpha"
    assert body["stats"]["battles_played"] == 2
    assert body["stats"]["average_damage"] == 2000
    assert body["performance_score"]["score"] == 65.59
    assert body["performance_score"]["meets_minimum_battles"] is True


def test_leaderboard_endpoint_returns_ranked_players(report_api_context):
    client, team, _player_a, _player_b = report_api_context

    response = client.get(f"/teams/{team.id}/leaderboard")

    assert response.status_code == 200
    body = response.json()
    assert {row["stats"]["nickname"] for row in body} == {"Alpha", "Bravo"}
    assert body[0]["performance_score"]["score"] >= body[1]["performance_score"]["score"]


def test_compare_endpoint_accepts_nicknames(report_api_context):
    client, team, _player_a, _player_b = report_api_context

    response = client.get(f"/teams/{team.id}/compare?player_a=Alpha&player_b=Bravo")

    assert response.status_code == 200
    body = response.json()
    assert body["player_a"]["stats"]["nickname"] == "Alpha"
    assert body["player_b"]["stats"]["nickname"] == "Bravo"


def test_latest_report_endpoint_returns_team_summary(report_api_context):
    client, team, _player_a, _player_b = report_api_context

    response = client.get(f"/teams/{team.id}/reports/latest")

    assert response.status_code == 200
    body = response.json()
    assert body["team_stats"]["team_name"] == "Report API Team"
    assert body["team_stats"]["battles_played"] == 2
    assert body["team_stats"]["average_damage"] == 1850
    assert len(body["leaderboard"]) == 2


def test_player_stats_endpoint_returns_404_for_missing_team(report_api_context):
    client, _team, player_a, _player_b = report_api_context

    response = client.get(f"/teams/{uuid4()}/players/{player_a.id}/stats")

    assert response.status_code == 404


def test_player_stats_endpoint_can_include_optional_public_stats(
    report_api_context,
    monkeypatch,
):
    client, team, player_a, _player_b = report_api_context

    class FakeWargamingClient:
        def public_account_summary(self, account_id: str):
            return {
                "account_id": account_id,
                "nickname": "Alpha",
                "total_battles": 1000,
                "win_rate": 0.55,
                "average_damage": 1800.5,
            }

    monkeypatch.setattr(
        "app.api.routes.reports.create_wargaming_client",
        lambda: FakeWargamingClient(),
    )

    response = client.get(
        f"/teams/{team.id}/players/{player_a.id}/stats?include_public=true"
    )

    assert response.status_code == 200
    body = response.json()
    assert body["public_stats"]["account_id"] == "123"
    assert body["public_stats"]["total_battles"] == 1000
    assert body["public_stats"]["average_damage"] == 1800.5
