# MeshSync architecture

## Flow

```mermaid
flowchart LR
    S[Synthetic sensors] --> N[Replica node]
    N --> C[G-Set / PN-Counter / LWW / Membership]
    C --> D[(Node-local SQLite)]
    C --> W[Immutable JSON snapshot]
    W --> R[On-demand route discovery]
    R --> Q[Simulated hop queue]
    Q --> M[Receiver CRDT merge]
    M --> C
    Q --> T[Telemetry]
    T --> U[Responsive web dashboard]
```

## Modules

- app/core: SensorNode and deterministic ring, ladder mesh or interconnected geometric web.
- app/crdt: independent state-based merge structures and Lamport clock.
- app/sensors: reproducible temperature, humidity and battery samples.
- app/routing: flood-style request traversal, duplicate request suppression,
  reverse reply, expiry and invalidation on topology changes.
- app/synchronization: immutable JSON snapshots and merge on receipt.
- app/storage: serialization of complete CRDT metadata and atomic per-node
  SQLite snapshots. A recovered node retains its logical clock and counter
  components. Full simulation restart does not restore routing or random state.
- app/simulation: seeded event queue, loss and delay on every data hop,
  partitions, individually disabled links and node failure/recovery, metrics collection.
- app/metrics: delivery, routing, overhead and convergence summaries.
- app/dashboard: responsive web dashboard and local HTTP API; controls call the engine. Legacy Streamlit UI retained.

## CRDT rules

G-Set merges by union. Reading identity is (writer ID, logical sample time);
the generated tuple also contains three measured values. PN-Counter stores
separate per-writer positive and negative monotonically increasing components;
merge takes componentwise maxima. LWW register stamps are (Lamport time,
writer ID); larger writer ID breaks simultaneous ties. Membership uses an LWW
boolean per member, retaining departure tombstones; a later explicit join may
restore membership. Crash availability is a separate simulator property.
Each active writer must have a unique identity. All local generated writes are
timestamped; receiving a snapshot advances the local clock.

## Routing and synchronization

A request explores active adjacency in breadth-first order until the target
is discovered. Per-request seen nodes suppress duplicates; the reply retraces
the path. Cached paths expire after eight ticks; topology changes invalidate
them. Each node sends full snapshots to active neighbors every tick and also
tries a rotating remote destination to exercise multi-hop traffic. Payloads
are captured at send time, not read from live remote state on receipt. Each hop
has a configurable probability of drop and fixed simulated latency.
Neighbor anti-entropy retries implicitly through later snapshots.

## Metrics

Coverage is the mean fraction of the union of all known immutable readings
held by active replicas; convergence requires all replicas online and equality
of complete CRDT metadata, excluding the Lamport clock. Coverage can reach
100% before complete metadata converges. Delivery ratio uses completed
messages only; in-flight messages are reported separately. Data bytes count
JSON payload bytes per attempted hop, not transport headers. Control packets
are abstract transmission counts, not encoded wire bytes. Latency and convergence
are measured in simulation ticks, not seconds.

## Boundaries

AODV-inspired, not RFC 3561 compliant. No destination sequence numbers or
asynchronous control packets; topology and scheduling use one process.
No actual RF/network sockets, hardware, authentication, real sensor calibration,
delta-state synchronization or long-running retention policy. Dashboard session
reset starts a fresh replica directory; retained snapshots are not automatically
resumed by the dashboard. Benchmarks apply only to these simulated scenarios.
