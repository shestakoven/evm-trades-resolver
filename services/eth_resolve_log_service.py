import json
import logging
from collections import OrderedDict, defaultdict
from collections.abc import Mapping, Sequence
from functools import lru_cache
from pathlib import Path
from typing import Any, List, Dict

from eth_utils import event_abi_to_log_topic, to_hex
from eth_utils.abi import abi_to_signature
from hexbytes import HexBytes
from web3 import AsyncWeb3
from web3.exceptions import LogTopicError, MismatchedABI

from domain.dex_pool import EthDexPool
from domain.dex_trade import EthDexTrade
from domain.receipt_log import EthReceiptLog, ParsedReceiptLog
from domain.token import EthToken
from domain.token_transfer import EthTokenTransfer
from services.dexes.dex_client_factory import ContractAdaptersFactory

logger = logging.getLogger('eth_pool_service')

ABI = Sequence[Mapping[str, Any]]
EventABI = dict[str, Any]
FilePath = str
to_checksum = AsyncWeb3.to_checksum_address


class EthResolveLogService:
    def __init__(self, web3, chain_id):
        self._web3: AsyncWeb3 = web3
        self._chain_id = chain_id
        self._events_inventory = {}
        self._dex_client_factory = ContractAdaptersFactory(self._web3, self._chain_id)
        self._possible_dex_types = self._dex_client_factory.get_all_supported_dex_types()
        self._hex_cache: Dict[str, HexBytes] = {}
        self._input_names_cache: Dict[str, List[str]] = {}
        self.__initiate_events_inventory()

    def __initiate_events_inventory(self):
        events_inventory: dict[tuple[str, int], dict[str, Any]] = defaultdict()

        def read_event_abis():
            abi_dir = Path(__file__).parent / 'dex'
            assert abi_dir.is_dir()

            for file_path in abi_dir.rglob('*.json'):
                with file_path.open() as f:
                    data = json.load(f)

                assert isinstance(data, list)

                rel_path = file_path.relative_to(abi_dir)
                yield str(rel_path), data

        def get_event_abis_with_file_paths(abis):
            for file_path_, abi_objects in abis:
                for abi_object in abi_objects:
                    match abi_object:
                        case {
                            "anonymous": False,
                            "type": "event",
                            "name": str(),
                            "inputs": list(),
                        }:
                            yield file_path_, abi_object

        event_abis = get_event_abis_with_file_paths(read_event_abis())
        self.initialized_events_inventory = {}

        for file_path, event_abi in event_abis:
            parent_path, file_name = Path(file_path).parent, Path(file_path).name
            event_signature_hash = to_hex(event_abi_to_log_topic(event_abi)).casefold()
            event_topic_count = sum(1 for i in event_abi['inputs'] if i['indexed']) + 1
            sighash_topic_count = (event_signature_hash, event_topic_count)
            
            # Pre-compute input names
            input_names = [i['name'] for i in event_abi['inputs']]
            self._input_names_cache[event_abi['name']] = input_names
            
            if events_inventory.get(sighash_topic_count):
                events_inventory[sighash_topic_count]['namespaces'].add(str(parent_path))
                events_inventory[sighash_topic_count]['contract_name'].add(str(file_name[:-5]))
                events_inventory[sighash_topic_count]['event_abi_by_namespace'][
                    str(parent_path)
                ] = event_abi
                continue
                
            contract = self._web3.eth.contract(abi=[event_abi])
            events_inventory[(event_signature_hash, event_topic_count)] = {
                'event_signature': abi_to_signature(event_abi),
                'event_name': event_abi['name'],
                'namespaces': {str(parent_path)},
                'contract_name': {file_name[:-5]},
                'event_abi_json': event_abi,
                'event_abi_by_namespace': {str(parent_path): event_abi},
                'contract': contract,
                'input_names': input_names,  # Store pre-computed input names
            }
            self.initialized_events_inventory[contract] = {
                event_abi['name']: getattr(contract.events, event_abi['name'])()
            }

        self.events_inventory = events_inventory

    def _get_event_inventory_for_log(self, log: EthReceiptLog) -> dict | None:
        if not log.topics:
            return None
        sighash_with_topics_count = (log.topics[0], len(log.topics))
        event: dict | None = self.events_inventory.get(sighash_with_topics_count, None)
        return event

    @lru_cache(maxsize=100000)
    def _get_hex_bytes(self, value: str) -> HexBytes:
        return HexBytes(value)

    def _to_hex_log(self, receipt_log: EthReceiptLog):
        return {
            "address": to_checksum(receipt_log.address),
            "topics": [self._get_hex_bytes(topic) for topic in receipt_log.topics],
            "data": self._get_hex_bytes(receipt_log.data),
            "blockNumber": receipt_log.block_number,
            "transactionHash": self._get_hex_bytes(receipt_log.transaction_hash),
            "transactionIndex": receipt_log.transaction_index,
            "blockHash": self._get_hex_bytes(receipt_log.block_hash) if receipt_log.block_hash else None,
            "logIndex": receipt_log.log_index,
        }

    def parse_logs_batch(
        self, logs: List[EthReceiptLog], filter_for_events: list[str] | None = None
    ) -> List[ParsedReceiptLog | None]:
        """Parse multiple logs in batch for better performance."""
        results = []
        for log in logs:
            results.append(self.parse_log(log, filter_for_events))
        return results

    def parse_log(
        self, log: EthReceiptLog, filter_for_events: list[str] | None = None
    ) -> ParsedReceiptLog | None:
        event = self._get_event_inventory_for_log(log)
        if not event:
            return None
        if filter_for_events and event['event_name'] not in filter_for_events:
            return None

        contract = event['contract']
        event_name = event['event_name']
        try:
            event_abi = self.initialized_events_inventory[contract].get(event_name)
            if not event_abi:
                return None
            parsed_event = event_abi.process_log(self._to_hex_log(log))
            # Use pre-computed input names
            input_names = event['input_names']
            ordered_args = OrderedDict((name, parsed_event.args[name]) for name in input_names)
        except (MismatchedABI, LogTopicError, TypeError) as e:
            logger.warning(f"Failed to parse event: {e}")
            return None

        return ParsedReceiptLog(
            transaction_hash=log.transaction_hash,
            block_number=log.block_number,
            log_index=log.log_index,
            event_name=event_name,
            namespaces=event['namespaces'],
            address=log.address,
            parsed_event=ordered_args,
        )

    def resolve_log(
        self,
        parsed_log: ParsedReceiptLog,
        dex_pool: EthDexPool,
        tokens_for_pool: list[EthToken],
        transfers_for_transaction: list[EthTokenTransfer],
    ) -> EthDexTrade | None:
        namespace = self._dex_client_factory.get_namespace_by_factory(dex_pool.factory_address)
        if namespace and self._dex_client_factory.get(namespace):
            namespaces = (namespace,)
        else:
            namespaces = parsed_log.namespaces

        for namespace in namespaces:
            dex_client = self._dex_client_factory.get(namespace)
            if not dex_client:
                logger.debug(f"Failed to get dex client for namespace: {namespace}")
                continue
            try:
                resolved_log = dex_client.resolve_receipt_log(
                    parsed_receipt_log=parsed_log,
                    dex_pool=dex_pool,
                    tokens_for_pool=tokens_for_pool,
                    transfers_for_transaction=transfers_for_transaction,
                )
            except Exception as e:
                logger.info(f"Failed to resolve log: {e}", exc_info=True)
                continue
            if resolved_log:
                resolved_log.amm = self._dex_client_factory.get_dex_name_by_factory_address(
                    dex_pool.factory_address
                )
                return resolved_log
        return None

    def resolve_asset_from_log(self, parsed_log: ParsedReceiptLog) -> EthDexPool | None:
        for namespace in parsed_log.namespaces:
            dex_client = self._dex_client_factory.initiated_adapters.get(namespace)
            if not dex_client:
                logger.debug(f"Failed to get dex client for namespace: {namespace}")
                continue
            try:
                asset = dex_client.resolve_asset_from_log(parsed_log)
            except Exception as e:
                logger.error(f"Failed to resolve asset from log: {e}", exc_info=True)
                continue
            if asset:
                return asset
        return None
