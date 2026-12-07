import networkx as nx
import pytest
from app.core.network import build_topology
from app.simulation.engine import Simulation,demo

@pytest.mark.parametrize("count",[3,7,10,20])
def test_web_has_redundancy_and_partition_connectivity(count):
    g=build_topology(count,"web")
    assert nx.is_connected(g)
    assert not list(nx.bridges(g))
    assert len(g.graph["positions"])==count
    s=Simulation(count,topology="web")
    s.partition()
    assert nx.number_connected_components(s.graph())==2

def test_default_web():
    g=build_topology(10,"web")
    assert g.number_of_edges()>13
    assert not list(nx.articulation_points(g))
    assert not nx.is_complete_graph(g) if hasattr(nx,"is_complete_graph") else g.number_of_edges()<45

@pytest.mark.parametrize("count,loss",[(8,0),(10,.05),(20,.2)])
def test_web_convergence(count,loss):
    s,c,t=demo(count,42,loss,topology="web")
    assert c<1 and t is not None and s.converged()
