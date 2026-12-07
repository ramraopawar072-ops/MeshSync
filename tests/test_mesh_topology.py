import networkx as nx
import pytest
from app.core.network import build_topology
from app.simulation.engine import Simulation, demo

@pytest.mark.parametrize("count", [3, 7, 8, 10, 20])
def test_mesh_redundancy(count):
    graph=build_topology(count,"mesh")
    assert nx.is_connected(graph)
    assert graph.number_of_edges() >= count
    for a,b in list(graph.edges):
        g=graph.copy()
        g.remove_edge(a,b)
        assert nx.is_connected(g)

def test_route_rediscovery():
    sim=Simulation(10,loss=0,topology="mesh")
    assert sim.router.discover(1,8,sim.graph(),0,sim.metrics)==[1,8]
    sim.toggle_link(1,8)
    assert nx.is_connected(sim.graph())
    alternate=sim.router.discover(1,8,sim.graph(),0,sim.metrics)
    assert alternate != [1,8] and len(alternate)==4
    sim.partition()
    assert sim.router.discover(1,8,sim.graph(),0,sim.metrics) is None
    sim.partition(False)
    assert not sim.graph().has_edge(1,8)
    sim.toggle_link(1,8)
    assert sim.router.discover(1,8,sim.graph(),0,sim.metrics)==[1,8]

@pytest.mark.parametrize("count,loss",[ (8,0),(10,.05),(20,.2)])
def test_mesh_recovery(count,loss):
    sim,coverage,ticks=demo(count,42,loss,topology="mesh")
    assert coverage<1 and ticks is not None and sim.converged()
    assert sim.metrics["samples"]==len(sim.nodes[0].readings.values)
