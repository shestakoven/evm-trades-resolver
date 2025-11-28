from dataclasses import dataclass


@dataclass(slots=True)
class EthToken:
    address: str
    symbol: str
    name: str
    decimals: int
