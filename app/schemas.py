from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple

from hexbytes import HexBytes
from pydantic import BaseModel, Field

from ethereumetl.domain.dex_pool import EthDexPool
from ethereumetl.domain.dex_trade import EthDexTrade
from ethereumetl.domain.receipt_log import EthReceiptLog, ParsedReceiptLog
from ethereumetl.domain.token import EthToken
from ethereumetl.domain.token_transfer import EthTokenTransfer, TokenStandard


def _normalize_event_value(value: Any) -> Any:
    """Convert Web3/ABI values into JSON-serializable primitives."""
    if isinstance(value, HexBytes):
        return value.hex()
    if isinstance(value, bytes):
        return value.hex()
    if isinstance(value, (list, tuple)):
        return [_normalize_event_value(v) for v in value]
    if isinstance(value, dict):
        return {k: _normalize_event_value(v) for k, v in value.items()}
    return value


class ReceiptLogPayload(BaseModel):
    log_index: int = Field(..., alias="logIndex")
    transaction_hash: str = Field(..., alias="transactionHash")
    block_number: int = Field(..., alias="blockNumber")
    address: str
    data: str
    transaction_index: int = Field(..., alias="transactionIndex")
    topics: List[str] = Field(default_factory=list)
    block_hash: Optional[str] = Field(None, alias="blockHash")

    class Config:
        allow_population_by_field_name = True

    def to_dataclass(self) -> EthReceiptLog:
        return EthReceiptLog(
            log_index=self.log_index,
            transaction_hash=self.transaction_hash,
            block_number=self.block_number,
            address=self.address,
            data=self.data,
            transaction_index=self.transaction_index,
            topics=self.topics,
            block_hash=self.block_hash,
        )


class ParsedReceiptLogPayload(BaseModel):
    transaction_hash: str = Field(..., alias="transactionHash")
    block_number: int = Field(..., alias="blockNumber")
    log_index: int = Field(..., alias="logIndex")
    event_name: str = Field(..., alias="eventName")
    namespaces: Tuple[str, ...]
    address: str
    parsed_event: Dict[str, Any] = Field(..., alias="parsedEvent")

    class Config:
        allow_population_by_field_name = True

    def to_dataclass(self) -> ParsedReceiptLog:
        return ParsedReceiptLog(
            transaction_hash=self.transaction_hash,
            block_number=self.block_number,
            log_index=self.log_index,
            event_name=self.event_name,
            namespaces=self.namespaces,
            address=self.address,
            parsed_event=self.parsed_event,
        )

    @classmethod
    def from_dataclass(cls, parsed_log: ParsedReceiptLog) -> "ParsedReceiptLogPayload":
        return cls(
            transactionHash=parsed_log.transaction_hash,
            blockNumber=parsed_log.block_number,
            logIndex=parsed_log.log_index,
            eventName=parsed_log.event_name,
            namespaces=parsed_log.namespaces,
            address=parsed_log.address,
            parsedEvent=_normalize_event_value(parsed_log.parsed_event),
        )


class DexPoolPayload(BaseModel):
    address: str
    factory_address: str = Field(..., alias="factoryAddress")
    token_addresses: List[str] = Field(..., alias="tokenAddresses")
    fee: int
    lp_token_addresses: List[str] = Field(..., alias="lpTokenAddresses")
    underlying_token_addresses: List[str] = Field(default_factory=list, alias="underlyingTokenAddresses")

    class Config:
        allow_population_by_field_name = True

    def to_dataclass(self) -> EthDexPool:
        return EthDexPool(
            address=self.address,
            factory_address=self.factory_address,
            token_addresses=self.token_addresses,
            fee=self.fee,
            lp_token_addresses=self.lp_token_addresses,
            underlying_token_addresses=self.underlying_token_addresses,
        )

    @classmethod
    def from_dataclass(cls, pool: EthDexPool) -> "DexPoolPayload":
        return cls(
            address=pool.address,
            factoryAddress=pool.factory_address,
            tokenAddresses=pool.token_addresses,
            fee=pool.fee,
            lpTokenAddresses=pool.lp_token_addresses,
            underlyingTokenAddresses=pool.underlying_token_addresses,
        )


class TokenPayload(BaseModel):
    address: str
    symbol: str
    name: str
    decimals: int

    class Config:
        allow_population_by_field_name = True

    def to_dataclass(self) -> EthToken:
        return EthToken(
            address=self.address,
            symbol=self.symbol,
            name=self.name,
            decimals=self.decimals,
        )

    @classmethod
    def from_dataclass(cls, token: EthToken) -> "TokenPayload":
        return cls(
            address=token.address,
            symbol=token.symbol,
            name=token.name,
            decimals=token.decimals,
        )


class TokenTransferPayload(BaseModel):
    token_address: str = Field(..., alias="tokenAddress")
    from_address: str = Field(..., alias="fromAddress")
    to_address: str = Field(..., alias="toAddress")
    value: int
    transaction_hash: str = Field(..., alias="transactionHash")
    log_index: int = Field(..., alias="logIndex")
    block_number: int = Field(..., alias="blockNumber")
    token_standard: TokenStandard = Field(..., alias="tokenStandard")
    token_id: Optional[int] = Field(None, alias="tokenId")
    operator_address: Optional[str] = Field(None, alias="operatorAddress")

    class Config:
        allow_population_by_field_name = True
        use_enum_values = True

    def to_dataclass(self) -> EthTokenTransfer:
        return EthTokenTransfer(
            token_address=self.token_address,
            from_address=self.from_address,
            to_address=self.to_address,
            value=self.value,
            transaction_hash=self.transaction_hash,
            log_index=self.log_index,
            block_number=self.block_number,
            token_standard=TokenStandard(self.token_standard),
            token_id=self.token_id,
            operator_address=self.operator_address,
        )

    @classmethod
    def from_dataclass(cls, transfer: EthTokenTransfer) -> "TokenTransferPayload":
        return cls(
            tokenAddress=transfer.token_address,
            fromAddress=transfer.from_address,
            toAddress=transfer.to_address,
            value=transfer.value,
            transactionHash=transfer.transaction_hash,
            logIndex=transfer.log_index,
            blockNumber=transfer.block_number,
            tokenStandard=transfer.token_standard.value,
            tokenId=transfer.token_id,
            operatorAddress=transfer.operator_address,
        )


class DexTradePayload(BaseModel):
    token_amounts: List[float] = Field(..., alias="tokenAmounts")
    pool_address: str = Field(..., alias="poolAddress")
    transaction_hash: str = Field(..., alias="transactionHash")
    log_index: int = Field(..., alias="logIndex")
    block_number: int = Field(..., alias="blockNumber")
    event_type: str = Field(..., alias="eventType")
    token_reserves: List[float | int] = Field(..., alias="tokenReserves")
    token_prices: List[List[float]] = Field(..., alias="tokenPrices")
    token_addresses: List[str] = Field(..., alias="tokenAddresses")
    lp_token_address: str = Field("", alias="lpTokenAddress")
    amm: str = ""
    wallet_address: str = Field("", alias="walletAddress")

    class Config:
        allow_population_by_field_name = True

    @classmethod
    def from_dataclass(cls, trade: EthDexTrade) -> "DexTradePayload":
        return cls(
            tokenAmounts=trade.token_amounts,
            poolAddress=trade.pool_address,
            transactionHash=trade.transaction_hash,
            logIndex=trade.log_index,
            blockNumber=trade.block_number,
            eventType=trade.event_type,
            tokenReserves=list(trade.token_reserves),
            tokenPrices=list(trade.token_prices),
            tokenAddresses=list(trade.token_addresses),
            lpTokenAddress=trade.lp_token_address,
            amm=trade.amm,
            walletAddress=trade.wallet_address,
        )


class ParseLogRequest(BaseModel):
    chain_id: Optional[int] = Field(None, alias="chainId")
    rpc_url: Optional[str] = Field(None, alias="rpcUrl")
    log: ReceiptLogPayload
    filter_for_events: Optional[List[str]] = Field(None, alias="filterForEvents")

    class Config:
        allow_population_by_field_name = True


class ParseLogResponse(BaseModel):
    parsed_log: Optional[ParsedReceiptLogPayload] = Field(None, alias="parsedLog")

    class Config:
        allow_population_by_field_name = True


class ResolveLogRequest(BaseModel):
    chain_id: Optional[int] = Field(None, alias="chainId")
    rpc_url: Optional[str] = Field(None, alias="rpcUrl")
    parsed_log: ParsedReceiptLogPayload = Field(..., alias="parsedLog")
    dex_pool: DexPoolPayload = Field(..., alias="dexPool")
    tokens_for_pool: List[TokenPayload] = Field(..., alias="tokensForPool")
    transfers_for_transaction: List[TokenTransferPayload] = Field(..., alias="transfersForTransaction")

    class Config:
        allow_population_by_field_name = True


class ResolveLogResponse(BaseModel):
    trade: Optional[DexTradePayload]

    class Config:
        allow_population_by_field_name = True


class ResolveAssetRequest(BaseModel):
    chain_id: Optional[int] = Field(None, alias="chainId")
    rpc_url: Optional[str] = Field(None, alias="rpcUrl")
    parsed_log: ParsedReceiptLogPayload = Field(..., alias="parsedLog")

    class Config:
        allow_population_by_field_name = True


class ResolveAssetResponse(BaseModel):
    dex_pool: Optional[DexPoolPayload] = Field(None, alias="dexPool")

    class Config:
        allow_population_by_field_name = True
