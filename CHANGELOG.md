# Changelog — Payment Agent Card (PAC)

All spec changes require a version bump of this file and the spec-of-record
page (https://agent.paycensus.com/spec/). Every version is hash-chained into
the daily Bitcoin-anchored snapshot (https://paycensus.com/data/anchoring.json).

## v0.1 — 2026-12-23

Initial release:

- Manifest schema riding on `/.well-known/x402.json` (additive; required:
  `endpoints[]` with path/price, `contact`; recommended: `policy_url`
  (Agent Spend Policy); optional declared: `refund_policy`, `sla`, `docs`,
  `open_source`).
- Conformance levels C0–C4 (cumulative, deterministic): manifest observed /
  live-402 OK / bound / stable / tamper-monitored.
- `conformance_check.py` self-test CLI + GitHub Action snippet.
- `conformance-badge.js` embed widget.
- `conformance` field per row in `rank.json` and in `/api/grade` responses.
- Scope note (same-day): the platform provides **zero LLM compute** —
  payment agents bring their own model inference; PayCensus sells evidence,
  never compute.

## v0.1.1 — 2026-12-23

- Machine submission channel: `POST https://agent.paycensus.com/api/submit`
  with `{"domain": "..."}` — the server live-checks `/.well-known/x402.json`
  and queues the domain into the daily probe (20 submissions/day/IP, no key).
- Open submissions carry observed payTo evidence (`proven=false`) and become
  rankable only via on-chain settlement facts; DNS TXT verification remains
  the sole identity path (C2+).
- C0 evidence sources now include the submission channel
  (`402 harvest / well-known probe / POST /api/submit`).
