from functools import lru_cache
from typing import Optional

from pydantic_settings import BaseSettings
from web3 import AsyncWeb3, AsyncHTTPProvider

from services.eth_resolve_log_service import EthResolveLogService


class Settings(BaseSettings):
    eth_rpc_url: str = ...
    chain_id: Optional[int] = None
    http_timeout: int = 10

    model_config = {
        'case_sensitive': False,
    }

@lru_cache()
def get_settings() -> Settings:
    return Settings()


@lru_cache()
def get_web3_cached(rpc_url: str, timeout: int) -> AsyncWeb3:
    provider = AsyncHTTPProvider(rpc_url, request_kwargs={"timeout": timeout})
    return AsyncWeb3(provider)


@lru_cache()
def get_resolve_service_cached(chain_id: int, rpc_url: str, timeout: int) -> EthResolveLogService:
    web3 = get_web3_cached(rpc_url, timeout)
    return EthResolveLogService(web3, chain_id)


def get_resolve_service(
    chain_id: Optional[int] = None,
    rpc_url: Optional[str] = None,
) -> EthResolveLogService:
    settings = get_settings()
    resolved_chain_id = chain_id or settings.chain_id
    resolved_rpc = rpc_url or settings.eth_rpc_url
    if resolved_chain_id is None:
        raise ValueError("chain_id is required either via request payload or CHAIN_ID env")
    return get_resolve_service_cached(resolved_chain_id, resolved_rpc, settings.http_timeout)
