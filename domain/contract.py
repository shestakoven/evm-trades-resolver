from dataclasses import dataclass, field
from typing import Any


@dataclass(slots=True)
class EthContract:
    address: str
    bytecode: Any
    is_erc20: bool = False
    is_erc721: bool = False
    function_sighashes: list[Any] = field(default_factory=list)
    block_number: int = 0
