import logging

from web3 import AsyncWeb3

from ethereumetl.service.dex.uniswap_v3.uniswap_v3 import UniswapV3Amm

logs = logging.getLogger(__name__)
to_checksum = AsyncWeb3.to_checksum_address

TICK_BASE = 1.0001
MIN_TICK = -887272
MAX_TICK = -MIN_TICK
MIN_SQRT_RATIO = 4295128739
MAX_SQRT_RATIO = 1461446703485210103287273052203988822378723970342


class PancakeswapV3Amm(UniswapV3Amm): ...
