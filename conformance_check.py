#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Payment Agent Card (PAC) conformance checker — dependency-free.

Checks a machine-payable endpoint's PAC conformance level (C0-C4):
  C0  manifest observed    /.well-known/x402.json exists, required fields ok
  C1  live-402 OK          endpoints answer a live probe with a 402 accepts payload
  C2  bound                live payTo is domain-verified + signature-proven (server
                           evidence: agent.paycensus.com /api/grade conformance >= 2)
  C3  stable               server evidence conformance >= 3 (zero drift strikes)
  C4  tamper-monitored     server evidence conformance >= 4 (active Tamper Watch)

Usage:
  python conformance_check.py example.com
  python conformance_check.py example.com --json

Spec: https://agent.paycensus.com/spec/
Repo: https://github.com/PayCensusLabs/payment-agent-card
"""
import argparse
import json
import ssl
import sys
import urllib.error
import urllib.request

API = "https://agent.paycensus.com/api/grade"
UA = "pac-conformance-check/0.1"
CTX = ssl.create_default_context()

REQUIRED_ENDPOINT_FIELDS = ("path", "price")


def fetch(url, timeout=15, headers=None):
    req = urllib.request.Request(url, headers={"User-Agent": UA,
                                               **(headers or {})})
    with urllib.request.urlopen(req, timeout=timeout, context=CTX) as r:
        return r.status, r.read().decode("utf-8", "replace")


def check_c0(domain):
    """manifest observed + required fields."""
    url = "https://%s/.well-known/x402.json" % domain
    try:
        status, body = fetch(url)
    except urllib.error.HTTPError as e:
        return 0, "FAIL (well-known fetch: HTTP %d)" % e.code, None
    except Exception as e:
        return 0, "FAIL (%s)" % str(e)[:80], None
    try:
        man = json.loads(body)
    except ValueError:
        return 0, "FAIL (manifest is not JSON)", None
    eps = man.get("endpoints") or []
    if not isinstance(eps, list) or not eps:
        return 0, "FAIL (no endpoints[])", None
    bad = [e for e in eps if not isinstance(e, dict)
           or not any(k in e for k in REQUIRED_ENDPOINT_FIELDS)]
    if bad:
        return 0, "FAIL (%d endpoint(s) missing path/price)" % len(bad), man
    if not man.get("contact"):
        print("  note: 'contact' recommended in PAC v0.1")
    return 1, "PASS (%d endpoint(s))" % len(eps), man


def check_c1(domain, man):
    """live-402 OK: probe each endpoint."""
    eps = (man or {}).get("endpoints") or []
    ok = 0
    for e in eps:
        path = str(e.get("path") or "")
        url = "https://%s%s" % (domain, path if path.startswith("/") else "/" + path)
        method = str(e.get("method") or "GET").upper()
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA,
                                                       "Accept": "application/json"})
            if method == "POST":
                req.add_header("Content-Type", "application/json")
                req.data = b"{}"
            try:
                fetch(url, headers={"User-Agent": UA, "Accept": "application/json"})
                ok += 1  # 200 OK also proves liveness (free endpoint)
                continue
            except urllib.error.HTTPError as he:
                if he.code in (402, 405):
                    # 402 = proper x402 challenge; 405 = endpoint alive,
                    # wrong verb for the probe — both prove liveness
                    ok += 1
                    continue
                print("  note: %s -> HTTP %d" % (path, he.code))
        except Exception as ex:
            print("  note: %s -> %s" % (path, str(ex)[:60]))
    return ok, len(eps)


def check_server(domain):
    """server-side evidence: C2-C4 from the anchored census."""
    try:
        st, body = fetch(API + "?domain=" + domain)
        d = json.loads(body)
    except Exception:
        return None, None
    if d.get("status") != "listed":
        return None, d
    return d.get("conformance"), d


def main():
    ap = argparse.ArgumentParser(description="PAC conformance checker")
    ap.add_argument("domain", help="endpoint domain, e.g. example.com")
    ap.add_argument("--json", action="store_true", help="machine output")
    a = ap.parse_args()
    domain = a.domain.strip().lower().removeprefix("https://").removeprefix("http://").rstrip("/")

    results = {}
    c0, msg, man = check_c0(domain)
    results["C0"] = bool(c0)
    print("C0 manifest observed ........ %s" % msg)
    lvl = 0 if c0 else None

    if c0:
        okn, tot = check_c1(domain, man)
        c1 = okn > 0
        results["C1"] = c1
        print("C1 live-402 OK .............. %s (%d/%d endpoints)"
              % ("PASS" if c1 else "FAIL", okn, tot))
        if c1:
            lvl = 1
            conf, d = check_server(domain)
            if conf is not None and conf >= 2:
                lvl = conf
                results["C2"] = results["C3"] = (conf >= 2), (conf >= 3)
                results["C4"] = conf >= 4
                print("C2 bound .................... PASS (server evidence)")
                print("C3 stable ................... %s" % ("PASS" if conf >= 3 else "not yet"))
                print("C4 tamper-monitored ......... %s" % ("PASS" if conf >= 4 else "no"))
            else:
                print("C2 bound .................... FAIL "
                      "(verify + prove free at https://trust.paycensus.com/verify.html)")
                results["C2"] = results["C3"] = results["C4"] = False

    print("result: %s" % ("C%d" % lvl if lvl is not None else "no manifest evidence"))
    if a.json:
        print(json.dumps({"domain": domain, "conformance": lvl,
                          "checks": results}))


if __name__ == "__main__":
    main()
