"""PQ-01 .. PQ-08: hand-written indexed binary heap (plus FIFO / sorted baselines)."""

import pytest
from hypothesis import given
from hypothesis import strategies as st

from nexus.algorithms.priority_queue import BinaryHeap, FifoQueue, SortedListQueue


def test_pq01_pops_in_priority_order():
    heap = BinaryHeap()
    for key, prio in [("c", 3), ("a", 1), ("d", 4), ("b", 2)]:
        heap.push(key, prio)
    assert [heap.pop()[0] for _ in range(4)] == ["a", "b", "c", "d"]


def test_pq02_equal_priorities_are_fifo():
    heap = BinaryHeap()
    for key in "wxyz":
        heap.push(key, 1)
    assert [heap.pop()[0] for _ in range(4)] == list("wxyz")


@pytest.mark.parametrize("cls", [BinaryHeap, FifoQueue, SortedListQueue])
def test_pq03_pop_empty_raises(cls):
    with pytest.raises(IndexError):
        cls().pop()


def test_pq04_peek_does_not_remove():
    heap = BinaryHeap()
    heap.push("a", 5)
    heap.push("b", 2)
    assert heap.peek() == ("b", 2)
    assert len(heap) == 2


def test_pq05_len_tracks_operations():
    heap = BinaryHeap()
    for i in range(10):
        heap.push(i, -i)
    heap.pop()
    heap.remove(3)
    assert len(heap) == 8 and 3 not in heap


@given(st.lists(st.integers(-1000, 1000)))
def test_pq06_heap_sort_equals_sorted(values):
    heap = BinaryHeap()
    for i, v in enumerate(values):
        heap.push(i, v)
    assert [heap.pop()[1] for _ in range(len(values))] == sorted(values)


def test_pq07_update_moves_item_up_and_down():
    heap = BinaryHeap()
    for key, prio in [("a", 1), ("b", 5), ("c", 9)]:
        heap.push(key, prio)
    heap.update("c", 0)  # escalate (aging)
    assert heap.peek()[0] == "c"
    heap.update("c", 10)  # demote
    assert heap.keys_in_order() == ["a", "b", "c"]


ops = st.lists(
    st.tuples(
        st.sampled_from(["push", "pop", "update", "remove"]),
        st.integers(0, 20),
        st.integers(-50, 50),
    ),
    max_size=80,
)


@given(ops)
def test_pq08_invariant_holds_after_every_operation(operations):
    heap = BinaryHeap()
    model: dict[int, int] = {}
    for op, key, prio in operations:
        if op == "push":
            heap.push(key, prio)
            model[key] = prio
        elif op == "pop" and model:
            k, p = heap.pop()
            assert p == min(model.values())
            del model[k]
        elif op == "update" and key in model:
            heap.update(key, prio)
            model[key] = prio
        elif op == "remove" and key in model:
            heap.remove(key)
            del model[key]
        assert heap.is_valid()
        assert len(heap) == len(model)


def test_fifo_ignores_priority():
    q = FifoQueue()
    q.push("low", 4)
    q.push("critical", 1)
    assert q.pop()[0] == "low"


@given(st.lists(st.integers(-100, 100)))
def test_sorted_list_queue_matches_sorted(values):
    q = SortedListQueue()
    for i, v in enumerate(values):
        q.push(i, v)
    assert [q.pop()[1] for _ in range(len(values))] == sorted(values)
