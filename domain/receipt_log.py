from dataclasses import dataclass, field
from typing import Any


@dataclass(slots=True)
class EthReceiptLog:
    log_index: int
    transaction_hash: str
    block_number: int
    address: str
    data: str
    transaction_index: int
    topics: list[str] = field(default_factory=list)
    block_hash: str | None = None


@dataclass(slots=True)
class ParsedReceiptLog:
    transaction_hash: str
    block_number: int
    log_index: int
    event_name: str
    namespaces: tuple[str]
    address: str
    parsed_event: dict[str, Any]
