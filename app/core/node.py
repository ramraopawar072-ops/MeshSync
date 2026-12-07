from dataclasses import dataclass, field

from app.crdt.gset import GSet
from app.crdt.lamport import LamportClock
from app.crdt.lww_map import LWWMap
from app.crdt.membership import MembershipSet
from app.crdt.pn_counter import PNCounter


@dataclass(frozen=True)
class SensorNode:
    node_id: int
    clock: LamportClock = field(default_factory=LamportClock, init=False, compare=False)
    readings: GSet = field(default_factory=GSet, init=False, compare=False)
    latest: LWWMap = field(default_factory=LWWMap, init=False, compare=False)
    membership: MembershipSet = field(default_factory=MembershipSet, init=False, compare=False)
    counter: PNCounter = field(init=False, compare=False)

    def __post_init__(self):
        object.__setattr__(self, "counter", PNCounter(self.node_id))
        self.set_member(self.node_id, True)

    def set_latest(self, key, value):
        self.latest.put(key, value, (self.clock.tick(), self.node_id))

    def set_member(self, member, present):
        self.membership.set_present(member, present, (self.clock.tick(), self.node_id))

    def merge_from(self, peer: "SensorNode"):
        self.clock.receive(peer.clock.time)
        self.readings.merge(peer.readings)
        self.latest.merge(peer.latest)
        self.membership.merge(peer.membership)
        self.counter.merge(peer.counter)
