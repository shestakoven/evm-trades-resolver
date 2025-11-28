from dataclasses import dataclass, field
from typing import Any

from domain.receipt_log import EthReceiptLog


@dataclass(slots=True)
class EthReceipt:
    transaction_hash: str | None
    transaction_index: int | None
    block_hash: str | None
    block_number: int
    cumulative_gas_used: int
    gas_used: int
    contract_address: str
    root: Any
    status: Any
    effective_gas_price: Any
    logs: list[EthReceiptLog] = field(default_factory=list)
