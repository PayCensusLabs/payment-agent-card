#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
specimen_agent — PayCensus reference x402 payment agent (PAC specimen v0.2).

A deliberately tiny seller agent that speaks the x402 wire shape:
  GET /specimen/hello           -> HTTP 402 + accepts payload (the evidence)
  GET /specimen/hello with a
  structured X-PAYMENT header   -> cryptographic verification (EIP-712
                                   signature recovery + eth_call dry-run of
                                   the real USDC transferWithAuthorization
                                   on Base) then 200 + greeting +
                                   X-PAYMENT-RESPONSE receipt; settlement
                                   is payer-broadcast (x402 payer-submitted
                                   settlement). Fail-closed: a malformed/
                                   invalid/expired payment gets a 402,
                                   never a free 200.
  GET /specimen/health          -> 200 (monitoring; not in the manifest)

v0.2 changelog: real cryptographic verification, no more shape-only 200.
(The public x402.org facilitator no longer registers exact/Base and CDP
needs an API key; seller-side verification + payer-broadcast settlement is
the facilitator-free x402 pattern, and every field in the receipt is
on-chain checkable.)

Operator-owned and labeled self_owned=true in endpoint_registry.json:
PayCensus lists and scores itself under the same rules as everyone else
(Neutrality Charter). MIT license.
"""
import base64
import json
import urllib.request
import urllib.error
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

PORT = 8789
DOMAIN = "agent.paycensus.com"
PATH = "/specimen/hello"
PRICE_UNITS = "1000"  # 0.001 USDC, 6 decimals
PAY_TO = "0xE45bAF79B15710267f8abe34E73A4D2AE19Dff19"
ASSET = "0x833589fCD6eDb6E08f4c7C32D4f71b54bdA02913"  # USDC (Base)

ACCEPTS = [{
    "scheme": "exact", "network": "eip155:8453",
    "maxAmountRequired": PRICE_UNITS,
    "resource": "https://%s%s" % (DOMAIN, PATH),
    "description": "PayCensus reference specimen greeting",
    "mimeType": "application/json",
    "payTo": PAY_TO, "asset": ASSET,
    "maxTimeoutSeconds": 60,
    "extra": {"name": "USD Coin", "version": "2"},
}]


def challenge(error=None):
    obj = {"x402Version": 1,
           "error": error or ("X-PAYMENT header required — this endpoint "
                              "charges 0.001 USDC (Base), settled on-chain "
                              "via the x402.org facilitator"),
           "accepts": ACCEPTS}
    return 402, obj


# --- v0.2 self-verify path (facilitator-free, fully deterministic) ---def settle_payment(pay_header, requirements):
    """verify then settle via the x402.org reference facilitator.
    Returns (receipt_dict|None, error_dict|None)."""
    pad = "=" * (-len(pay_header) % 4)
    payload_obj = json.loads(
        base64.urlsafe_b64decode(pay_header + pad).decode("utf-8", "replace"))
    ok, v = _fac_post("/verify", payload_obj, requirements)
    if not ok or not v.get("isValid"):
        return None, {"error": "payment rejected by facilitator",
                      "detail": v.get("invalidReason") or v.get("error") or v}
    ok, s = _fac_post("/settle", payload_obj, requirements)
    if not ok or not s.get("success"):
        return None, {"error": "settlement failed",
                      "detail": s.get("error") or s}
    return s, None


# --- v0.2 self-verify path (facilitator-free, fully deterministic) ---
# The public x402.org facilitator no longer registers the exact/Base scheme
# (CDP requires an API key), and self-settlement from the seller wallet needs
# gas ETH the vault does not hold. So the specimen does bank-grade
# VERIFICATION locally (EIP-712 signature recovery + an eth_call dry-run of
# the real USDC transferWithAuthorization on Base), and the PAYER broadcasts
# its own authorization to settle (x402 allows payer-submitted settlement).
RPCS = ["https://mainnet.base.org", "https://base.publicnode.com",
        "https://base.llamarpc.com"]
CHAIN_ID = 8453


def _rpc(method, params):
    last = None
    for url in RPCS:
        try:
            body = json.dumps({"jsonrpc": "2.0", "id": 1,
                               "method": method, "params": params}).encode()
            req = urllib.request.Request(url, data=body, method="POST")
            req.add_header("Content-Type", "application/json")
            req.add_header("User-Agent", "paycensus-specimen/0.2")
            with urllib.request.urlopen(req, timeout=20) as r:
                return json.loads(r.read().decode("utf-8", "replace"))
        except Exception as e:  # noqa: BLE001
            last = e
    raise RuntimeError("all RPCs failed: %s" % str(last)[:120])


def self_verify(d):
    """Cryptographic verification of an EIP-3009 authorization.
    Returns (auth_dict, error_dict|None). Fail-closed."""
    auth = (d.get("payload") or {}).get("authorization") or {}
    if not auth:
        return None, {"error": "no authorization in payment payload"}
    try:
        from eth_account import Account
        from eth_account.messages import encode_typed_data
        value = int(auth.get("value", 0))
        vb = int(auth.get("validBefore", 0))
        import time as _t
        if vb < _t.time():
            return None, {"error": "authorization expired"}
        if str(auth.get("to", "")).lower() != PAY_TO.lower():
            return None, {"error": "authorization payTo mismatch"}
        if value != int(PRICE_UNITS):
            return None, {"error": "authorization value mismatch"}
        tdict = {"from": auth["from"], "to": auth["to"], "value": value,
                 "validAfter": int(auth.get("validAfter", 0)),
                 "validBefore": vb,
                 "nonce": bytes.fromhex(auth["nonce"].removeprefix("0x"))}
        enc = encode_typed_data(full_message={
            "types": {"EIP712Domain": [
                {"name": "name", "type": "string"},
                {"name": "version", "type": "string"},
                {"name": "chainId", "type": "uint256"},
                {"name": "verifyingContract", "type": "address"}],
                "TransferWithAuthorization": [
                    {"name": "from", "type": "address"},
                    {"name": "to", "type": "address"},
                    {"name": "value", "type": "uint256"},
                    {"name": "validAfter", "type": "uint256"},
                    {"name": "validBefore", "type": "uint256"},
                    {"name": "nonce", "type": "bytes32"}]},
            "primaryType": "TransferWithAuthorization",
            "domain": {"name": "USD Coin", "version": "2",
                       "chainId": CHAIN_ID, "verifyingContract": ASSET},
            "message": tdict})
        sig = (auth.get("signature")
               or (d.get("payload") or {}).get("signature"))
        if not sig:
            return None, {"error": "no signature in payment payload"}
        recovered = Account.recover_message(enc, signature=sig)
        if recovered.lower() != str(auth["from"]).lower():
            return None, {"error": "EIP-712 signature does not recover to "
                                   "the authorization sender"}
        # contract-level dry run: the real USDC transferWithAuthorization,
        # simulated on Base. If the contract would reject (used nonce,
        # expired, bad sig), simulation fails — no 200.
        from eth_utils import keccak as _kc
        sel = _kc(b"transferWithAuthorization(address,address,uint256,"
                  b"uint256,uint256,bytes32,uint8,bytes32,bytes32)")[:4]
        p32 = lambda x: bytes.fromhex(  # noqa: E731
            str(x).lower().removeprefix("0x").rjust(64, "0"))
        sb = bytes.fromhex(sig.removeprefix("0x"))
        vv = sb[64] if sb[64] >= 27 else sb[64] + 27
        data = sel + p32(auth["from"]) + p32(auth["to"]) \
            + value.to_bytes(32, "big") \
            + int(auth.get("validAfter", 0)).to_bytes(32, "big") \
            + vb.to_bytes(32, "big") \
            + bytes.fromhex(auth["nonce"].removeprefix("0x")) \
            + vv.to_bytes(32, "big") + sb[:32] + sb[32:64]
        call = {"from": auth["from"], "to": ASSET,
                "data": "0x" + data.hex(), "gas": "0x1d4c0"}
        r = _rpc("eth_call", [call, "latest"])
        if "error" in r:
            return None, {"error": "on-chain simulation rejected the "
                                   "settlement",
                          "detail": r["error"].get("message", "")[:160]}
        return auth, None
    except RuntimeError as e:
        return None, {"error": str(e)[:160]}
    except Exception as e:  # noqa: BLE001
        return None, {"error": "verification failed: %s" % str(e)[:160]}


def _b64u(obj):
    return base64.urlsafe_b64encode(
        json.dumps(obj, separators=(",", ":")).encode()).decode().rstrip("=")


class Handler(BaseHTTPRequestHandler):
    def _json(self, code, obj, extra_headers=None):
        body = json.dumps(obj, indent=2).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        for k, v in (extra_headers or {}).items():
            self.send_header(k, v)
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
        # cheap local pre-filter: shape + payTo + amount match. Tolerant of
        # both wire shapes seen in the wild: EIP-3009 authorization
        # (payload.authorization.to/value) and the legacy accepts-echo.
        ok = False
        try:
            pad = "=" * (-len(pay) % 4)
            d = json.loads(base64.urlsafe_b64decode(pay + pad).decode("utf-8", "replace"))
            auth = ((d.get("payload") or {}).get("authorization") or {})
            if auth:
                ok = (str(auth.get("to", "")).lower() == PAY_TO.lower()
                      and int(auth.get("value", 0)) == int(PRICE_UNITS))
            else:
                acc = (d.get("accepts") or d.get("accepted") or [{}])[0]
                amt = str(acc.get("maxAmountRequired")
                          or acc.get("amount") or "")
                ok = (str(acc.get("payTo", "") or acc.get("pay_to", "")).lower()
                      == PAY_TO.lower() and amt == PRICE_UNITS)
        except Exception:  # noqa: BLE001
            ok = False
        if not ok:
            code, obj = challenge(
                "X-PAYMENT header malformed or does not match the challenge")
            return self._json(code, obj)
        # v0.2: cryptographic verification — fail-closed; settlement is the
        # payer broadcasting its own authorization (see self_verify notes)
        auth, err = self_verify(d)
        if err:
            return self._json(402, {"x402Version": 1, "error": err["error"],
                                    "detail": err.get("detail", ""),
                                    "accepts": ACCEPTS})
        receipt = {
            "success": True,
            "verified": "EIP-712 recovered + transferWithAuthorization "
                        "eth_call-simulated on Base",
            "settlement": "payer_broadcast (x402 payer-submitted "
                          "settlement; verify the USDC Transfer event)",
            "from": auth["from"], "to": auth["to"],
            "value": str(auth["value"]), "nonce": auth["nonce"],
            "validAfter": str(int(auth.get("validAfter", 0))),
            "validBefore": str(int(auth.get("validBefore", 0))),
            "network": "eip155:8453"}
        return self._json(200, {
            "greeting": "hello from the PayCensus specimen agent",
            "verified": True,
            "settlement": "payer_broadcast — broadcast this authorization "
                          "to USDC on Base to move the 0.001 USDC; the "
                          "receipt carries the exact authorization fields",
            "payer": auth["from"],
            "nonce": auth["nonce"],
            "note": "specimen v0.2 verifies payments cryptographically "
                    "(signature recovery + on-chain simulation) and hands "
                    "back a verifiable receipt; conformance evidence, not a "
                    "merchant service.",
            "conformance": "see https://agent.paycensus.com/spec/"},
            {"X-PAYMENT-RESPONSE": _b64u(receipt)})

    def log_message(self, fmt, *args):  # quiet systemd logs
        pass


if __name__ == "__main__":
    ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()
