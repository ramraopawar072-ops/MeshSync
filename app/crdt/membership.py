from .lww_map import LWWMap


class MembershipSet:
    def __init__(self):
        self._presence = LWWMap()

    def set_present(self, member: int, present: bool, stamp: tuple[int, int]):
        self._presence.put(member, present, stamp)

    @property
    def members(self):
        return frozenset(member for member, present in self._presence.values.items()
                         if present)

    def merge(self, other):
        self._presence.merge(other._presence)
