"""On-demand RREQ flood and reverse RREP, with expiring route cache.

This is an abstract AODV-inspired model, not a wire-compatible AODV stack.
Control-plane messages are counted but processed synchronously.
"""
from collections import deque


class Router:
    def __init__(self, ttl=8):
        self.ttl = ttl
        self.cache = {}
        self.request_id = 0

    def invalidate(self):
        self.cache.clear()

    def discover(self, source, target, graph, tick, metrics):
        if source not in graph or target not in graph:
            return None
        key = (source, target)
        cached = self.cache.get(key)
        if cached and cached[0] > tick:
            path = cached[1]
            if all(graph.has_edge(a, b) for a, b in zip(path, path[1:])):
                metrics["cache_hits"] += 1
                return path
        self.request_id += 1
        metrics["route_discoveries"] += 1
        queue = deque([source])
        parents = {source: None}
        while queue:
            current = queue.popleft()
            if current == target:
                path = [target]
                while parents[path[-1]] is not None:
                    path.append(parents[path[-1]])
                path.reverse()
                metrics["control_packets"] += len(path) - 1  # RREP
                self.cache[key] = (tick + self.ttl, path)
                return path
            for neighbor in sorted(graph.neighbors(current)):
                metrics["control_packets"] += 1  # RREQ forwarding
                if neighbor not in parents:  # duplicate request suppression
                    parents[neighbor] = current
                    queue.append(neighbor)
                else:
                    metrics["duplicate_requests"] += 1
        metrics["route_failures"] += 1
        return None
