# MeshSync

MeshSync is a local distributed-systems lab. Each simulated sensor collects its own readings and exchanges snapshots with peers. Use the network map to follow a single message, or disconnect two groups and watch their replicas converge after reconnection. All readings are synthetic. The lab runs on one machine.

## Run the dashboard

From the project root, use Python 3.9 and the pinned dependencies. The development checkout runs Python 3.9.6.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m app.dashboard.server
```

Open [the Network dashboard](http://127.0.0.1:8502). Stop the server with Ctrl+C. Use `--port` to select another local port. Tabs connected to the same server share an experiment. Reloading a tab reads the current state. Applying settings, resetting, starting a baseline, or starting a presentation creates a fresh run. Previous SQLite directories remain under `data/runs/`.

## Try two experiments

### Follow a packet

1. Open **Node simulation** on the Network page. Choose a sender and receiver. **Available route** shows the path the router currently finds.
2. Choose **Send message**. The blue marker shows a queued hop. The trace reports completed hops and the delivery or drop. Delivery merges the sender's snapshot at the destination.
3. Take a relay offline and inspect the new route. A disrupted in-flight message can retry from its source. A random packet loss requires another send. Restore nodes or links if the endpoints cannot reach each other.

The map options also let you preview a path from the inspected node. Previewing a route sends no packet. To isolate topology changes from random loss, set packet loss to 0% in **Settings** before starting.

### Compare two groups

On the Network page, use **Replica synchronization (CRDT)**. Each group total counts distinct readings across its nodes. A reading stored by several nodes in one group counts once.

| Action | What to inspect |
| --- | --- |
| **1. Start baseline** | A fresh experiment collects one reading per online node, then attempts to synchronize. Check the shared count. |
| **2. Split network** | Each group collects new readings. The exclusive counts show what only one side knows. |
| **3. Reconnect** | Links return immediately. The counts stay the same until the simulation advances. |
| **4. Merge data** | Nodes exchange existing state for up to 100 steps. Check the result for full replica agreement. |

**Start presentation** walks through a separate four-stage experiment with one failed node. **Try it yourself** offers individual steps, node and link failures, and synchronization. A manually disabled link stays disabled after reconnecting the groups.

## Read the results

- **Network** shows online nodes, unique readings and mean coverage among online devices. Full CRDT convergence also requires every node online and matching reading sets, counters, registers and membership metadata.
- **Data** shows each replica's readings ordered by Lamport sample time, with origin ID breaking ties. Logical time gives a deterministic order across writers. It does not measure elapsed time.
- **Details** shows message delivery, route discovery, replica metadata and the event log. **Export metrics** downloads the current metrics as JSON.
- **Settings** configures topology, node count, seed, packet loss per hop and hop latency. The dashboard defaults to a ten-node web. A seed reproduces a run with the same settings and sequence of actions.

## Other entry points

Run these commands from the project root with the virtual environment above.

```sh
.venv/bin/python -m pytest -q
.venv/bin/python main.py --demo --topology web --nodes 10 --seed 42
.venv/bin/python main.py --demo --persist
.venv/bin/python -m streamlit run app/dashboard/ui.py
.venv/bin/python benchmark.py
```

The CLI defaults to a ring. Its loss argument is a fraction, so `--loss .2` means 20% per hop. A demo exits nonzero if replicas fail to converge within 150 recovery steps. The benchmark runs 27 ring scenarios across three node counts, loss rates and seeds, and writes `data/benchmark.csv`.

## Simulation boundaries

AODV-inspired discovery and message hops run in one process on a simulated clock. SQLite stores replica state. Resuming a replica does not restore pending messages, simulation time or random state. Full snapshots and grow-only reading sets increase storage and bandwidth as a run grows. The local HTTP server binds to loopback and exposes one shared lab without user accounts. See the [architecture guide](docs/architecture.md) for merge rules, routing, persistence and metric definitions.
