from dataclasses import dataclass, field

from domain.transaction import EthTransaction


@dataclass(slots=True)
class EthBlock:
    number: int
    hash: str
    parent_hash: str
    nonce: str
    sha3_uncles: str
    logs_bloom: str
    transactions_root: str
    state_root: str
    receipts_root: str
    miner: str
    difficulty: int
    total_difficulty: int
    size: int
    extra_data: str
    gas_limit: int
    gas_used: int
    timestamp: int
    transactions: list[EthTransaction] = field(default_factory=list)
    transaction_count: int = 0
    base_fee_per_gas: int = 0
