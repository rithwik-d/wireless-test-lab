# Wireless Test Lab design

## Components

```mermaid
flowchart LR
    UI[React station dashboard] -->|HTTP and JSON| API[Flask API]
    API --> Lab[Station registry]
    Lab --> LTE[LTE bench controller]
    Lab --> NR[5G NR bench controller]
    LTE --> LTELOG[Per-station event log]
    NR --> NRLOG[Per-station event log]
```

The Flask application owns one registry per process. The registry holds a fixed set of simulator instances. Each instance owns its configuration, state, run counter, and most recent 100 events. The in-memory demo starts with the same two benches after a server restart. The underlying controller is independent of the HTTP interface.

## Lifecycle

```mermaid
stateDiagram-v2
    [*] --> Ready
    Ready --> Ready : Save configuration
    Ready --> Running : Start
    Running --> Ready : Stop
    Running --> Crashed : Simulate fault
    Crashed --> Ready : Recover
```

Configuration is valid only in `ready`. A start increments the run number. A simulated fault preserves the configuration and marks the run as crashed. Recovery returns the station to `ready` so an operator can start another run.

Each station has a reentrant lock. State checks, state changes, run numbers, and log appends occur under that lock. The public mutation methods can call `snapshot()` while holding the lock and return the exact snapshot produced by that mutation. Two simultaneous starts against a ready station therefore produce one successful start and one conflict. Other station instances operate independently.

The dashboard polls station snapshots every two seconds and refreshes the visible log after a change. Event sequence numbers order actions within a station even when timestamps are identical. The Flask server binds to loopback for local use, and the demo keeps mutable state in a single process.
