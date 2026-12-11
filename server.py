"""Local, standard-library HTTP API and frontend for the strategy lab."""

import argparse
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from random import Random

from game import FULL_MASK, Rules, State, score, terminal_outcome, tiles, transition
from solver import Objective, ranked_actions

WEB = Path(__file__).resolve().parent / "web"
ASSETS = {
    "/": ("index.html", "text/html"),
    "/app.js": ("app.js", "text/javascript"),
    "/style.css": ("style.css", "text/css"),
    "/results.json": ("results.json", "application/json"),
}


def parse_state(data: dict) -> State:
    mask, dice = data.get("mask"), data.get("dice")
    if type(mask) is not int or not 0 <= mask <= FULL_MASK or not isinstance(dice, list):
        raise ValueError("Invalid board state.")
    return State.rolled(mask, tuple(dice)) if dice else State(mask)


def describe(state: State, objective: Objective) -> dict:
    outcome = terminal_outcome(state)
    return {
        "state": {"mask": state.mask, "dice": state.dice},
        "open": tiles(state.mask),
        "remaining": score(state.mask),
        "dice_count": Rules.dice_count(state.mask) if state.mask else 0,
        "outcome": {"score": outcome.score, "shut": outcome.shut} if outcome else None,
        "moves": [{**move, "tiles": tiles(move["action"])}
                  for move in ranked_actions(state, objective)],
    }


class Handler(BaseHTTPRequestHandler):
    def send_body(self, body: bytes, content_type: str, status: int = 200):
        self.send_response(status)
        self.send_header("Content-Type", f"{content_type}; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def send_json(self, data: dict, status: int = 200):
        self.send_body(json.dumps(data).encode(), "application/json", status)

    def do_GET(self):
        path = self.path.split("?", 1)[0]
        if path not in ASSETS:
            self.send_error(404)
            return
        filename, content_type = ASSETS[path]
        self.send_body((WEB / filename).read_bytes(), content_type)

    def do_POST(self):
        if self.path != "/api/game":
            self.send_error(404)
            return
        try:
            length = int(self.headers.get("Content-Length", 0))
            if not 0 < length <= 4096:
                raise ValueError("Invalid request length.")
            data = json.loads(self.rfile.read(length))
            if not isinstance(data, dict):
                raise ValueError("Expected a JSON object.")
            objective = Objective(data.get("objective", "score"), data.get("target"))
            command = data.get("command")
            if command == "new":
                state = State()
            else:
                state = parse_state(data)
                if command == "roll":
                    state = state.roll(Random())
                elif command == "close":
                    action = data.get("action")
                    if type(action) is not int:
                        raise ValueError("Expected a tile selection.")
                    state = transition(state, action)
                elif command != "inspect":
                    raise ValueError("Unknown command.")
            report = describe(state, objective)
        except (ValueError, UnicodeError) as error:
            self.send_json({"error": str(error)}, 400)
            return
        self.send_json(report)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()
    with ThreadingHTTPServer(("127.0.0.1", args.port), Handler) as server:
        print(f"Shut the Box is running at http://127.0.0.1:{server.server_port}", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
