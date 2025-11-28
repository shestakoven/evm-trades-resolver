import itertools
from typing import Any


def hex_to_dec(hex_string):
    if hex_string is None:
        return None
    try:
        return int(hex_string, 16)
    except ValueError:
        return hex_string
    except TypeError:
        return hex_string


def to_int_or_none(val):
    if isinstance(val, int):
        return val
    if val is None or val == '':
        return None
    try:
        return int(val)
    except ValueError:
        return None


def chunk_string(string, length):
    return (string[0 + i: length + i] for i in range(0, len(string), length))


def to_normalized_address(address):
    if address is None or not isinstance(address, str):
        return address
    return address.lower()


def validate_range(range_start_incl, range_end_incl):
    if range_start_incl < 0 or range_end_incl < 0:
        raise ValueError('range_start and range_end must be greater or equal to 0')

    if range_end_incl < range_start_incl:
        raise ValueError('range_end must be greater or equal to range_start')


def is_retriable_error(error_code):
    if error_code is None:
        return False

    if not isinstance(error_code, int):
        return False

    # https://www.jsonrpc.org/specification#error_object
    if error_code == -32603 or (-32000 >= error_code >= -32099):
        return True

    return False


def split_to_batches(start_incl, end_incl, batch_size):
    """start_incl and end_incl are inclusive, the returned batch ranges are also inclusive."""
    for batch_start in range(start_incl, end_incl + 1, batch_size):
        batch_end = min(batch_start + batch_size - 1, end_incl)
        yield batch_start, batch_end


def pairwise(iterable):
    """S -> (s0,s1), (s1,s2), (s2, s3), ..."""
    a, b = itertools.tee(iterable)
    next(b, None)
    return zip(a, b)


def dedup_list_of_dicts(items_list: list) -> list:
    seen = set()
    new_l = []
    for d in items_list:
        t = tuple(d.items())
        if t not in seen:
            seen.add(t)
            new_l.append(d)
    return new_l


def get_default_prices(token_count: int) -> list[list[float]]:
    prices = [[1.0] * token_count for _ in range(token_count)]
    return prices


def get_default_zero_prices(token_count: int) -> list[list[float]]:
    prices = [[0.0] * token_count for _ in range(token_count)]
    return prices


def get_prices_for_two_pool(token0_price: float, token1_price: float):
    prices = get_default_prices(2)
    prices[0][1] = token1_price
    prices[1][0] = token0_price
    return prices


def get_price_matrix_for_price_array(price_array: list) -> list[list[float]]:
    count = len(price_array)
    prices = get_default_prices(count)
    for i in range(count):
        for j in range(count):
            if i == j:
                continue
            prices[i][j] = price_array[j] / price_array[i]
    return prices


class Singleton(type):
    _instances: dict[type, Any] = {}

    def __call__(cls, *args, **kwargs):
        if cls not in cls._instances:
            cls._instances[cls] = super().__call__(*args, **kwargs)
        return cls._instances[cls]
