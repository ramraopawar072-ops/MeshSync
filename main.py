import argparse
import json
from pathlib import Path
from tempfile import mkdtemp

from app.core.network import build_topology
from app.simulation.engine import demo
from app.metrics.summary import summarize


def main():
    parser = argparse.ArgumentParser(description="MeshSync distributed sensor network")
    parser.add_argument("--demo", action="store_true", help="Run partition and recovery experiment")
    parser.add_argument("--topology", choices=("ring","mesh","web"), default="ring")
    parser.add_argument("--nodes", type=int, default=10)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--loss", type=float, default=.05)
    parser.add_argument("--latency", type=int, default=1)
    parser.add_argument("--persist", action="store_true", help="Save independent SQLite replicas")
    args = parser.parse_args()
    if args.nodes < 3 or (args.demo and args.nodes > 50):
        parser.error("--nodes must be at least 3 and at most 50 for a demo")
    if not 0 <= args.loss <= 1:
        parser.error("--loss must be between 0 and 1")
    if args.latency < 1:
        parser.error("--latency must be at least 1")
    if not args.demo:
        graph = build_topology(args.nodes,args.topology)
        print(f"MeshSync foundation ready | {len(graph)} nodes | {graph.number_of_edges()} links")
        return 0
    directory = None
    if args.persist:
        root = Path("data/runs")
        root.mkdir(parents=True, exist_ok=True)
        directory = mkdtemp(prefix="cli-", dir=root)
    sim, coverage, duration = demo(args.nodes,args.seed,args.loss,args.latency,directory,topology=args.topology)
    result = summarize(sim)
    result.update(partition_coverage_percent=round(coverage*100,2),
                  reconnection_ticks_to_convergence=duration, replica_directory=directory)
    print(json.dumps(result, indent=2))
    return 0 if duration is not None else 1


if __name__ == "__main__":
    raise SystemExit(main())
