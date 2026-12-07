"""State-based anti-entropy: snapshots are captured at send time."""
from app.storage.snapshot import decode, encode


def capture(node):
    return encode(node)


def receive(node, source, payload):
    node.merge_from(decode(payload, source))
