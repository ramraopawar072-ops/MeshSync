class PNCounter:
    def __init__(self, node_id: int):
        self._owner = node_id
        self._positive = {}
        self._negative = {}

    def increment(self):
        self._positive[self._owner] = self._positive.get(self._owner, 0) + 1

    def decrement(self):
        self._negative[self._owner] = self._negative.get(self._owner, 0) + 1

    @property
    def value(self):
        return sum(self._positive.values()) - sum(self._negative.values())

    def merge(self, other):
        for local, remote in ((self._positive, other._positive),
                              (self._negative, other._negative)):
            for owner, count in remote.items():
                local[owner] = max(local.get(owner, 0), count)
