"""JSON wire format: preserve CRDT metadata, not just visible values."""
import json

from app.core.node import SensorNode


def snapshot(node):
    return {
        "clock": node.clock.time,
        "readings": sorted(node.readings.values),
        "latest": [[key, list(stamp), value]
                   for key, (stamp, value) in sorted(node.latest._entries.items())],
        "membership": [[key, list(stamp), value]
                       for key, (stamp, value) in sorted(node.membership._presence._entries.items())],
        "positive": sorted(node.counter._positive.items()),
        "negative": sorted(node.counter._negative.items()),
    }


def encode(node):
    return json.dumps(snapshot(node), separators=(",", ":"), sort_keys=True)


def decode(payload, node_id):
    data = json.loads(payload)
    node = SensorNode(node_id)
    # Replace constructor defaults, including membership tombstones.
    node.clock.time = data["clock"]
    node.readings._items = {tuple(reading) for reading in data["readings"]}
    node.latest._entries.clear()
    node.membership._presence._entries.clear()
    for key, stamp, value in data["latest"]:
        node.latest.put(key, value, tuple(stamp))
    for key, stamp, value in data["membership"]:
        node.membership.set_present(key, value, tuple(stamp))
    node.counter._positive = dict(data["positive"])
    node.counter._negative = dict(data["negative"])
    return node


def state_key(node):
    data = snapshot(node)
    data.pop("clock")
    return json.dumps(data, sort_keys=True, separators=(",", ":"))
