from pathlib import Path

from flask import Flask, jsonify, request, send_from_directory
from werkzeug.exceptions import HTTPException

from .station import BANDS, SCENARIOS, Lab, LabError, StationConfig


DIST = Path(__file__).resolve().parents[1] / "web" / "dist"


def create_app(lab=None):
    app = Flask(__name__, static_folder=None)
    app.config["MAX_CONTENT_LENGTH"] = 16 * 1024
    lab = lab if lab is not None else Lab()

    @app.errorhandler(LabError)
    def lab_error(error):
        return jsonify(error={"code": error.code, "message": str(error)}), error.status

    @app.errorhandler(HTTPException)
    def http_error(error):
        return jsonify(error={"code": error.name.lower().replace(" ", "_"), "message": error.description}), error.code

    @app.get("/api/health")
    def health():
        return jsonify(ok=True)

    @app.get("/api/stations")
    def stations():
        return jsonify(stations=lab.stations(), bands=BANDS, scenarios=SCENARIOS)

    @app.patch("/api/stations/<station_id>/configuration")
    def configure(station_id):
        config = StationConfig.from_json(request.get_json(silent=True))
        return jsonify(station=lab.get(station_id).configure(config))

    @app.post("/api/stations/<station_id>/actions/<action>")
    def execute(station_id, action):
        return jsonify(station=lab.get(station_id).execute(action))

    @app.get("/api/stations/<station_id>/logs")
    def logs(station_id):
        return jsonify(events=lab.get(station_id).events())

    @app.get("/")
    def home():
        if not (DIST / "index.html").is_file():
            return jsonify(message="Build the interface in web/ or open the Vite development server."), 503
        return send_from_directory(DIST, "index.html")

    @app.get("/assets/<path:name>")
    def asset(name):
        return send_from_directory(DIST / "assets", name)

    return app
