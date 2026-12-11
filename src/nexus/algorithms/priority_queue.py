r"""Priority queues written by hand: an indexed binary min-heap and two baselines.

``BinaryHeap`` is the queue used for incidents and for the open set of Dijkstra
and A*. It is *indexed*: a dictionary remembers where each key sits in the
array, so a key's priority can be changed in O(log n) ("decrease-key"), which
priority aging and Dijkstra both need.

``FifoQueue`` (version V1 of NEXUS) and ``SortedListQueue`` (the alternative
compared in experiment E2) expose the same interface so they can be swapped in.

| Operation         | BinaryHeap | SortedListQueue | FifoQueue |
|-------------------|------------|-----------------|-----------|
| push              | O(log n)   | O(n)            | O(1)      |
| pop (best)        | O(log n)   | O(n) shift      | O(1)*     |
| update priority   | O(log n)   | O(n)            | O(1)*     |

\\* FIFO ignores priority entirely - which is exactly its weakness.
Reference: Cormen et al. (2022) ch. 6 (heaps).
"""

from __future__ import annotations

from collections import deque
from collections.abc import Hashable
from typing import Any, Generic, TypeVar

from nexus.algorithms.search import lower_bound

K = TypeVar("K", bound=Hashable)

# An entry is (priority, sequence, key). Comparing tuples compares priority
# first; the ever-increasing sequence number breaks ties in arrival order,
# which makes the heap *stable* (PQ-02) and its output deterministic.
_Entry = tuple[Any, int, Any]


class BinaryHeap(Generic[K]):
    """Indexed binary min-heap: the smallest priority is popped first."""

    def __init__(self) -> None:
        self._heap: list[_Entry] = []
        self._index: dict[K, int] = {}  # key -> position in self._heap
        self._counter = 0

    # -------------------------------------------------------------- public API
    def push(self, key: K, priority: Any) -> None:
        """Insert ``key``; if it is already queued its priority is updated."""
        if key in self._index:
            self.update(key, priority)
            return
        self._heap.append((priority, self._counter, key))
        self._counter += 1
        self._index[key] = len(self._heap) - 1
        self._sift_up(len(self._heap) - 1)

    def pop(self) -> tuple[K, Any]:
        """Remove and return ``(key, priority)`` with the smallest priority."""
        if not self._heap:
            raise IndexError("pop from an empty priority queue")
        self._swap(0, len(self._heap) - 1)
        priority, _, key = self._heap.pop()
        del self._index[key]
        if self._heap:
            self._sift_down(0)
        return key, priority

    def peek(self) -> tuple[K, Any]:
        """Return ``(key, priority)`` with the smallest priority without removing it."""
        if not self._heap:
            raise IndexError("peek at an empty priority queue")
        priority, _, key = self._heap[0]
        return key, priority

    def update(self, key: K, priority: Any) -> None:
        """Change the priority of a queued key and restore the heap order."""
        i = self._index[key]
        _, seq, _ = self._heap[i]
        self._heap[i] = (priority, seq, key)
        # The new priority may be smaller or larger: try both directions.
        self._sift_up(i)
        self._sift_down(self._index[key])

    def remove(self, key: K) -> None:
        """Remove a queued key wherever it is in the heap."""
        i = self._index[key]
        last = len(self._heap) - 1
        self._swap(i, last)
        self._heap.pop()
        del self._index[key]
        if i < len(self._heap):
            moved_key = self._heap[i][2]  # the former last entry now sits at i
            self._sift_up(i)
            self._sift_down(self._index[moved_key])

    def priority_of(self, key: K) -> Any:
        """Return the current priority of a queued key."""
        return self._heap[self._index[key]][0]

    def keys_in_order(self) -> list[K]:
        """Return all keys from best to worst without changing the queue (O(n log n))."""
        return [key for _, _, key in sorted(self._heap)]

    def __contains__(self, key: object) -> bool:
        return key in self._index

    def __len__(self) -> int:
        return len(self._heap)

    def __bool__(self) -> bool:
        return bool(self._heap)

    def is_valid(self) -> bool:
        """Check the heap invariant: every parent <= its children (used in tests)."""
        n = len(self._heap)
        for i in range(n):
            for child in (2 * i + 1, 2 * i + 2):
                if child < n and self._heap[child][:2] < self._heap[i][:2]:
                    return False
        return all(self._heap[pos][2] == key for key, pos in self._index.items())

    # -------------------------------------------------------------- internals
    def _sift_up(self, i: int) -> None:
        """Move entry ``i`` up while it is smaller than its parent."""
        while i > 0:
            parent = (i - 1) // 2
            if self._heap[i][:2] < self._heap[parent][:2]:
                self._swap(i, parent)
                i = parent
            else:
                break

    def _sift_down(self, i: int) -> None:
        """Move entry ``i`` down while a child is smaller."""
        n = len(self._heap)
        while True:
            smallest = i
            for child in (2 * i + 1, 2 * i + 2):
                if child < n and self._heap[child][:2] < self._heap[smallest][:2]:
                    smallest = child
            if smallest == i:
                return
            self._swap(i, smallest)
            i = smallest

    def _swap(self, i: int, j: int) -> None:
        self._heap[i], self._heap[j] = self._heap[j], self._heap[i]
        self._index[self._heap[i][2]] = i
        self._index[self._heap[j][2]] = j


class FifoQueue(Generic[K]):
    """First-in-first-out queue with the heap's interface (V1 baseline)."""

    def __init__(self) -> None:
        self._items: deque[tuple[K, Any]] = deque()

    def push(self, key: K, priority: Any) -> None:
        """Append to the back; the priority is stored but never used for ordering."""
        if key in self:
            return
        self._items.append((key, priority))

    def pop(self) -> tuple[K, Any]:
        """Remove and return the oldest entry."""
        if not self._items:
            raise IndexError("pop from an empty queue")
        return self._items.popleft()

    def peek(self) -> tuple[K, Any]:
        """Return the oldest entry."""
        if not self._items:
            raise IndexError("peek at an empty queue")
        return self._items[0]

    def update(self, key: K, priority: Any) -> None:
        """Ignore priority changes: FIFO order never changes."""

    def remove(self, key: K) -> None:
        """Remove a key (O(n))."""
        self._items = deque(item for item in self._items if item[0] != key)

    def keys_in_order(self) -> list[K]:
        """Return keys oldest first."""
        return [key for key, _ in self._items]

    def __contains__(self, key: object) -> bool:
        return any(k == key for k, _ in self._items)

    def __len__(self) -> int:
        return len(self._items)

    def __bool__(self) -> bool:
        return bool(self._items)


class SortedListQueue(Generic[K]):
    """Priority queue kept as a sorted list (insertion O(n)); compared in E2."""

    def __init__(self) -> None:
        self._entries: list[_Entry] = []
        self._counter = 0

    def push(self, key: K, priority: Any) -> None:
        """Insert in sorted position, found by binary search."""
        entry = (priority, self._counter, key)
        self._counter += 1
        self._entries.insert(lower_bound(self._entries, entry), entry)

    def pop(self) -> tuple[K, Any]:
        """Remove and return the best entry (front of the list)."""
        if not self._entries:
            raise IndexError("pop from an empty priority queue")
        priority, _, key = self._entries.pop(0)
        return key, priority

    def __len__(self) -> int:
        return len(self._entries)
