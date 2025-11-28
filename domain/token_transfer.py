from dataclasses import dataclass
from enum import Enum
from typing import Literal, TypedDict


class TokenStandard(str, Enum):
    ERC20 = 'ERC-20'
    ERC721 = 'ERC-721'
    ERC1155 = 'ERC-1155'


@dataclass(slots=True)
class EthTokenTransfer:
    token_address: str
    from_address: str
    to_address: str
    value: int
    transaction_hash: str
    log_index: int
    block_number: int
    token_standard: TokenStandard
    token_id: int | None = None  # ERC-721, ERC-1155
    operator_address: str | None = None


class EthTokenTransferItem(TypedDict):
    type: str
    token_address: str
    from_address: str
    to_address: str
    value: int
    transaction_hash: str
    log_index: int
    block_number: int
    token_standard: Literal['ERC-20', 'ERC-721', 'ERC-1155']
    token_id: int | None
    operator_address: str | None
