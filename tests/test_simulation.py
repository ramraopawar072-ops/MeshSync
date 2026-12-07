import pytest

from app.core.node import SensorNode
from app.metrics.summary import summarize
from app.routing.aodv import Router
from app.simulation.engine import Simulation, demo
from app.storage.snapshot import encode, decode, state_key
from app.storage.sqlite_store import NodeStore
from collections import Counter


def test_snapshot_preserves_metadata_and_writer():
    n = SensorNode(3)
    n.readings.add((3, 2, 21.0, 40.0, 99.0))
    n.set_latest("temp", 21)
    n.set_member(2, False)
    n.counter.increment()
    n.counter.decrement()
    restored = decode(encode(n), 3)
    assert state_key(restored) == state_key(n)
    assert restored.clock.time == n.clock.time
    restored.counter.increment()
    assert restored.counter.value == 1
    stale = SensorNode(2)
    restored.merge_from(stale)
    assert 2 not in restored.membership.members


def test_database_restore(tmp_path):
    s = Simulation(8, loss=0, directory=tmp_path)
    s.step()
    original = encode(s.nodes[2])
    s.fail(2)
    s.nodes[2].set_latest("not_saved", 99)
    s.recover(2)
    assert encode(s.nodes[2]) == original
    restarted = Simulation(8, directory=tmp_path, resume=True)
    assert encode(restarted.nodes[2]) == original
    assert len(list(tmp_path.glob("*.sqlite3"))) == 8


@pytest.mark.parametrize("n,seed,loss,latency", [(8,2,0,1),(10,42,.05,1),(10,5,.25,2)])
def test_partition_and_eventual_convergence(n,seed,loss,latency):
    s, coverage, duration = demo(n,seed,loss,latency)
    assert coverage < 1
    assert duration is not None
    assert s.converged()
    assert s.agreement() == 1
    assert all(node.counter.value == s.metrics["samples"] for node in s.nodes.values())
    assert all(len(node.readings.values) == s.metrics["samples"] for node in s.nodes.values())
    assert s.metrics["multihop_delivered"] > 0
    assert s.metrics["sent"] == s.metrics["delivered"] + s.metrics["dropped"] + len(s.queue)


def test_total_loss_cannot_converge():
    s = Simulation(3, loss=1)
    s.step()
    assert s.settle(3) is None
    assert s.metrics["delivered"] == 0


def test_route_cache_and_invalidation():
    s = Simulation(10)
    r, m = Router(), Counter()
    path = r.discover(0,4,s.graph(),0,m)
    assert path == [0,1,2,3,4]
    assert r.discover(0,4,s.graph(),1,m) == path
    assert m["cache_hits"] == 1
    s.partition()
    assert r.discover(0,5,s.graph(),1,m) is None
    s.fail(2)
    assert r.discover(0,4,s.graph(),1,m) is None


def test_sensor_identity_and_latest():
    s = Simulation(3, loss=0)
    for _ in range(4):
        s.step()
    assert s.settle() is not None
    for node in s.nodes.values():
        assert len(node.readings.values) == 12
        assert len(node.latest.values) == 9


def test_reproducible():
    a, _, _ = demo(seed=9)
    b, _, _ = demo(seed=9)
    assert summarize(a) == summarize(b)
    assert a.history == b.history
