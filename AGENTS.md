# MeshSync contributor guide

MeshSync is a local Python simulator with synthetic sensor readings. The primary interface is the HTML/CSS/JavaScript dashboard served by `app/dashboard/server.py` on loopback. The CLI and legacy Streamlit UI use the same simulation engine.

- Keep sensor identity and replica ownership in `app/core`, merge rules in `app/crdt`, serialization in `app/storage` and event scheduling in `app/simulation`. Dashboard controls act through the engine. The server serializes HTTP requests that read or mutate shared lab state.
- Preserve seeded repeatability and previously saved SQLite runs. Check full CRDT metadata convergence separately from reading coverage. Route previews, completed hops and delivered messages have distinct meanings in the UI.
- Use disposable directories for test replicas. Keep virtual environments, generated runs and benchmark output out of Git.
- From the project root with the pinned dependencies installed, run `.venv/bin/python -m pytest -q`. For network changes also run `.venv/bin/python main.py --demo`. Start the main UI with `.venv/bin/python -m app.dashboard.server`.

See [README.md](README.md) for setup and experiments and [architecture](docs/architecture.md) for module boundaries and simulation limitations.
