"""Binary search, written by hand (procedural paradigm).

Used for two look-ups on sorted data:

* the congestion band for a time of day (``CONGESTION_BANDS`` start hours), and
* the replay timeline - which recorded event is current at a chosen time.

Complexity: O(log n) comparisons, against O(n) for a linear scan.
Reference: Cormen et al. (2022) ch. 2; checked against ``bisect`` in BS-04.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any, Protocol, TypeVar


class _Comparable(Protocol):
    def __lt__(self, other: Any, /) -> bool: ...


T = TypeVar("T", bound=_Comparable)


def lower_bound(items: Sequence[T], target: T) -> int:
    """Return the first index whose item is not less than ``target``.

    If every item is smaller, ``len(items)`` is returned (the insertion point).
    Equivalent to ``bisect.bisect_left``.
    """
    low, high = 0, len(items)
    while low < high:  # invariant: answer lies in [low, high]
        mid = (low + high) // 2
        if items[mid] < target:
            low = mid + 1  # answer is to the right of mid
        else:
            high = mid  # mid could be the answer
    return low


def upper_bound(items: Sequence[T], target: T) -> int:
    """Return the first index whose item is greater than ``target``.

    Equivalent to ``bisect.bisect_right``.
    """
    low, high = 0, len(items)
    while low < high:
        mid = (low + high) // 2
        if target < items[mid]:
            high = mid
        else:
            low = mid + 1
    return low


def floor_index(items: Sequence[T], target: T) -> int:
    """Return the index of the last item that is <= ``target``, or -1 if none.

    This answers "which band (or event) is in force at this moment?".
    """
    return upper_bound(items, target) - 1
