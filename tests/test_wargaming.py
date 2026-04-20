from collections.abc import Generator

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.dependencies import get_db
from app.api.routes.wargaming import get_wargaming_client
from app.db.models import Base, Player
from app.main import app
from app.services.wargaming import WargamingAPIError, WargamingClient, resolve_player_account


def make_client(
    handler: httpx.MockTransport,
    application_id: str = "test-app-id",
) -> WargamingClient:
    return WargamingClient(
        application_id=application_id,
        base_url="https://api.test/wotb",
        cache_ttl_seconds=3600,
        http_client=httpx.Client(transport=handler),
    )


@pytest.fixture
def sqlite_session() -> Generator[Session]:
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    TestingSessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    Base.metadata.create_all(engine)
    with TestingSessionLocal() as db:
        yield db


def test_wargaming_client_fetches_and_caches_account_info():
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        assert request.url.params["application_id"] == "test-app-id"
        return httpx.Response(
            200,
            json={
                "status": "ok",
                "data": {
                    "123": {
                        "account_id": 123,
                        "nickname": "Alpha",
                        "statistics": {
                            "all": {
                                "battles": 10,
                                "wins": 6,
                                "damage_dealt": 18000,
                            }
                        },
                    }
                },
            },
        )

    client = make_client(httpx.MockTransport(handler))

    first = client.public_account_summary("123")
    second = client.public_account_summary("123")

    assert first == second
    assert first["win_rate"] == 0.6
    assert first["average_damage"] == 1800
    assert calls == 1


def test_wargaming_client_requires_application_id():
    client = make_client(
        httpx.MockTransport(lambda _request: httpx.Response(200, json={"status": "ok"})),
        application_id="",
    )

    with pytest.raises(WargamingAPIError, match="WARGAMING_APPLICATION_ID"):
        client.search_accounts("Alpha")


def test_resolve_player_account_stores_account_id(sqlite_session: Session):
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path.endswith("/account/list/")
        return httpx.Response(
            200,
            json={
                "status": "ok",
                "data": [
                    {
                        "nickname": "Alpha",
                        "account_id": 123,
                    }
                ],
            },
        )

    player = Player(nickname="Alpha")
    sqlite_session.add(player)
    sqlite_session.commit()

    resolution = resolve_player_account(
        db=sqlite_session,
        nickname="alpha",
        client=make_client(httpx.MockTransport(handler)),
    )

    stored_player = sqlite_session.scalar(select(Player).where(Player.nickname == "Alpha"))
    assert stored_player is not None
    assert resolution.player.id == stored_player.id
    assert resolution.account_id == "123"
    assert stored_player.wargaming_account_id == "123"


def test_resolve_account_endpoint_returns_player_id(sqlite_session: Session):
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path.endswith("/account/list/")
        return httpx.Response(
            200,
            json={
                "status": "ok",
                "data": [
                    {
                        "nickname": "Bravo",
                        "account_id": 456,
                    }
                ],
            },
        )

    def override_get_db() -> Generator[Session]:
        yield sqlite_session

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_wargaming_client] = lambda: make_client(
        httpx.MockTransport(handler)
    )

    try:
        response = TestClient(app).post("/wargaming/accounts/resolve", json={"nickname": "Bravo"})
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    body = response.json()
    assert body["nickname"] == "Bravo"
    assert body["account_id"] == "456"
    assert sqlite_session.get(Player, body["player_id"]) is not None
