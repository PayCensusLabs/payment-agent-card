# Payment Agent Card (PAC)

**An open standard for how machine-payable agents declare themselves — and how those declarations are conformance-tested deterministically.**

Maintained by [PayCensus](https://paycensus.com) · Spec of record: https://agent.paycensus.com/spec/ · MIT licensed.

**Where it shows up**: per-endpoint `conformance` (C0–C4) appears in the [Agent Trust Rank](https://agent.paycensus.com/) (`rank.json` / `/api/grade`) and in PayCensus's distribution surface — [discover.html](https://agent.paycensus.com/discover.html), `GET /api/discover?min_conformance=2`, MCP tool `agent_discover`. Distribution covers rankable endpoints only — **listed ≠ endorsement** ([Neutrality Charter](https://agent.paycensus.com/standard.html#charter)).

## Why

Machine-payable endpoints (x402, MPP, future rails) today have:

- wire protocols (x402, draft-tempo-charge) — how money moves,
- informal manifest conventions (`/.well-known/x402.json`) — fields are free-form, unversioned, untested,
- no standard for **what an agent declares about itself** and **how those declarations are verified**.

PAC fills that layer. It defines:

1. **The manifest** — a versioned schema riding on the existing `/.well-known/x402.json` discovery path (nothing breaks; PAC fields are additive).
2. **Conformance levels C0–C4** — cumulative, deterministic, no self-attestation:

| Level | Check | Evidence |
|---|---|---|
| **C0** | manifest observed, required fields present | 402 harvest / well-known probe |
| **C1** | live-402 OK today (well-formed accepts payload) | daily live probe |
| **C2** | bound — live payTo is domain-verified **and** signature-proven | trust verification ladder |
| **C3** | stable — C2 + zero payTo-drift strikes + liveness | drift monitor + probe history |
| **C4** | tamper-monitored — C3 + active Tamper Watch | watch subscriptions |

3. **A self-test tool** — `conformance_check.py` (dependency-free) + GitHub Action, so conformance becomes part of the agent development workflow (think eslint for payment endpoints).

## Boundaries (deliberate)

- PAC **references** wire protocols, never replaces them: x402 and MPP define how money moves; PAC defines how an agent declares itself and how that is tested.
- **Zero LLM compute**: PayCensus never provides model inference. Every conformance check and rating is deterministic and recomputable on public data; payment agents embed their own LLM/compute. The platform sells evidence, not compute.
- Declared fields are **never scored**. Declared vs observed are separate calibers everywhere in the PayCensus stack.
- Settlement **performance** is rated separately by [PCETS](https://agent.paycensus.com/standard.html) — PAC is eligibility, PCETS is performance.
- Governance: public RFCs via PRs; every spec version and conformance dataset is hash-chained into the [daily Bitcoin-anchored snapshot](https://paycensus.com/data/anchoring.json). The [Neutrality Charter](https://agent.paycensus.com/standard.html#charter) binds the standard: no paid conformance, full inclusion, protocol first-class.

## Use

```bash
python conformance_check.py example.com
# C0 manifest observed ........ PASS
# C1 live-402 OK .............. PASS (2/2 endpoints)
# C2 bound .................... FAIL (verify + prove at trust.paycensus.com)
# result: C1
```

Show your level on your site:

```html
<script src="https://agent.paycensus.com/conformance-badge.js" data-domain="your.domain" async></script>
```

Live conformance per domain: `GET https://agent.paycensus.com/api/grade?domain=example.com` → `"conformance": 0-4 | null`.

## Reference specimen

PayCensus runs the spec's own reference implementation live on its domain:
a ~100-line, zero-dependency x402 seller agent at
[`specimen/`](specimen/), serving a real 402 challenge at
`https://agent.paycensus.com/specimen/hello`, listed in the census through
the same machine channel everyone uses and labeled `self_owned=true` in the
registry — we list and score ourselves under the same rules
([Neutrality Charter](https://agent.paycensus.com/standard.html#charter)).
It is conformance evidence, not a merchant service.

## RFCs

Open an issue or PR. Spec changes require a version bump of both this repo and the spec-of-record page (`agent.paycensus.com/spec/`), which is then anchored.

## License

MIT — see [LICENSE](LICENSE).

## Self-listing & verification

- **Get on the discovery surface**: `POST https://trust.paycensus.com/api/submit` with `{"url": "<your-endpoint>"}` — free, live manifest check; verified endpoints surface in `/data/discovery.json` and `GET /api/discover`.
- **Trust checkmark**: free domain verification at https://trust.paycensus.com/verify.html — one DNS TXT record (~2 minutes), re-checked daily; verified + proven unlocks PAC conformance C2.
