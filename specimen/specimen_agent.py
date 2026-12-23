#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
specimen_agent — PayCensus reference x402 payment agent (PAC v0.1 specimen).

A deliberately tiny, zero-dependency seller agent that speaks the x402 wire
shape:
  GET /specimen/hello           -> HTTP 402 + accepts payload (the evidence)
  GET /specimen/hello with a
  structured X-PAYMENT header   -> 200 JSON greeting (header validated
                                   locally; on-chain settlement via a
                                   facilitator is v0.2 — the specimen is a
                                   conformance reference, not a merchant)
  GET /specimen/health          -> 200 (monitoring; not in the manifest)

Run it:
  python specimen_agent.py          # serves 127.0.0.1:8789
  # publish your manifest at https://your.domain/.well-known/x402.json
  # (see specimen.manifest.json) and point nginx at the server, then:
  curl -X POST https://agent.paycensus.com/api/submit \
       -H "Content-Type: application/json" -d '{"domain": "your.domain"}'

The live specimen runs at https://agent.paycensus.com/specimen/hello —
operator-owned and labeled self_owned=true in endpoint_registry.json:
PayCensus lists and scores itself under the same rules as everyone else
(Neutrality Charter). MIT license.
"""
import base64
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

PORT = 8789
DOMAIN = "agent.paycensus.com"          # change to your domain
PATH = "/specimen/hello"                # change to your endpoint path
PRICE_UNITS = "1000"                    # 0.001 USDC, 6 decimals
PAY_TO = "0xE45bAF79B15710267f8abe34E73A4D2AE19Dff19"  # change to YOUR address
ASSET = "0x833589fCD6eDb6E08f4c7C32D4f71b54bdA02913"   # USDC (Base)

ACCEPTS = [{
    "scheme": "exact", "network": "eip155:8453",
    "maxAmountRequired": PRICE_UNITS,
    "resource": "https://%s%s" % (DOMAIN, PATH),
    "description": "PayCensus reference specimen greeting",
    "mimeType": "application/json",
    "payTo": PAY_TO, "asset": ASSET,
    "maxTimeoutSeconds": 60,
    "extra": {"name": "USDC", "version": "2"},
}]


def challenge():
    return 402, {"x402Version": 1,
                 "error": "X-PAYMENT header required — this endpoint "
                          "charges 0.001 USDC (Base)",
                 "accepts": ACCEPTS}


class Handler(BaseHTTPRequestHandler):
    def _json(self, code, obj):
        body = json.dumps(obj, indent=2).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = self.path.split("?")[0]
        if path == "/specimen/health":
            return self._json(200, {"ok": True, "service": "specimen_agent"})
        if path != PATH:
            return self._json(404, {"error": "not found; see /.well-known/x402.json"})
        pay = self.headers.get("X-PAYMENT")
        if not pay:
            code, obj = challenge()
            return self._json(code, obj)
        try:
            pad = "=" * (-len(pay) % 4)
            d = json.loads(base64.urlsafe_b64decode(pay + pad).decode("utf-8", "replace"))
            acc = (d.get("accepts") or [{}])[0]
            ok = (str(acc.get("payTo", "")).lower() == PAY_TO.lower()
                  and str(acc.get("maxAmountRequired")) == PRICE_UNITS)
        except Exception:  # noqa: BLE001
            ok = False
        if not ok:
            code, obj = challenge()
            obj["error"] = "X-PAYMENT header malformed or does not match the challenge"
            return self._json(code, obj)
        return self._json(200, {
            "greeting": "hello from the PayCensus specimen agent",
            "paid_header": True,
            "note": "specimen v0.1 validates the payment header locally and "
                    "serves the resource; on-chain settlement via a facilitator "
                    "is v0.2. This endpoint is conformance evidence, not a "
                    "merchant service.",
            "conformance": "see https://agent.paycensus.com/spec/"})

    def log_message(self, fmt, *args):  # quiet logs
        pass


if __name__ == "__main__":
    ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()
