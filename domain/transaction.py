from dataclasses import dataclass
from typing import Any


@dataclass(slots=True)
class EthTransaction:
    hash: Any = None
    nonce: Any = None
    block_hash: Any = None
    block_number: Any = None
    block_timestamp: Any = None
    transaction_index: Any = None
    from_address: Any = None
    to_address: Any = None
    value: Any = None
    gas: Any = None
    gas_price: Any = None
    input: Any = None
    max_fee_per_gas: Any = None
    max_priority_fee_per_gas: Any = None
    transaction_type: Any = None
