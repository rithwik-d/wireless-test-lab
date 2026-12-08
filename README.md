# Wireless Test Lab

A Python and React application for configuring simulated LTE and 5G NR test stations, running test scenarios, and inspecting station logs.

## Run locally

Use Python 3.12 and Node.js 24. From the repository root, run the build and start the application.

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
npm ci --prefix web
npm run build --prefix web
python -m wireless_lab
```

Open [the lab dashboard](http://127.0.0.1:5050). Select a bench, set its radio, band, and scenario, and save the configuration. Start a run, simulate a fault, and recover the station to see each transition in the log. Start and stop a run to try the normal lifecycle.

For React development, keep the Python server running and run `npm run dev --prefix web` in a second terminal. Vite serves the [development dashboard](http://127.0.0.1:5174) and proxies the API to Python.

## HTTP API

| Method | Route | Behavior |
| --- | --- | --- |
| GET | `/api/health` | Service health |
| GET | `/api/stations` | Station snapshots, supported bands, and scenarios |
| PATCH | `/api/stations/{id}/configuration` | Save `radio`, `band`, and `scenario` while the station is ready |
| POST | `/api/stations/{id}/actions/{action}` | Start, stop, simulate a crash, or recover |
| GET | `/api/stations/{id}/logs` | Newest-first structured events |

```bash
curl -fsS http://127.0.0.1:5050/api/stations
curl -fsS -X PATCH http://127.0.0.1:5050/api/stations/lte-01/configuration \
  -H 'Content-Type: application/json' \
  -d '{"radio":"LTE","band":"B4","scenario":"Throughput baseline"}'
curl -fsS -X POST http://127.0.0.1:5050/api/stations/lte-01/actions/start
curl -fsS http://127.0.0.1:5050/api/stations/lte-01/logs
```

API errors use an `error` object with `code` and `message`. A known action in the wrong state returns HTTP 409. Import the [Postman collection](docs/wireless-test-lab.postman_collection.json) for the complete demo sequence. The [design document](docs/design.md) covers the controller, state machine, and concurrency model.

## Verify

```bash
python -m unittest discover -s tests -v
npm run build --prefix web
```

GitHub Actions runs the unit and HTTP integration tests and builds the React interface on pushes and pull requests.
