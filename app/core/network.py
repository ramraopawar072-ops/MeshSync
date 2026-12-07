import math
import networkx as nx

from .config import DEFAULT_NODE_COUNT
from .node import SensorNode


def web_positions(count):
    """Deterministic illustrative locations, not physical RF coordinates."""
    if count == 6:
        return dict(enumerate([(90,225),(245,90),(245,360),(415,360),(415,90),(570,225)]))
    if count == 10:
        return dict(enumerate([(95,100),(260,68),(177,220),(78,345),(275,363),
                               (420,84),(568,120),(442,239),(592,337),(381,369)]))
    positions = {}
    half = count // 2
    for offset, size, cx in ((0,half,165),(half,count-half,495)):
        if size == 1:
            positions[offset] = (cx,230)
            continue
        outer = size if size <= 5 else math.ceil(size*.65)
        for j in range(size):
            outside = j < outer
            length = outer if outside else size-outer
            index = j if outside else j-outer
            angle = -math.pi/2 + 2*math.pi*index/length + (0 if outside else .55)
            rx,ry = (116,150) if outside else (55,70)
            positions[offset+j] = (round(cx+rx*math.cos(angle),2),round(230+ry*math.sin(angle),2))
    return positions


def build_web(count):
    pos = web_positions(count)
    graph = nx.Graph()
    graph.add_nodes_from(range(count))
    if count == 6:
        # Small, readable teaching mesh with two internally connected groups.
        graph.add_edges_from([(0,1),(0,2),(1,2),(1,4),(2,3),(2,4),(3,4),(3,5),(4,5)])
        graph.graph["positions"] = pos
        return graph
    def distance(a,b):
        return math.dist(pos[a],pos[b])
    half = count//2
    groups = [list(range(half)),list(range(half,count))]
    # Local neighbors plus minimum spanning trees keep both partitions connected.
    for group in groups:
        complete=nx.Graph()
        complete.add_nodes_from(group)
        for i,a in enumerate(group):
            for b in group[i+1:]:
                complete.add_edge(a,b,weight=distance(a,b))
        graph.add_edges_from(nx.minimum_spanning_tree(complete).edges)
        for a in group:
            near=sorted((b for b in group if b!=a),key=lambda b:(distance(a,b),b))
            graph.add_edges_from((a,b) for b in near[:min(2,len(near))])
    # Join several nearby peers across the groups, not just two gateways.
    cross=sorted((distance(a,b),a,b) for a in groups[0] for b in groups[1])
    used=set()
    for _,a,b in cross:
        if a not in used and b not in used:
            graph.add_edge(a,b)
            used.update((a,b))
    for _,a,b in cross[:min(len(cross),max(2,math.ceil(count*.5)))]:
        graph.add_edge(a,b)
    # Eliminate single-link bridges using shortest additional connections.
    while True:
        bridges=list(nx.bridges(graph))
        if not bridges:
            break
        a,b=bridges[0]
        graph.remove_edge(a,b)
        left=nx.node_connected_component(graph,a)
        right=set(graph)-left
        graph.add_edge(a,b)
        alternatives=[(distance(i,j),i,j) for i in left for j in right if not graph.has_edge(i,j)]
        if not alternatives:
            break
        _,i,j=min(alternatives)
        graph.add_edge(i,j)
    graph.graph["positions"]=pos
    return graph


def build_topology(node_count: int = DEFAULT_NODE_COUNT, topology="ring") -> nx.Graph:
    """Build a ring, ladder mesh or distributed geometric web."""
    if node_count < 3:
        raise ValueError("A network needs at least three nodes.")
    if topology not in ("ring", "mesh", "web"):
        raise ValueError("Unknown topology")
    graph = build_web(node_count) if topology=="web" else nx.cycle_graph(node_count)
    if topology == "mesh":
        for a in range(node_count // 2):
            graph.add_edge(a, node_count - 1 - a)
    graph.graph["topology"] = topology
    for node_id in graph:
        graph.nodes[node_id]["sensor"] = SensorNode(node_id)
    return graph
