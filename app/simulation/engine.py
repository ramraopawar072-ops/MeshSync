"""Seeded discrete-event simulation with hop latency, loss and durable replicas."""
from collections import Counter
from dataclasses import dataclass
import heapq
import random

import networkx as nx

from app.core.network import build_topology
from app.routing.aodv import Router
from app.sensors.generator import sample
from app.storage.sqlite_store import NodeStore
from app.storage.snapshot import state_key
from app.synchronization.gossip import capture, receive


@dataclass
class Packet:
    id: int
    source: int
    target: int
    path: list
    payload: str
    created: int


class Simulation:
    def __init__(self, count=10, seed=42, loss=0.05, latency=1, directory=None, resume=False, topology="ring"):
        if not 0 <= loss <= 1 or latency < 1:
            raise ValueError("Loss must be in [0, 1], latency must be >= 1")
        if not 3 <= count <= 50:
            raise ValueError("Node count must be between 3 and 50")
        self.base = build_topology(count, topology)
        self.topology = topology
        self.failed_links = set()
        self.nodes = {i: self.base.nodes[i]["sensor"] for i in self.base}
        self.online = set(self.nodes)
        self.partitioned = False
        self.loss, self.latency = loss, latency
        self.rng = random.Random(seed)
        self.router = Router()
        self.tick = 0
        self.metrics = Counter()
        self.queue = []
        self.packet_id = 0
        self.tracked_packet = None
        self.packet_trace = []
        self.events = []
        self.history = []
        self.last_paths = []
        self.store = NodeStore(directory) if directory else None
        if self.store:
            for i in self.nodes:
                restored = self.store.load(i) if resume else None
                if restored is not None:
                    self.nodes[i] = restored
                self.store.save(self.nodes[i])
        self.record()

    def log(self, message):
        self.events.append((self.tick, message))
        self.events = self.events[-300:]

    def graph(self):
        graph = nx.Graph()
        graph.add_nodes_from(sorted(self.online))
        middle = len(self.nodes) // 2
        for a, b in self.base.edges:
            if a in self.online and b in self.online and tuple(sorted((a,b))) not in self.failed_links:
                if not self.partitioned or (a < middle) == (b < middle):
                    graph.add_edge(a, b)
        return graph

    def toggle_link(self, a, b):
        if not self.base.has_edge(a,b):
            raise ValueError("Unknown link")
        key = tuple(sorted((a,b)))
        if key in self.failed_links:
            self.failed_links.remove(key)
            active = True
        else:
            self.failed_links.add(key)
            active = False
        self.router.invalidate()
        self.log(f"Link {key[0]}-{key[1]} {'restored' if active else 'disabled'}")
        return active

    def partition(self, enabled=True):
        self.partitioned = enabled
        self.router.invalidate()
        self.log("Network partitioned" if enabled else "Network reconnected")

    def fail(self, node_id):
        if node_id not in self.online:
            return
        if self.store:
            self.store.save(self.nodes[node_id])
        self.online.remove(node_id)
        self.router.invalidate()
        self.log(f"Node {node_id} offline")

    def recover(self, node_id):
        if node_id in self.online:
            return
        if self.store:
            restored = self.store.load(node_id)
            if restored is not None:
                self.nodes[node_id] = restored
        self.online.add(node_id)
        self.router.invalidate()
        self.log(f"Node {node_id} recovered")

    def generate(self):
        for i in sorted(self.online):
            sample(self.nodes[i], self.rng)
            self.metrics["samples"] += 1

    def send(self, source, target, graph, track=False):
        if source == target:
            return
        path = self.router.discover(source, target, graph, self.tick, self.metrics)
        if path is None:
            return
        self.packet_id += 1
        self.nodes[source].clock.tick()
        packet = Packet(self.packet_id, source, target, path, capture(self.nodes[source]), self.tick)
        self.metrics["sent"] += 1
        self.last_paths.append(path)
        if track:
            self.tracked_packet = packet.id
            self.packet_trace = []
        self.transmit(packet, 0, graph)
        return packet

    def trace(self, packet, a, b, status):
        if packet.id == self.tracked_packet:
            self.packet_trace.append(dict(a=a,b=b,status=status,tick=self.tick))

    def advance_packet(self):
        """Advance queued traffic without generating or scheduling new messages."""
        self.tick += 1
        self.deliver(self.graph())
        if self.store:
            for i in self.online:
                self.store.save(self.nodes[i])
        self.record()

    def transmit(self, packet, hop, graph):
        a, b = packet.path[hop:hop + 2]
        self.metrics["data_hops"] += 1
        self.metrics["data_bytes"] += len(packet.payload.encode("utf-8"))
        if not graph.has_edge(a, b) or self.rng.random() < self.loss:
            self.metrics["dropped"] += 1
            self.trace(packet,a,b,"dropped")
            self.log(f"Packet {packet.id} dropped on {a} → {b}")
            return
        self.trace(packet,a,b,"queued")
        arrival = self.tick + self.latency
        heapq.heappush(self.queue, (arrival, packet.id, hop, packet))

    def deliver(self, graph):
        while self.queue and self.queue[0][0] <= self.tick:
            _, _, hop, packet = heapq.heappop(self.queue)
            a, b = packet.path[hop:hop + 2]
            if not graph.has_edge(a, b):
                self.metrics["dropped"] += 1
                self.trace(packet,a,b,"dropped")
                self.log(f"Packet {packet.id} dropped: link {a} → {b} unavailable")
                continue
            self.trace(packet,a,b,"arrived")
            if hop + 1 == len(packet.path) - 1:
                receive(self.nodes[b], packet.source, packet.payload)
                self.trace(packet,a,b,"delivered")
                self.metrics["delivered"] += 1
                self.metrics["latency_sum"] += self.tick - packet.created
                self.metrics["delivered_hops"] += len(packet.path) - 1
                if len(packet.path) > 2:
                    self.metrics["multihop_delivered"] += 1
                self.log(f"Packet {packet.id}: {packet.source} → {b} ({len(packet.path)-1} hops)")
            else:
                self.transmit(packet, hop + 1, graph)

    def step(self, generate=True):
        self.tick += 1
        graph = self.graph()
        self.last_paths = []
        self.deliver(graph)
        if generate:
            self.generate()
        # Every directed link periodically exchanges full state. A rotating
        # remote target additionally exercises multi-hop routes and RREQs.
        for source in sorted(self.online):
            for target in sorted(graph.neighbors(source)):
                self.send(source, target, graph)
            target = (source + 2 + self.tick % (len(self.nodes)-2)) % len(self.nodes)
            if target in self.online and target != source and not graph.has_edge(source, target):
                self.send(source, target, graph)
        if self.store:
            for i in self.online:
                self.store.save(self.nodes[i])
        self.record()

    def agreement(self):
        if not self.online:
            return 0.0
        # Fraction of globally known immutable samples present across active replicas.
        union = set().union(*(n.readings.values for n in self.nodes.values()))
        if not union:
            return 1.0
        return sum(len(self.nodes[i].readings.values) for i in self.online) / (len(union)*len(self.online))

    def converged(self):
        return len(self.online) == len(self.nodes) and len({state_key(n) for n in self.nodes.values()}) == 1

    def record(self):
        self.history.append({"tick": self.tick, "coverage": self.agreement()*100,
                             "online": len(self.online), "delivered": self.metrics["delivered"],
                             "dropped": self.metrics["dropped"], "converged": self.converged()})

    def settle(self, limit=150):
        for i in range(limit+1):
            if self.converged():
                return i
            if i < limit:
                self.step(generate=False)
        return None


def demo(count=10, seed=42, loss=.05, latency=1, directory=None, topology="ring"):
    sim = Simulation(count, seed, loss, latency, directory, topology=topology)
    for _ in range(4):
        sim.step()
    sim.partition()
    sim.fail(count-1)
    for _ in range(5):
        sim.step()
    partition_coverage = sim.agreement()
    sim.partition(False)
    sim.recover(count-1)
    convergence_ticks = sim.settle()
    return sim, partition_coverage, convergence_ticks
