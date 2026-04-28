from __future__ import annotations

from http import HTTPStatus
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import json
import webbrowser

from simulator import bootstrap_payload, simulate_payload


HOST = "127.0.0.1"
PORT = 8000
ROOT = Path(__file__).resolve().parent


class AppHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(ROOT), **kwargs)

    def do_GET(self) -> None:
        if self.path == "/api/bootstrap":
            self.respond_json(bootstrap_payload())
            return
        super().do_GET()

    def do_POST(self) -> None:
        if self.path != "/api/simulate":
            self.send_error(HTTPStatus.NOT_FOUND, "Unknown API endpoint")
            return

        length = int(self.headers.get("Content-Length", "0"))
        raw_body = self.rfile.read(length)
        try:
            payload = json.loads(raw_body.decode("utf-8"))
        except json.JSONDecodeError:
            self.respond_json({"ok": False, "error": "Invalid JSON payload."}, status=HTTPStatus.BAD_REQUEST)
            return

        try:
            result = simulate_payload(payload)
        except Exception as error:  # pragma: no cover
            self.respond_json(
                {"ok": False, "error": f"Backend simulation failed: {error}"},
                status=HTTPStatus.INTERNAL_SERVER_ERROR,
            )
            return

        status = HTTPStatus.OK if result.get("ok") else HTTPStatus.BAD_REQUEST
        self.respond_json(result, status=status)

    def respond_json(self, payload: dict[str, object], status: HTTPStatus = HTTPStatus.OK) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def main() -> None:
    server = ThreadingHTTPServer((HOST, PORT), AppHandler)
    print(f"Serving {ROOT} at http://{HOST}:{PORT}")
    try:
        webbrowser.open(f"http://{HOST}:{PORT}")
    except Exception:
        pass
    server.serve_forever()


if __name__ == "__main__":
    main()
