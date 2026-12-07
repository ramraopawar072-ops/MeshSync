"""Repeatable small-scale benchmark; wall time depends on hardware."""
import csv
from pathlib import Path
from time import perf_counter

from app.simulation.engine import demo
from app.metrics.summary import summarize


def main():
    rows = []
    for nodes in (8,10,20):
        for loss in (0,.05,.2):
            for seed in (42,43,44):
                start = perf_counter()
                sim, partition, ticks = demo(nodes,seed,loss)
                row = summarize(sim)
                row.update(nodes=nodes, loss=loss, seed=seed,
                           partition_coverage_percent=round(partition*100,2),
                           convergence_ticks=ticks, wall_seconds=round(perf_counter()-start,4))
                rows.append(row)
    path = Path("data/benchmark.csv")
    path.parent.mkdir(exist_ok=True)
    with path.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    print(f"{len(rows)} trials; {sum(r['all_replicas_converged'] for r in rows)} converged; {path}")
    return int(not all(r["all_replicas_converged"] for r in rows))


if __name__ == "__main__":
    raise SystemExit(main())
