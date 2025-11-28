from dataclasses import dataclass, field


@dataclass(slots=True)
class EthDexPool:
    address: str
    factory_address: str
    token_addresses: list[str]
    fee: int
    lp_token_addresses: list[str]
    underlying_token_addresses: list[str] = field(default_factory=lambda: [])
