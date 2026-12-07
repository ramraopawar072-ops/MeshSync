from pathlib import Path
import subprocess
import sys

import networkx as nx
import pytest

from app.core.network import build_topology


@pytest.mark.parametrize("size", [8, 10])
def test_ring(size):
    graph = build_topology(size)
    assert len(graph) == size
    assert nx.is_connected(graph)
    assert all(degree == 2 for _, degree in graph.degree)
    assert all(graph.nodes[i]["sensor"].node_id == i for i in graph)


def test_ring_requires_three_nodes():
    with pytest.raises(ValueError, match="three"):
        build_topology(2)


def test_entry_point():
    script = Path(__file__).resolve().parents[1] / "main.py"
    result = subprocess.run([sys.executable, str(script)], check=True,
                            capture_output=True, text=True)
    assert "10 nodes | 10 links" in result.stdout
