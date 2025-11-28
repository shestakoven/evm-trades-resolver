import logging

from fastapi import APIRouter

from dependencies import get_resolve_service
from schemas import (
    DexPoolPayload,
    DexTradePayload,
    ParseLogRequest,
    ParseLogResponse,
    ParsedReceiptLogPayload,
    ResolveAssetRequest,
    ResolveAssetResponse,
    ResolveLogRequest,
    ResolveLogResponse,
)

logger = logging.getLogger(__name__)
router = APIRouter()


@router.post("/parse-log", response_model=ParseLogResponse)
async def parse_log(
        payload: ParseLogRequest,
):
    resolver = get_resolve_service(payload.chain_id, payload.rpc_url)
    parsed = resolver.parse_log(payload.log.to_dataclass(), payload.filter_for_events)
    if not parsed:
        return ParseLogResponse(parsedLog=None)
    return ParseLogResponse(parsedLog=ParsedReceiptLogPayload.from_dataclass(parsed))


@router.post("/resolve-log", response_model=ResolveLogResponse)
async def resolve_log(
        payload: ResolveLogRequest,
):
    resolver = get_resolve_service(payload.chain_id, payload.rpc_url)
    parsed_log = payload.parsed_log.to_dataclass()
    dex_pool = payload.dex_pool.to_dataclass()
    tokens_for_pool = [token.to_dataclass() for token in payload.tokens_for_pool]
    transfers_for_tx = [transfer.to_dataclass() for transfer in payload.transfers_for_transaction]

    trade = resolver.resolve_log(
        parsed_log=parsed_log,
        dex_pool=dex_pool,
        tokens_for_pool=tokens_for_pool,
        transfers_for_transaction=transfers_for_tx,
    )
    if not trade:
        return ResolveLogResponse(trade=None)
    return ResolveLogResponse(trade=DexTradePayload.from_dataclass(trade))


@router.post("/resolve-asset", response_model=ResolveAssetResponse)
async def resolve_asset(
        payload: ResolveAssetRequest,
):
    resolver = get_resolve_service(payload.chain_id, payload.rpc_url)
    parsed_log = payload.parsed_log.to_dataclass()
    dex_pool = resolver.resolve_asset_from_log(parsed_log)
    if not dex_pool:
        return ResolveAssetResponse(dexPool=None)
    return ResolveAssetResponse(dexPool=DexPoolPayload.from_dataclass(dex_pool))
