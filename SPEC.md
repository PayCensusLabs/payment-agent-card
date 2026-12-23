# Payment Agent Card (PAC) Specification — v0.1.1

**Effective 2026-12-23** · Status: stable draft (RFCs welcome) · Spec of record: https://agent.paycensus.com/spec/

## 0. Abstract

PAC defines (1) a versioned manifest schema for machine-payable agents, and
(2) deterministic conformance levels C0–C4 tested against evidence, never
self-attestation. Settlement performance is rated separately by
[PCETS v1.2](https://agent.paycensus.com/standard.html). Wire protocols
(x402, MPP draft-tempo-charge) are referenced, never replaced.

## 1. Manifest

Location: `/.well-known/x402.json` (additive to existing x402 manifests).

| Field | Req | Definition |
|---|---|---|
| `spec` | rec. | `"pac/v0.1"` |
| `endpoints[]` | yes | each: `path`, `method`, `price` (seller-declared), `payTo`, `description` |
| `contact` | yes | operational email (verification mails only) |
| `policy_url` | rec. | machine-readable spend policy (recommended shape: [Agent Spend Policy ASPL/v0.1](https://gate.paycensus.com/spec/)) |
| `refund_policy` | opt | declared commitment (never scored) |
| `sla` | opt | declared commitment (never scored) |
| `docs` | opt | documentation URL |
| `open_source` | opt | public repository URL |

**Caliber rule (normative):** declared fields are never scored. Declared vs
observed values are separate calibers everywhere in the PayCensus stack.

## 2. Conformance levels

Cumulative and deterministic. The canonical continuous evidence source is
the PayCensus census (`conformance` per row in
[`rank.json`](https://agent.paycensus.com/data/rank.json), per domain via
[`/api/grade`](https://agent.paycensus.com/integrate.html)).

| Level | Check | Evidence |
|---|---|---|
| **C0** | manifest observed; required fields present | 402 harvest / well-known probe / POST /api/submit |
| **C1** | live-402 OK today (well-formed accepts payload) | daily live probe |
| **C2** | live payTo is domain-verified **and** signature-proven (bound) | trust verification ladder |
| **C3** | C2 + zero payTo-drift strikes + probe liveness | drift monitor + probe history |
| **C4** | C3 + active Tamper Watch | watch subscriptions |

Rows with no manifest evidence carry `conformance: null` (ranked by PCETS
behaviour only, no conformance claim).

**Getting listed (machine submission):** publish your manifest, then register
it with one call —

```bash
curl -s -X POST https://agent.paycensus.com/api/submit \
  -H "Content-Type: application/json" \
  -d '{"domain": "your.domain"}'
```

No key; 20 submissions/day/IP. The server live-checks `/.well-known/x402.json`
and queues the domain into the daily 05:20 UTC probe; evidence lands in
[`endpoint_registry.json`](https://agent.paycensus.com/data/endpoint_registry.json).
Submission buys visibility, never identity: open submissions carry observed
payTo evidence with `proven=false` and become rankable only via on-chain
settlement facts — C2+ and the identity score floor require DNS TXT
verification.

## 3. Self-test

```bash
python conformance_check.py example.com
```

GitHub Action:

```yaml
- name: PAC conformance
  run: |
    curl -sL -o conformance_check.py \
      https://raw.githubusercontent.com/PayCensusLabs/payment-agent-card/main/conformance_check.py
    python conformance_check.py "${{ vars.ENDPOINT_DOMAIN }}"
```

Badge for listed endpoints (silent when unlisted):

```html
<script src="https://agent.paycensus.com/conformance-badge.js" data-domain="your.domain" async></script>
```

## 4. Governance

**No LLM compute (normative scope rule):** the PayCensus platform provides
zero model inference. Every conformance check, rating and census query is
deterministic and recomputable on public data; payment agents embed their
own LLM/compute. The platform sells evidence (verification, monitoring,
anchored data), never compute.

MIT license · public RFCs via PRs · rules change only with a version bump ·
every version of the spec and of the conformance datasets is hash-chained
into the [daily Bitcoin-anchored snapshot](https://paycensus.com/data/anchoring.json).
The [Neutrality Charter](https://agent.paycensus.com/standard.html#charter)
binds the standard itself: no paid conformance, full inclusion, protocol
first-class.
