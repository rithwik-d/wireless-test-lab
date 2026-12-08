from collections import deque
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from threading import RLock


BANDS = {"LTE": ("B2", "B4", "B7", "B12"), "5G NR": ("n41", "n77", "n78")}
SCENARIOS = ("Attach verification", "Handover rehearsal", "Throughput baseline")


class LabError(Exception):
    def __init__(self, code: str, message: str, status: int):
        super().__init__(message)
        self.code = code
        self.status = status


@dataclass(frozen=True)
class StationConfig:
    radio: str
    band: str
    scenario: str

    def __post_init__(self):
        if any(not isinstance(value, str) for value in (self.radio, self.band, self.scenario)):
            raise LabError("invalid_config", "Radio, band, and scenario must be strings.", 400)
        if self.radio not in BANDS or self.band not in BANDS[self.radio]:
            raise LabError("invalid_band", "Choose a band supported by the selected radio.", 400)
        if self.scenario not in SCENARIOS:
            raise LabError("invalid_scenario", "Choose a supported test scenario.", 400)

    @classmethod
    def from_json(cls, value):
        expected = {"radio", "band", "scenario"}
        if not isinstance(value, dict) or value.keys() != expected:
            raise LabError("invalid_config", "Send radio, band, and scenario.", 400)
        return cls(**value)


class Station:
    transitions = {
        "start": ("ready", "running", "info", "Simulation started"),
        "stop": ("running", "ready", "info", "Simulation stopped"),
        "crash": ("running", "crashed", "error", "Simulated station fault"),
        "recover": ("crashed", "ready", "info", "Station recovered"),
    }

    def __init__(self, station_id: str, label: str, config: StationConfig):
        self.station_id = station_id
        self.label = label
        self._config = config
        self._state = "ready"
        self._run = 0
        self._sequence = 0
        self._events = deque(maxlen=100)
        self._lock = RLock()
        with self._lock:
            self._record("initialized", "info", "Station ready")

    def _record(self, action, level, message):
        self._sequence += 1
        self._events.append({
            "sequence": self._sequence,
            "time": datetime.now(timezone.utc).isoformat(timespec="milliseconds"),
            "stationId": self.station_id,
            "action": action,
            "level": level,
            "state": self._state,
            "run": self._run,
            "message": message,
        })

    def snapshot(self):
        with self._lock:
            return {
                "id": self.station_id,
                "label": self.label,
                "state": self._state,
                "run": self._run,
                "config": asdict(self._config),
                "lastSequence": self._sequence,
                "updatedAt": self._events[-1]["time"],
            }

    def events(self):
        with self._lock:
            return [event.copy() for event in reversed(self._events)]

    def configure(self, config: StationConfig):
        with self._lock:
            if self._state != "ready":
                raise LabError("invalid_state", "Station must be ready to configure.", 409)
            self._config = config
            self._record("configure", "info", f"Configured {config.radio} {config.band}: {config.scenario}")
            return self.snapshot()

    def execute(self, action: str):
        transition = self.transitions.get(action)
        if transition is None:
            raise LabError("unknown_action", "Choose start, stop, crash, or recover.", 400)
        required, target, level, message = transition
        with self._lock:
            if self._state != required:
                raise LabError("invalid_state", f"Station must be {required} to {action}.", 409)
            if action == "start":
                self._run += 1
            self._state = target
            self._record(action, level, message)
            return self.snapshot()


class Lab:
    def __init__(self):
        self._stations = {
            "lte-01": Station("lte-01", "LTE bench", StationConfig("LTE", "B7", SCENARIOS[0])),
            "nr-02": Station("nr-02", "5G NR bench", StationConfig("5G NR", "n78", SCENARIOS[1])),
        }

    def get(self, station_id):
        try:
            return self._stations[station_id]
        except KeyError:
            raise LabError("station_not_found", "Station does not exist.", 404) from None

    def stations(self):
        return [station.snapshot() for station in self._stations.values()]
