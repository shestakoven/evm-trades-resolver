import json
import logging
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from web3 import AsyncWeb3

from services.dexes.base.base_dex_client import BaseDexClient
from services.dexes.base.interface import DexClientInterface
from services.dexes.burning_meme.burning_meme import BurningMemeAmm
from services.dexes.canto_dex.canto_dex import CantoDexAmm
from services.dexes.carbondefi.carbondefi import CarbonDeFiAmm
from services.dexes.dmm.dmm import DMMAmm
from services.dexes.dodo.proxy import DODOAmm
from services.dexes.fjord.fjord import FjordLBP
from services.dexes.kyberswap_elastic.kyberswap_elastic import KyberSwapElasticAmm
from services.dexes.meshswap.meshswap import MeshswapAmm
from services.dexes.one_inch.oneinch import OneInchAmm
from services.dexes.pancakeswap_v3.pancakeswap_v3 import PancakeswapV3Amm
from services.dexes.quickswap_v3.quickswap_v3 import QuickswapV3Amm
from services.dexes.solidly.solidly import SolidlyAmm
from services.dexes.sushiswap_bento.sushiswap_bento import SushiSwapBentoAmm
from services.dexes.traderjoe_v2_1.traderjoe_v2_1 import TraderJoeV21Amm
from services.dexes.uniswap_v2.uniswap_v2 import UniswapV2Amm
from services.dexes.uniswap_v3.uniswap_v3 import UniswapV3Amm
from services.dexes.uniswap_v4.uniswap_v4 import UniswapV4Amm
from services.dexes.wombat.wombat import WombatAmm

ABI = Sequence[Mapping[str, Any]]
EventABI = dict[str, Any]
FilePath = str
to_checksum = AsyncWeb3.to_checksum_address


class ContractAdaptersFactory:
    """Creates an instance of an AMM client based on the AMM type."""

    METADATA_FILE_NAME = 'metadata.json'

    # Mapping of namespace to the corresponding adapter class.
    default_adapters: dict[str, type[DexClientInterface]] = {
        'base': BaseDexClient,
        "uniswap_v2": UniswapV2Amm,
        "uniswap_v3": UniswapV3Amm,
        "meshswap": MeshswapAmm,
        "solidly": SolidlyAmm,
        "dmm": DMMAmm,
        "dodo": DODOAmm,
        "dodo_v2": DODOAmm,
        "1inch": OneInchAmm,
        # "curve": CurveAmm,
        # "bancor_v2": BancorV2Amm,
        # "ellipsis": EllipsisAmm,
        # "balancer": BalancerAmm,
        "sushiswap_bento": SushiSwapBentoAmm,
        # "saddle": SaddleAmm,
        # "platypus": PlatypusAmm,
        "kyberswap_elastic": KyberSwapElasticAmm,
        "wombat": WombatAmm,
        "canto_dex": CantoDexAmm,
        "pancakeswap_v3": PancakeswapV3Amm,
        "quickswap_v3": QuickswapV3Amm,
        "traderjoe_v2_1": TraderJoeV21Amm,
        "fjord": FjordLBP,
        "burning_meme": BurningMemeAmm,
        "carbondefi": CarbonDeFiAmm,
        "uniswap_v4": UniswapV4Amm,
    }

    def __init__(self, web3: AsyncWeb3, chain_id: int | None = None):
        self.initiated_adapters: dict[str, DexClientInterface] = {}
        self.web3 = web3
        self.chain_id = chain_id
        self._namespace_by_factory_address: dict[str, str] = {}
        self._factory_address_to_dex_name: dict[str, str] = {}

        self._initiate_adapters()
        self._init_metadata()

    def get_namespace_by_factory(self, factory_address: str) -> str | None:
        return self._namespace_by_factory_address.get(factory_address.lower())

    def get(self, amm_type: str) -> DexClientInterface | None:
        return self.initiated_adapters.get(amm_type)

    def _initiate_adapters(self):
        for contract_type, contract_instance in self.default_adapters.items():
            try:
                self.initiated_adapters[contract_type] = contract_instance(
                    web3=self.web3, chain_id=self.chain_id
                )
            except Exception as e:
                logging.error(f"Failed to initiate adapter for {contract_type}: {e}")

    def _init_metadata(self):
        path = Path(__file__).parent
        for file_path in path.rglob(f'{self.chain_id}/metadata.json'):
            with file_path.open() as f:
                data = json.load(f)
                for metadata in data:
                    for address in metadata['contracts'].values():
                        _address = address.lower()
                        self._namespace_by_factory_address[_address] = metadata['type']
                        self._factory_address_to_dex_name[_address] = metadata['name'].lower()

    def get_dex_name_by_factory_address(self, factory_address: str):
        return self._factory_address_to_dex_name.get(factory_address.lower(), 'unknown')

    def get_dex_client(self, amm_type: str) -> DexClientInterface:
        adapter_instance = self.initiated_adapters.get(amm_type)
        if not adapter_instance:
            raise ValueError(f"Unsupported AMM type: {amm_type}")
        return adapter_instance

    @classmethod
    def get_all_supported_dex_types(cls) -> list[str]:
        return list(cls.default_adapters.keys())
