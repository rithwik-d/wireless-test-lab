from argparse import ArgumentParser

from .app import create_app


if __name__ == "__main__":
    parser = ArgumentParser(description="Serve the Wireless Test Lab demo.")
    parser.add_argument("--port", type=int, default=5050)
    options = parser.parse_args()
    create_app().run(host="127.0.0.1", port=options.port)
