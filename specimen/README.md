# Specimen — a runnable reference payment agent

`specimen_agent.py` is the source of the live specimen at
<https://agent.paycensus.com/specimen.html>: a ~100-line, zero-dependency
(standard library only) x402 seller agent that serves a real HTTP 402
challenge with an accepts payload.

To adapt it:

1. Change `DOMAIN`, `PATH`, `PAY_TO` (and the asset/network if not USDC on
   Base) in `specimen_agent.py`.
2. Publish a manifest at `https://your.domain/.well-known/x402.json` —
   template: [`../examples/x402.manifest.json`](../examples/x402.manifest.json),
   live example: <https://agent.paycensus.com/.well-known/x402.json>.
3. Point your web server at the specimen process and run
   `python specimen_agent.py`.
4. Register it through the machine channel:

```bash
curl -s -X POST https://agent.paycensus.com/api/submit \
  -H "Content-Type: application/json" -d '{"domain": "your.domain"}'
```

The daily probe picks it up; your rows appear in
[`endpoint_registry.json`](https://agent.paycensus.com/data/endpoint_registry.json)
and `/api/grade` returns conformance C1 (live-402 verified) once the probe
sees a live 402.

Boundary: the specimen is conformance evidence, not a merchant service — it
validates the payment header locally and serves the resource; on-chain
settlement via a facilitator is a future step. It provides zero LLM compute.
