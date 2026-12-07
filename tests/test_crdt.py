from itertools import permutations

import pytest

from app.core.network import build_topology
from app.core.node import SensorNode


@pytest.mark.parametrize("order", permutations(range(3)))
def test_partition_updates_converge_with_reordered_and_duplicate_delivery(order):
    graph = build_topology(3)
    peers = [graph.nodes[i]["sensor"] for i in graph]
    for peer in peers:
        peer.readings.add((peer.node_id, 1, 20))
        peer.set_latest("temperature", 20 + peer.node_id)
        peer.counter.increment()
    peers[0].counter.decrement()
    peers[0].counter.decrement()
    assert peers[0].counter.value == -1
    observer = SensorNode(3)
    for i in (*order, *order):
        observer.merge_from(peers[i])
    for peer in peers:
        peer.merge_from(observer)
        assert peer.readings.values == {(i, 1, 20) for i in range(3)}
        assert peer.counter.value == 1
        assert peer.latest.values == {"temperature": 22}
        assert peer.membership.members == {0, 1, 2, 3}


def test_stale_membership_and_causal_rejoin():
    first, second, stale = (SensorNode(i) for i in range(3))
    stale.merge_from(first)
    second.merge_from(first)
    second.set_member(0, False)
    second.merge_from(stale)
    assert 0 not in second.membership.members
    first.merge_from(second)
    assert first.clock.time > second.clock.time
    first.set_member(0, True)
    second.merge_from(first)
    assert 0 in second.membership.members
