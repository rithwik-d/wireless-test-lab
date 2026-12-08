from concurrent.futures import ThreadPoolExecutor
from unittest import TestCase

from wireless_lab.app import create_app
from wireless_lab.station import Lab, LabError, StationConfig


class StationTests(TestCase):
    def setUp(self):
        self.station = Lab().get("lte-01")

    def test_crash_and_recover_preserve_configuration_and_run(self):
        original = self.station.snapshot()["config"]
        self.station.execute("start")
        self.assertEqual(self.station.execute("crash")["state"], "crashed")
        recovered = self.station.execute("recover")
        self.assertEqual(recovered["config"], original)
        self.assertEqual(recovered["state"], "ready")
        self.assertEqual(self.station.execute("start")["run"], 2)
        self.assertEqual(self.station.execute("stop")["state"], "ready")
        self.assertEqual([event["action"] for event in self.station.events()][:5],
                         ["stop", "start", "recover", "crash", "start"])

    def test_configuration_is_rejected_while_running(self):
        self.station.execute("start")
        with self.assertRaises(LabError) as error:
            self.station.configure(StationConfig("5G NR", "n77", "Throughput baseline"))
        self.assertEqual(error.exception.code, "invalid_state")
        self.assertEqual(self.station.snapshot()["config"]["radio"], "LTE")

    def test_only_one_concurrent_start_succeeds(self):
        def start():
            try:
                return self.station.execute("start")["state"]
            except LabError as error:
                return error.code

        with ThreadPoolExecutor(max_workers=8) as pool:
            outcomes = list(pool.map(lambda _: start(), range(8)))
        self.assertEqual(outcomes.count("running"), 1)
        self.assertEqual(outcomes.count("invalid_state"), 7)
        self.assertEqual(self.station.snapshot()["run"], 1)

    def test_log_has_bounded_history_and_unique_sequence_numbers(self):
        for _ in range(55):
            self.station.execute("start")
            self.station.execute("stop")
        sequence = [event["sequence"] for event in self.station.events()]
        self.assertEqual(sequence, list(range(111, 11, -1)))


class StationHttpTests(TestCase):
    def setUp(self):
        self.client = create_app().test_client()

    def test_stations_and_configuration(self):
        initial = self.client.get("/api/stations").get_json()
        self.assertEqual(len(initial["stations"]), 2)
        self.assertIn("n77", initial["bands"]["5G NR"])
        config = {"radio": "5G NR", "band": "n77", "scenario": "Throughput baseline"}
        response = self.client.patch("/api/stations/lte-01/configuration", json=config)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["station"]["config"], config)

    def test_structured_errors_for_input_conflict_and_unknown_station(self):
        cases = [
            (self.client.patch("/api/stations/lte-01/configuration", json={}), 400, "invalid_config"),
            (self.client.patch("/api/stations/lte-01/configuration", json={
                "radio": "LTE", "band": "n78", "scenario": "Attach verification",
            }), 400, "invalid_band"),
            (self.client.post("/api/stations/lte-01/actions/stop"), 409, "invalid_state"),
            (self.client.get("/api/stations/missing/logs"), 404, "station_not_found"),
        ]
        for response, status, code in cases:
            with self.subTest(code=code):
                self.assertEqual(response.status_code, status)
                self.assertEqual(response.get_json()["error"]["code"], code)

    def test_http_recovery_records_structured_event(self):
        for action in ("start", "crash", "recover"):
            self.assertEqual(self.client.post(f"/api/stations/nr-02/actions/{action}").status_code, 200)
        events = self.client.get("/api/stations/nr-02/logs").get_json()["events"]
        self.assertEqual(events[0]["state"], "ready")
        self.assertEqual(events[1]["level"], "error")
        self.assertEqual(events[1]["stationId"], "nr-02")
