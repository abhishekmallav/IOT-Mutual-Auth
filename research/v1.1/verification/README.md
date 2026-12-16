# Protocol v1.1 formal verification record

16 December 2026 · [Protocol](../protocol.md) · [Operations](../operations.md) · [Conformance](../conformance.md)

Ran all eight saved SMT-LIB models under Z3 5.5.0, build a73b5d76aeb833b3e5a7cc4be0d5d4a300994b6c. All 29 queries returned their expected statuses. No unknown answers or timeouts. Replay from this directory with `z3 -T:30 renewal.smt2` and repeat for each linked file. Each model is self-contained. SAT means a witness exists, including expected negative controls. UNSAT excludes a witness within that model.

| Input | Observed answers in order | What the queries check |
|---|---|---|
| [Agreement](agreement.smt2) | SAT, UNSAT, SAT | Release reachable. In the ordered flight abstraction a release with missing peer evidence or mismatched epoch is impossible. Skipping initiator verification permits it. Includes 14 enqueue before sampling. |
| [Freshness](freshness.smt2) | SAT, UNSAT, SAT, SAT | Consistent premises. No age above deadline on release. Removing the post-check limit or acquisition lag bound individually allows a stale release. |
| [Atomic handoff](handoff.smt2) | SAT, SAT, UNSAT, SAT | A valid release and an obsolete retained handle are both reachable. Serialized tuple check excludes stale releases. A queue-only permission admits them. Session epoch represents revision and session identity. |
| [Isolation](isolation.smt2) | UNSAT, SAT, SAT | Independent ideal roots isolate the honest peer. Compromised-peer traffic key is reachable. Revealing the honest ephemeral secret defeats this model. |
| [Recovery budget](recovery.smt2) | SAT, UNSAT, SAT, SAT | Feasible schedule. Under the stated limits a pre-existing candidate cannot outlast the holdoff and two attempts fit. One 3.75 s flight is insufficient. A delayed new 01 can still create contention. |
| [Renewal](renewal.smt2) | SAT, SAT, SAT, UNSAT, SAT | Retry recovery after loss, new-token sample completion and multiple renewals after replacement are reachable. Overlapping outstanding generations or an open gate ahead of activation are impossible. Restoring the early opening of v1 admits the race. |
| [Replay](replay.smt2) | UNSAT, UNSAT, SAT | In-window insertion and advancing the high-water mark preserve an accepted record's mark or age it out. Forgetting prior bits permits recurrence. |
| [Retry](retry.smt2) | SAT, UNSAT, SAT | First 14 lost then recovered. Four retry opportunities cannot all fail with at most three lost legs and the modeled timing. Losing all four responses can prevent progress. |

## Interpretation

The v1 counterexample is short. After 12 the master opens the gate while 23 has not yet reached the sensor. A second renewal can then overlap the first. In v1.1 each session starts at generation zero. Issuance moves the master to PENDING. Receiving 12 moves it to BARRIER. Only a matching 14 or an eligible sample can open the gate. Because an honest sensor cannot produce either before receiving 23, the number of issued generations exceeds the number activated by at most one. Deferred demand never changes this invariant.

The renewal model admits arbitrary stuttering, repeated demand, fresh epoch replacement and retained old activation evidence. Freshness of epochs and correct reference matching are assumptions. A timeout followed by successful re-establishment is collapsed into a new epoch. The retry model separately assumes continuous wake, cached responses, no reset or revocation, one available response per delivered attempt and at most 1,999 ms total response delay for a successful attempt. This value is a proof premise derived from the last 2,000 ms timer interval, not a measured latency or proposed acceptance deadline. Classify suppressed, late or unavailable replies as failures. The budget model reserves up to 25 seconds for combined deferrals and extra guard time. None of these models promises eventual communication.

The four inherited properties were rerun. Agreement now includes activation enqueue. Freshness, isolation and replay retain their previous assumptions. The models are compositional checks, not a joint proof over arbitrary concurrent cryptographic sessions. Signature and AEAD verification are ideal. The handoff test explicitly models serialized consumption and cannot establish real firmware locking. It abstracts a previously valid handle using generation symmetry. Sensor accuracy, entropy, revocation delivery, clock bounds, actual packet parsing, secure erasure, hardware key isolation and energy use require separate evidence.
