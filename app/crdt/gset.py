class GSet:
    """Grow-only collection of immutable, hashable readings."""

    def __init__(self):
        self._items = set()

    def add(self, reading):
        self._items.add(reading)

    @property
    def values(self):
        return frozenset(self._items)

    def merge(self, other):
        self._items.update(other._items)
