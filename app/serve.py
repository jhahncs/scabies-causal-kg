"""Build the viewer's data from the repo, then serve app/ on localhost.

Research prototype, not a clinical decision tool.

Usage (from the repo root):
    python3 app/serve.py            # http://127.0.0.1:8000/
    python3 app/serve.py --port 8080

Binds to 127.0.0.1 only, so the viewer is reachable from this computer
and nowhere else. Plain Python standard library.
"""

from __future__ import annotations

import argparse
import functools
import http.server
from pathlib import Path

import build_data  # same folder

APP_DIR = Path(__file__).resolve().parent


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--no-build", action="store_true",
                        help="serve the existing app/generated data as is")
    args = parser.parse_args()
    if not args.no_build:
        build_data.main()
    handler = functools.partial(
        http.server.SimpleHTTPRequestHandler, directory=str(APP_DIR)
    )
    with http.server.ThreadingHTTPServer(("127.0.0.1", args.port), handler) as httpd:
        print(f"Serving the viewer at http://127.0.0.1:{args.port}/ (Ctrl+C to stop)")
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
