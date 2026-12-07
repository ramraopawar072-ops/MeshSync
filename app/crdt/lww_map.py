from copy import deepcopy


class LWWMap:
    """Register per key, ordered by (Lamport time, writer ID)."""

    def __init__(self):
        self._entries = {}

    def put(self, key, value, stamp: tuple[int, int]):
        current = self._entries.get(key)
        if current is None or stamp > current[0]:
            self._entries[key] = (stamp, deepcopy(value))

    @property
    def values(self):
        return {key: deepcopy(value) for key, (_, value) in self._entries.items()}

    def merge(self, other):
        for key, (stamp, value) in other._entries.items():
            self.put(key, value, stamp)
