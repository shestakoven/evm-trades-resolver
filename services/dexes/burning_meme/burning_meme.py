import json
import logging
from pathlib import Path

from web3 import AsyncWeb3
from web3.exceptions import BadFunctionCallOutput, ContractLogicError

from ethereumetl.domain.receipt_log import ParsedReceiptLog
from ethereumetl.misc.info import INFINITE_PRICE_THRESHOLD
from ethereumetl.service.dex.uniswap_v2.uniswap_v2 import UniswapV2Amm

to_checksum = AsyncWeb3.to_checksum_address


class BurningMemeAmm(UniswapV2Amm):

    POOL_ABI_PATH = "Pool.json"
    MINT_EVENTS = ("Mint",)

    def __init__(self, web3: AsyncWeb3, chain_id: int | None = None, file_path: str = __file__):
        super().__init__(web3, chain_id, file_path)
        pool_abi_path = Path(file_path).parent / self.POOL_ABI_PATH
        abi = json.loads(pool_abi_path.read_text())
        self._w3: AsyncWeb3 = web3
        self.pool_contract = self._w3.eth.contract(abi=abi)

    def resolve_finance_info(
        self, parsed_receipt_log: ParsedReceiptLog, token_scalars: list[int]
    ) -> dict | None:

        def get_reserves(address, block_number) -> list[int]:
            try:
                return self.pool_contract.functions.getReserves().call(
                    {"to": to_checksum(address)},
                    block_identifier=block_number,
                )
            except (TypeError, ContractLogicError, ValueError, BadFunctionCallOutput) as e:
                logging.debug(f"Not found reserves for {parsed_receipt_log.address}. Error: {e}")
                return [0, 0]

        reserves = get_reserves(parsed_receipt_log.address, parsed_receipt_log.block_number)
        if (
            not all(reserves)
            and parsed_receipt_log.parsed_event.get("amount0")
            and parsed_receipt_log.parsed_event.get("amount1")
            and parsed_receipt_log.event_name in self.MINT_EVENTS
        ):
            # probably first mint
            reserves = [
                parsed_receipt_log.parsed_event["amount0"],
                parsed_receipt_log.parsed_event["amount1"],
            ]
        reserve_0 = reserves[0] / token_scalars[0]
        reserve_1 = reserves[1] / token_scalars[1]
        price_1 = parsed_receipt_log.parsed_event.get('price', 0) / token_scalars[1]
        price_0 = 1 / price_1 if price_1 else 0
        if price_0 >= INFINITE_PRICE_THRESHOLD:
            logging.debug(f"Price is infinite for {parsed_receipt_log.address}")
            price_0 = 0
        if price_1 >= INFINITE_PRICE_THRESHOLD:
            logging.debug(f"Price is infinite for {parsed_receipt_log.address}")
            price_1 = 0
        return {
            'reserve_0': reserve_0,
            'reserve_1': reserve_1,
            'price_0': price_0,
            'price_1': price_1,
        }
