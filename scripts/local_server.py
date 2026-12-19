#!/usr/bin/env python3
"""Serve the web app and the same API locally, from files in out/ (real
extractions from ingest_local.py) or, with --sample, from the synthetic test
fixtures. No AWS needed. Frontend devs work against this.

    python scripts/local_server.py --sample          # http://localhost:8000
    python scripts/local_server.py                   # uses out/*.extracted.json
"""

import argparse
import json
import sys
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend" / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from handlers import api  # noqa: E402
from stagewise.eval_score import load_results  # noqa: E402
from stagewise.store import MemoryStore  # noqa: E402


def load_store(sample: bool) -> MemoryStore:
    st = MemoryStore()
    if sample:
        from build_sample import sample_extractions
        ruleset, orders = sample_extractions()
        st.put_ruleset(ruleset)
        for o in orders:
            st.put_order({"order": o})
        return st
    out = ROOT / "out"
    for f in sorted(out.glob("*.extracted.json")):
        data = json.loads(f.read_text())
        if data["kind"] == "schedule":
            st.put_ruleset(data)
        else:
            st.put_order(data)
    results = load_results(ROOT / "eval" / "results.json")
    if results:
        st.put_eval(results)
    return st


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sample", action="store_true")
    ap.add_argument("--port", type=int, default=8000)
    a = ap.parse_args()
    st = load_store(a.sample)

    class Handler(SimpleHTTPRequestHandler):
        def __init__(self, *args, **kw):
            super().__init__(*args, directory=str(ROOT / "frontend"), **kw)

        def do_GET(self):
            u = urlparse(self.path)
            if u.path.startswith("/api/"):
                q = {k: v[0] for k, v in parse_qs(u.query).items()}
                status, body = api.route("GET", u.path[4:], q, st)
                data = json.dumps(body).encode()
                self.send_response(status)
                self.send_header("content-type", "application/json")
                self.send_header("content-length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)
                return
            if u.path == "/config.js":
                data = b'window.STAGEWISE_API = "/api";'
                self.send_response(200)
                self.send_header("content-type", "application/javascript")
                self.end_headers()
                self.wfile.write(data)
                return
            super().do_GET()

    print(f"StageWise on http://localhost:{a.port}  ({'sample fixtures' if a.sample else 'out/'})")
    ThreadingHTTPServer(("", a.port), Handler).serve_forever()


if __name__ == "__main__":
    main()
