import json
import logging
from collections.abc import Callable
from functools import lru_cache
from pathlib import Path
from typing import Literal

import requests
from web3 import AsyncWeb3
from web3.exceptions import BadFunctionCallOutput, ContractLogicError

from services.dexes.base.base_dex_client import BaseDexClient

logs = logging.getLogger(__name__)
to_checksum = AsyncWeb3.to_checksum_address

TICK_BASE = 1.0001
MIN_TICK = -887272
MAX_TICK = -MIN_TICK
MIN_SQRT_RATIO = 4295128739
MAX_SQRT_RATIO = 1461446703485210103287273052203988822378723970342


class UniswapV4Amm(BaseDexClient):

    def __init__(self, web3: AsyncWeb3, chain_id: int | None = None, file_path: str = __file__):
        super().__init__(web3, chain_id, file_path)
        pool_manager_abi_path = Path(file_path).parent / "PoolManager.json"
        state_view_abi_path = Path(file_path).parent / "StateView.json"
        with open(Path(file_path).parent / "deploys" / str(chain_id) / "metadata.json") as f:
            metadata = json.load(f)
        self.dex_registry = {}
        for dex in metadata:
            self.dex_registry[dex["contracts"]["PoolManager"].lower()] = dex
        self.pool_manager_contract = self._initiate_contract(pool_manager_abi_path)
        self.state_view_contract = self._initiate_contract(abi_path=state_view_abi_path)

    @property
    def event_resolver(self):
        return {
            'Swap': self.get_swap_from_swap_event,
            'Burn': self.get_burn_from_event,
            'Mint': self.get_mint_from_event,
        }

    def resolve_asset_from_log(self, parsed_log: ParsedReceiptLog) -> EthDexPool | None:
        pool_address = f'0x{parsed_log.parsed_event["id"].hex().lower()}'
        logs.debug(f"Resolving pool addresses for {pool_address}")
        pool_manager_address = parsed_log.address
        tokens_addresses = self.get_tokens_addresses_for_pool(pool_address)
        if not tokens_addresses:
            return None
        fee = self.get_lp_fee(pool_address, pool_manager_address)
        return EthDexPool(
            address=pool_address,
            token_addresses=[token.lower() for token in tokens_addresses],
            fee=fee if fee < 65535 else 65535,  # UINT16_MAX
            factory_address=pool_manager_address.lower(),
            lp_token_addresses=[],
        )

    def resolve_receipt_log(
        self,
        parsed_receipt_log: ParsedReceiptLog,
        dex_pool: EthDexPool | None = None,
        tokens_for_pool: list[EthToken] | None = None,
        transfers_for_transaction: list[EthTokenTransfer] | None = None,
    ) -> EthDexTrade | None:
        logging.debug(f"Resolving receipt log {parsed_receipt_log}")
        if not dex_pool or not tokens_for_pool:
            return None
        event_name = parsed_receipt_log.event_name
        if not self.event_resolver.get(event_name):
            logging.debug(f"Event {event_name} not found in resolver")
            return None
        token_scalars = self._get_token_scalars(tokens_for_pool, dex_pool)
        resolve_func: Callable = self.event_resolver[event_name]
        parsed_receipt_log.parsed_event = self.normalize_event(
            self._get_events_abi(self.pool_manager_contract, event_name)['inputs'],
            parsed_receipt_log.parsed_event,
        )
        try:
            finance_info = self._resolve_finance_info(parsed_receipt_log, dex_pool, token_scalars)
        except (ValueError, TypeError, BadFunctionCallOutput, ContractLogicError) as e:
            logging.debug(f"Finance info not found for {parsed_receipt_log}: {e}")
            finance_info = {
                'reserve_0': 0,
                'reserve_1': 0,
                'price_0': 0,
                'price_1': 0,
            }
        try:
            resolved_log = resolve_func(parsed_receipt_log, dex_pool, finance_info, token_scalars)
        except (ValueError, TypeError, KeyError, BadFunctionCallOutput, ContractLogicError) as e:
            logging.debug(f"Resolved log not found for {parsed_receipt_log}: {e}")
            resolved_log = None
        logging.debug(f"Resolved receipt log {resolved_log}")
        return resolved_log

    def _resolve_finance_info(
        self,
        parsed_receipt_log,
        dex_pool: EthDexPool,
        token_scalars: list[int],
    ):
        parsed_event = parsed_receipt_log.parsed_event
        sqrt_price_x96 = parsed_event.get("sqrtPriceX96")
        if not sqrt_price_x96:
            slot0 = self.get_slot0(dex_pool.address, parsed_receipt_log.address)
            sqrt_price_x96 = slot0["sqrtPriceX96"]
            if sqrt_price_x96 < MIN_SQRT_RATIO or sqrt_price_x96 > MAX_SQRT_RATIO:
                raise ValueError(f"Invalid sqrt price {sqrt_price_x96}")

        token0_price = self.calculate_token0_price_from_sqrt_price_x96(
            sqrt_price_x96, token_scalars
        )
        token1_price = 1 / token0_price

        reserves = []
        for idx, token in enumerate(dex_pool.token_addresses):
            reserve = self._get_balance_of(
                token, dex_pool.address, parsed_receipt_log.block_number
            )
            if reserve:
                reserves.append(reserve / token_scalars[idx])
            else:
                reserves.append(0)
        finance_info = {
            'reserve_0': reserves[0],
            'reserve_1': reserves[1],
            'price_0': token0_price,
            'price_1': token1_price,
        }
        return finance_info

    @staticmethod
    def _get_token_scalars(tokens_for_pool, dex_pool: EthDexPool):
        token_scalars = []
        for token_address in dex_pool.token_addresses:
            token = next(
                (token for token in tokens_for_pool if token.address == token_address), None
            )
            if not token:
                logging.debug(f"Token {token_address} not found in tokens")
                return None
            token_scalars.append(10**token.decimals)
        return token_scalars

    @staticmethod
    def get_swap_from_swap_event(
        parsed_receipt_log: ParsedReceiptLog,
        base_pool: EthDexPool,
        finance_info: dict,
        token_scalars: list[int],
    ):
        parsed_event = parsed_receipt_log.parsed_event
        swap = EthDexTrade(
            pool_address=base_pool.address,
            token_amounts=[
                parsed_event["amount0"] / token_scalars[0],
                parsed_event["amount1"] / token_scalars[1],
            ],
            transaction_hash=parsed_receipt_log.transaction_hash,
            log_index=parsed_receipt_log.log_index,
            block_number=parsed_receipt_log.block_number,
            event_type='swap',
            token_reserves=[finance_info['reserve_0'], finance_info['reserve_1']],
            token_prices=get_prices_for_two_pool(finance_info['price_0'], finance_info['price_1']),
            token_addresses=base_pool.token_addresses,
        )
        return swap

    @staticmethod
    def get_burn_from_event(
        parsed_receipt_log: ParsedReceiptLog,
        base_pool: EthDexPool,
        finance_info: dict,
        token_scalars: list[int],
    ):
        parsed_event = parsed_receipt_log.parsed_event
        burn = EthDexTrade(
            pool_address=base_pool.address,
            token_amounts=[
                parsed_event["amount0"] / token_scalars[0],
                parsed_event["amount1"] / token_scalars[1],
            ],
            transaction_hash=parsed_receipt_log.transaction_hash,
            log_index=parsed_receipt_log.log_index,
            block_number=parsed_receipt_log.block_number,
            event_type='burn',
            token_reserves=[finance_info['reserve_0'], finance_info['reserve_1']],
            token_prices=get_prices_for_two_pool(finance_info['price_0'], finance_info['price_1']),
            token_addresses=base_pool.token_addresses,
        )
        return burn

    @staticmethod
    def get_mint_from_event(
        parsed_receipt_log: ParsedReceiptLog,
        base_pool: EthDexPool,
        finance_info: dict,
        token_scalars: list[int],
    ):
        parsed_event = parsed_receipt_log.parsed_event
        mint = EthDexTrade(
            pool_address=base_pool.address,
            token_amounts=[
                parsed_event["amount0"] / token_scalars[0],
                parsed_event["amount1"] / token_scalars[1],
            ],
            transaction_hash=parsed_receipt_log.transaction_hash,
            log_index=parsed_receipt_log.log_index,
            block_number=parsed_receipt_log.block_number,
            event_type='mint',
            token_reserves=[finance_info['reserve_0'], finance_info['reserve_1']],
            token_prices=get_prices_for_two_pool(finance_info['price_0'], finance_info['price_1']),
            token_addresses=base_pool.token_addresses,
        )
        return mint

    @lru_cache(maxsize=128)
    def get_slot0(
        self,
        pool_address: str,
        pool_manager_address,
        block_identifier: Literal['latest'] | int = "latest",
    ):
        state_view_address = self.dex_registry[pool_manager_address.lower()]["contracts"][
            "StateView"
        ]
        values = self.state_view_contract.functions.slot0(pool_address).call(
            {"to": to_checksum(state_view_address)}, block_identifier
        )
        names = [
            "sqrtPriceX96",
            "tick",
            "protocolFee",
            "lpFee",
        ]
        return dict(zip(names, values))

    @lru_cache(maxsize=1024)
    def get_tokens_addresses_for_pool(self, pool_address: str) -> list | None:
        chain_id_to_subgraph = {
            1: "DiYPVdygkfjDWhbxGSqAQxwBKmfKnkWQojqeM2rkLb3G",
            8453: "HNCFA9TyBqpo5qpe6QreQABAA1kV8g46mhkCcicu6v2R",
            42161: "G5TsTKNi8yhPSV7kycaE23oWbqv9zzNqR49FoEQjzq1r",
            56: "2qQpC8inZPZL4tYfRQPFGZhsE8mYzE67n5z3Yf5uuKMu",
            137: "CwpebM66AH5uqS5sreKij8yEkkPcHvmyEs7EwFtdM5ND",
            10: "6RBtsmGUYfeLeZsYyxyKSUiaA6WpuC69shMEQ1Cfuj9u",
            43114: "49JxRo9FGxWpSf5Y5GKQPj5NUpX2HhpoZHpGzNEWQZjq",
        }
        resp = requests.post(
            f"https://gateway.thegraph.com/api/subgraphs/id/{chain_id_to_subgraph[self.chain_id]}",
            json={
                "query": """
                query getTokens($poolAddress: String!) {
                    pools(where: { id: $poolAddress }) {
                        token0 {
                            id
                        }
                        token1 {
                            id
                        }
                    }
                }
                """,
                "variables": {"poolAddress": pool_address},
            },
            headers={
                "Content-Type": "application/json",
                "Accept": "application/json",
                "Authorization": "Bearer 295921fd111f5060b35d5c8be50139cb",
            },
        )
        if resp.status_code != 200:
            logs.debug(f"Error getting tokens for pool {pool_address}: {resp.text}")
            return None
        data = resp.json()
        if not data.get("data"):
            logs.debug(f"Error getting tokens for pool {pool_address}: {data}")
            return None
        # Replace 0x000... with wrapped token address
        token0 = data["data"]["pools"][0]["token0"]["id"]
        if token0.lower() == "0x0000000000000000000000000000000000000000":
            token0 = self.chain_config['native_token']['address']
        token1 = data["data"]["pools"][0]["token1"]["id"]
        if token1.lower() in "0x0000000000000000000000000000000000000000":
            token1 = self.chain_config['native_token']['address']
        return [token0, token1]

    @staticmethod
    def calculate_token0_price_from_sqrt_price_x96(
        sqrt_price_x96: int, token_decimals_scalars: list[int]
    ) -> float:
        # TODO: failing with point in some cases, check
        token_scalars_diff = token_decimals_scalars[1] / token_decimals_scalars[0]
        price = ((sqrt_price_x96**2) / (2**192)) / token_scalars_diff
        return price

    @lru_cache(maxsize=128)
    def get_lp_fee(
        self,
        pool_address,
        pool_manager_address,
        block_identifier: Literal['latest'] | int = "latest",
    ):
        state_view_address = self.dex_registry[pool_manager_address]["contracts"]["StateView"]
        slot0 = self.state_view_contract.functions.getSlot0(pool_address).call(
            {"to": to_checksum(state_view_address)}, block_identifier
        )
        return slot0[3]
