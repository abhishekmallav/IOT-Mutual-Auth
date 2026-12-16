# ESP32 authenticated telemetry · Protocol Specification v1.1

This is the design specification. The [lab implementation](../../v11/README.md) also experiments with multiple pending receipts and volatile enrollment. Follow the [firmware guide](../../FLASHING.md) for current commands and the [experiment report](../../REPORT.md) for measured results. Neither the new options nor the lab recovery behavior change the original model assumptions.

16 December 2026 · Research specification · [Original v1](../protocol.md) · [Original findings](../verification/README.md)

Read [wire format and credentials](protocol.md) together with [peer state machines and recovery](operations.md). Both are normative. The [22 conformance cases](conformance.md) and [eight formal models with results](verification/README.md) distinguish checked properties from future implementation tests.

## What changed after review

| Finding | v1.1 decision | Evidence |
|---|---|---|
| Renewal could start before the sensor saw 23 | A master in BARRIER cannot renew. A new 14 ACTIVATED or a qualifying sample proves activation. REQUEST names its prior generation. | [Renewal invariant](verification/renewal.smt2), [retry](verification/retry.smt2), C13–C16 |
| Flight timeout shorter than candidate lifetime | Separate flight retries, candidate expiration, setup deadline, inter-attempt holdoff and episode cutoff. Report an outage when the budget expires. | [Recovery bounds](verification/recovery.smt2), C17–C18 |
| Software signing exposes bytes to RAM | Explicit LAB and SEALED policies. No implicit downgrade. The inspected backend is restricted to LAB. | [Enrollment](protocol.md), C19 |
| Queue check could go stale | Revalidate authorization, generation, stream, acquisition, age and slot credit together at consumption. | [Handoff](verification/handoff.smt2), [freshness](verification/freshness.smt2), C08 and C21 |
| Delayed data does not establish liveness | Report peer session, unique activity, admission, release and reachability separately. | [Admission](operations.md), C22 |
| One-byte library default conflicts with eight-byte IDs | Require effective connection-ID capacity ≥8 and an explicit build and key-provider check. | [ESP-IDF gates](conformance.md) |
| Extra traffic affects the energy claim | Count completion, retries, awake guard, failed recovery and actual releases. | [Layout and measurement checks](conformance.md) |

**Wire change.** Profile v1.1 uses byte 0x02 throughout framing and exporter context. Reprovision the revision and start a fresh session on both ends. The 76-byte sample is unchanged in size. The new confirmation costs 58 bytes on an ideal renewal. A standalone renewal now costs 212 bytes. Piggybacking adds 174 bytes to an existing receipt transaction. These are profile bytes only.

**Decision boundary.** The formal checks support this revision under their documented assumptions. Board and library integration, independent cryptographic vectors, runtime state-machine tests and physical measurements remain open. No firmware is part of this revision.
