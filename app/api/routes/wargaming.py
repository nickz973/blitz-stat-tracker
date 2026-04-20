from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.dependencies import get_db
from app.services.wargaming import (
    WargamingAPIError,
    WargamingClient,
    create_wargaming_client,
    resolve_player_account,
)

router = APIRouter(prefix="/wargaming", tags=["wargaming"])


class ResolveAccountRequest(BaseModel):
    nickname: str = Field(min_length=1, max_length=120)


class ResolveAccountResponse(BaseModel):
    player_id: str
    nickname: str
    account_id: str


class PublicAccountSummaryResponse(BaseModel):
    account_id: str
    nickname: str | None
    total_battles: int
    win_rate: float
    average_damage: float
    raw: dict[str, Any]


class VehicleStatsResponse(BaseModel):
    account_id: str
    vehicles: list[dict[str, Any]]


def get_wargaming_client() -> WargamingClient:
    return create_wargaming_client()


def wargaming_http_error(error: WargamingAPIError) -> HTTPException:
    message = str(error)
    if "not configured" in message:
        return HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=message)
    if message.startswith("No Wargaming account found"):
        return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=message)
    return HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=message)


@router.post("/accounts/resolve", response_model=ResolveAccountResponse)
def resolve_account(
    payload: ResolveAccountRequest,
    db: Annotated[Session, Depends(get_db)],
    client: Annotated[WargamingClient, Depends(get_wargaming_client)],
) -> ResolveAccountResponse:
    try:
        resolution = resolve_player_account(db=db, nickname=payload.nickname, client=client)
    except WargamingAPIError as error:
        raise wargaming_http_error(error) from error

    return ResolveAccountResponse(
        player_id=resolution.player.id,
        nickname=resolution.nickname,
        account_id=resolution.account_id,
    )


@router.get("/accounts/{account_id}", response_model=PublicAccountSummaryResponse)
def account_summary(
    account_id: str,
    client: Annotated[WargamingClient, Depends(get_wargaming_client)],
) -> PublicAccountSummaryResponse:
    try:
        return PublicAccountSummaryResponse(**client.public_account_summary(account_id))
    except WargamingAPIError as error:
        raise wargaming_http_error(error) from error


@router.get("/accounts/{account_id}/vehicles", response_model=VehicleStatsResponse)
def vehicle_stats(
    account_id: str,
    client: Annotated[WargamingClient, Depends(get_wargaming_client)],
) -> VehicleStatsResponse:
    try:
        vehicles = client.get_vehicle_stats(account_id)
    except WargamingAPIError as error:
        raise wargaming_http_error(error) from error
    return VehicleStatsResponse(account_id=account_id, vehicles=vehicles)
