# Peer state machines, renewal and recovery

Normative companion to [research profile v1.1](protocol.md) · [Conformance cases](conformance.md)

## 1. State and precedence

Maintain one live session and at most one handshake candidate per enrolled pair. Each tracks its own exchange identifier, timers, flight cache and, once available, SID, keys, directional counters and replay state. A candidate has no sample authority. A revocation, local reset, missing entropy or uncertain nonce state overrides every other transition. Cancel dependent application work and wipe affected secrets. A disabled device cannot be reenabled by radio traffic.

Dispatch only after framing, direction, peer and state checks. A protected message additionally needs the correct SID, valid tag and replay processing. Unlisted events leave state unchanged with no reply. Check control eligibility against the current state and reference before consuming a replay bit. An exact cached retry may solicit its current reply before this gate. A cryptographically verified but premature control has no other effect. A structurally valid SAMPLE consumes its sequence even when semantically rejected. Process per-peer transitions serially, including timers. Handle revocation and expiry before simultaneous packet events. Check session and anchor generation again when handing off queued work. Use monotonic time for all timeouts. Never let an unsolicited packet extend a timer.

### Successful startup and first reading

| Step | Sensor | Master |
|---|---|---|
| 1 | Send 01 and wait for 02 | Stage candidate and send 02 |
| 2 | Authenticate master and send 03 | Authenticate sensor and send 04, stage application keys |
| 3 | Verify 04 and send READY #1 | Verify READY, replace live session atomically, mark g0 and send ANCHOR #1 |
| 4 | Verify token, mark sensor time and send CONFIRM #2 referencing #1 | Match reference and token, retire old evidence, send CONFIRMED #2 referencing #2 and enter BARRIER |
| 5 | Verify 23, commit local anchor and enqueue ACTIVATED #3 referencing #2 | Verify 14 and open the renewal gate |
| 6 | Acquire a new reading and send SAMPLE #4 | Verify and admit if eligible. Send RECEIPT #3 referencing #4 or attach a future challenge |

Numbers after # are directional record sequences in this loss-free example. Only the initial sequence in each direction is fixed. On the sensor, starting a fresh handshake stops sampling and invalidates the old local context. On the master an old live session remains governed by its original limits until authenticated READY on a valid candidate. Replacement invalidates old caches, queued values, tokens and candidates. A delayed READY cannot reactivate a discarded candidate.

### Sensor transitions

| State | Event | Action and next state |
|---|---|---|
| DISABLED | Trusted provisioning complete, enabled and ready | Start fresh 01 → WAIT_2 |
| WAIT_2 | Verified 02 for candidate | Send 03 → WAIT_4 |
| WAIT_4 | Verified 04 | Derive keys, send READY → WAIT_ANCHOR |
| WAIT_ANCHOR | Verified 11 | Record anchor after verification, send 12 → WAIT_CONFIRM |
| ACTIVE | Demand and valid timing path | Acquire after anchor, send 20 and track one outstanding sample → ACTIVE |
| ACTIVE | Matching 21 or 22 | Resolve sample result. For 22 process the token even if the receipt refers to an already closed sample |
| ACTIVE | New 11 or 22 | Suspend new acquisition, record anchor and send 12 → WAIT_CONFIRM |
| WAIT_CONFIRM | 23 matches outstanding 12 | Commit new token, discard old mark, cache and enqueue 14 before permitting acquisition → ACTIVE |
| ACTIVE | Timing mark lost, expiry forecast or result 2 or 5 | Suspend sampling, send 13 → WAIT_ANCHOR |
| Any live state | Authenticated REKEY, control retry exhaustion, session limit or uncertain security state | Invalidate local state → BACKOFF |
| BACKOFF | Delay elapsed, enabled and entropy ready | Fresh 01 → WAIT_2 |

If activation cannot be cached and queued, invalidate the session. Keep 14 available for duplicate 23 while ACTIVE or requesting another renewal. A duplicate never moves the anchor mark. An exact 23 received while waiting for a requested replacement may still recover a lost 14. The sensor stays reachable through the final retry window (at least 3.75 s plus radio and clock guard from sending 14 unless it sees proof of master activation first). Count this listening cost. Proof is a new challenge for the next generation or a matching receipt admitting a new-token sample. On control state loss, abort rather than reconstruct control references.

During renewal an older SAMPLE may finish separately. Close its outstanding retry on accepting a new challenge. Late receipts may update diagnostics only. Process a type 22 token using the same freshness rules as 11 even if its receipt is late. An old receipt cannot cancel a newer renewal. For result 1 drop the expired sample and request renewal if the current plan no longer meets the deadline. Result 3 closes the old sample. Result 4 disables the affected stream pending configuration review. A combined challenge takes precedence over a new REQUEST. When in WAIT_ANCHOR for a REQUEST, accept a newer 11 or 22. Initial READY requires 11. Loss of timing during WAIT_CONFIRM requires restarting the session to avoid promoting an unusable token.

### Master transitions per sensor

| State | Event | Action and next state |
|---|---|---|
| DISABLED | Local enrollment | Enable → IDLE |
| IDLE or live | Eligible fresh 01, no candidate | Allocate candidate and send 02 → candidate WAIT_3, live state unchanged |
| Candidate WAIT_3 | Verified 03 | Generate 04, stage keys → candidate WAIT_READY |
| Candidate WAIT_READY | Valid READY #1 | Commit new session, issue 11 → PENDING without old token |
| Candidate pending | Invalid proof or candidate lifetime elapsed | Wipe candidate, retain any still-valid live state |
| ACTIVE | Scheduler chooses renewal or receives 13 naming current anchor | Issue 11 or attach 22 to a new receipt → PENDING with old token |
| PENDING | Matching CONFIRM with token and reference | Retire prior mark and queue, pin new token, cache and send 23 → BARRIER |
| BARRIER | Matching 14 for outstanding 23 and token | Open renewal gate → ACTIVE |
| BARRIER | New-token 20 passes all admission checks | Treat as proof of sensor activation, open gate, admit once and send plain 21 → ACTIVE |
| BARRIER | Invalid or late 20 | Apply normal rejection rules. Stay BARRIER. No 22 |
| BARRIER | Scheduler demand or matching 13 | Defer demand, retry exact 23 within budget. Do not issue 11 or 22. Re-evaluate once ACTIVE |
| BARRIER | Activation wait exhausted | Purge session, marks, queues and replies → IDLE |
| PENDING | 13 naming the prior confirmed anchor while renewal is outstanding | Resend the exact pending challenge, preserving g0 |
| ACTIVE or PENDING | Valid 20 for confirmed token | Apply admission rules and return 21, or 22 only if ACTIVE and scheduling a new token |
| PENDING | No confirmation after retry budget | Invalidate pending and live context → IDLE. The sensor's own timeout or missing responses triggers a new handshake |
| Live | Renewal of cryptographic session due | Send 24 once, cease issuing anchors, invalidate live session → IDLE. Permit an already staged fresh handshake to finish |
| Any | Revocation | Wipe all state, disable registry entry → DISABLED |

**Barrier invariant.** For the same session, generation j+1 cannot start until the sensor has processed 23 for generation j. A generation is identified by SID, anchor sequence and token. A qualifying 20 is possible only after the sensor enqueues 14. A delayed 14 after equivalent proof is a no-op. Coalesce deferred scheduler triggers, retaining at most one request for the current generation. On opening the gate, discard stale requests, resolve valid renewal intent once, and clear it. If a deferred request is still relevant issue 11 separately. Never put a new challenge in the barrier-closing receipt. If an invalidated token is awaiting completion, restart the session. Reject old control references even if within the replay window.

At most one pending token per peer. Record g0 immediately before the **first** release of a challenge, including one inside a receipt. Do not move g0 on retransmission. The sensor records an anchor only after checking the entire challenge, before initiating a new acquisition. Tokens and their generating sequence must match. Ignore challenge sequences no greater than the highest previously processed challenge, except exact duplicates that trigger cached replies. Never reinstate a retired token. A sensor that has already lost a timing mark must restart if a duplicate is its only evidence.

Old confirmed samples remain eligible during PENDING only while their original mark is valid. At promotion discard queued samples dependent on the retired mark. If the master alone loses timing continuity but retains trustworthy session and replay state, purge old timing evidence and send a new 11. If a pending exchange or barrier was interrupted or the security lifetime clock is also uncertain, start over with a new session instead.

## 2. Replay, reliability and bounded storage

Per direction keep highest verified sequence h and a 64-bit bitmap with bit zero for h. Start at h=0, bitmap zero. Reject zero and values over the configured limit. For a verified new number n above h, shift the bitmap left by n−h, clearing it if the difference is at least 64, set bit zero and advance h. For n≤h reject distances ≥64, otherwise reject a set bit or set the corresponding missing bit. Never advance on tag failure. Serialize the update with acceptance. Authenticate and validate type and length before committing. A data rejection still consumes the sequence. Apply the control eligibility gate in §1 before committing control replay state. Acquisition order and control references are checked independently.

Cache exact incoming datagram and matching reply bytes for one handshake per pair, the latest READY, token exchange including 23 → 14, REQUEST and latest sample transaction. Hold at most one outstanding SAMPLE per device. Cache only within the retransmission lifetime, and invalidate on replacement, revocation or expiry. Exact duplicate bytes from the same endpoint may cause only their still-relevant cached reply, never a repeated state change, new nonce allocation, re-anchoring, delivery or slot credit. Suppress stale challenge replies after retirement. A byte-different duplicate is discarded. An uncached duplicate is ignored. Reply cache misses recover by timeout. Cap duplicate replies to one per retry interval per transaction.

| Waiting for | Retry owner and action |
|---|---|
| 02 or 04 | Sensor resends exact 01 or 03. Master answers duplicate 01 with 02 and duplicate 03 with 04 while the candidate remains valid |
| 11 after READY | Sensor retries READY. Master resends original 11 while pending |
| 11 after REQUEST | Sensor retries REQUEST. Master repeats existing challenge without starting a second renewal |
| 12 after 11 or 22 | Master retries exact 11 or 22. Sensor repeats cached 12 with original anchor mark |
| 23 after 12 | Sensor retries exact 12. Master repeats original 23, without reopening the gate or promoting twice |
| 14 after 23 | Master retries exact 23 until matching 14 or qualifying 20. Sensor repeats cached 14. No new challenge before proof |
| 21 or 22 after 20 | Sensor retries unchanged 20 at most once if predicted useful and its next observation is not blocked. No response counts as unknown delivery. Never regenerate the same acquisition under a fresh token |

**Provisional laboratory constants.** Initial control timeout 250 ms. After retries wait 500, 1000 and 2000 ms respectively. Three retries after the original, then give up at 3750 ms. Candidate and response-cache lifetime 15 seconds from creation, never extended by duplicates. After a failed setup, apply the recovery calendar below. No exponential delay is added. The master admits at most two new candidates per enrolled peer per second and one outstanding candidate per peer. Unknown addresses receive no response. Match retransmissions before rate limiting new attempts. Handshake candidate expiry wins over delayed retry. These values require measurement. Schedule a continuous awake interval covering each control transaction. Unexpected sleep does not stop the timeout clock.

**Recovery calendar.** The 3.75 s limit is per outstanding flight. It never promises reconnection. Start the local recovery clock on startup or known invalidation outside an existing episode. A failed attempt inside an episode consumes that attempt and never restarts the episode clock. An interrupting new local reset starts a new clock and is logged separately. Sensor failures discard keys and enter BACKOFF. Failed master candidates leave a still-valid live context intact. Without a live context the master returns to IDLE and waits for 01. Invalid unrelated traffic cannot restart any clock.

- Reserve a continuous common-awake service window of 24 s per setup attempt, including the barrier. Use a fresh X and ephemeral keys per attempt. Abort an incomplete attempt at its 24 s deadline. Stop the attempt timer on local ACTIVE. The master still enforces its own deadline for 14. A 15 s half-open candidate is measured from 01 admission until READY, separately from the installed context. Reset neither budget on retries.
- After a setup failure wait at least 16 real seconds from failure, then add independent uniform jitter of 0–1 s. Use rate-adjusted timers so the minimum holdoff exceeds the longest possible 15 s candidate lifetime. Enforce master candidate expiry by 15 real seconds using its rate and uncertainty bounds. This covers a candidate already present at failure, not a late first arrival of 01. Retain the single-candidate cap. Never replace live state on 01. Duplicate or stale traffic cannot extend a candidate. If a delayed 01 creates new contention, apply the same budget and report a miss.
- In a 90 s episode start immediately if possible and fit at most two full attempts. Wait for an eligible wake window only when 24 s remain. If fewer remain, report unavailable and stop the episode. Two full attempts and maximum holdoff use 65 s, leaving 25 s of combined wake deferral. If both fail, report unavailable immediately. After failure request operator-visible recovery status and continue with a new episode after 30 s cooldown unless disabled. Keep security checks in force. For uncertain clocks abort and require a trustworthy timer before retry. Use conservative upper elapsed estimates for hard deadlines and lower elapsed estimates for minimum waits. The budget is a local stop rule, never a delivery guarantee.
- The 25 s allowance includes wake delays, timer rounding and any excess of rate-adjusted holdoff over 17 s. If those costs exceed the allowance, the episode cutoff wins. A master candidate uses its own clock starting on 01 admission. Never grant an additional 24 s on READY. The peers need not expire simultaneously.
- Until the master has observed activation, expose the pair as synchronizing. Sensor ACTIVE alone cannot establish end-to-end service. An undetected remote reset has no bounded detection time without traffic. The missing-receipt and idle rules below trigger detection. A revocation cancels attempts and cooldown.

For data wait until the earlier of 250 ms, next scheduled acquisition or local useful lifetime. After one optional retry, allow at most another 250 ms bounded by those same deadlines. Close and count a missing receipt even if a retry was skipped. Three consecutive unacknowledged transactions trigger a fresh handshake. Reset this count on matching receipt. Silent sensors with no traffic revalidate before their next demand if the session expired. A missing receipt proves neither loss nor rejection.

**Cryptographic lifetime.** Both sides independently retire the session at 24 hours from local key derivation or 2^24 distinct records sent or received in either direction, whichever comes first. Enforce the limit on sequence value as well. Start replacement at 23 hours or sequence 2^24−1024. The sensor initiates. A master reaching its own soft limit sends REKEY if possible. Hard limits prohibit even cached replies. Treat uncertain lifetime as expired. These are conservative research policy choices, separate from timing renewal.

## 3. Admission and use

1. Match bearer, address, enabled registry, sensor ID, live SID, direction, tag and replay window. Reject structural errors silently. Validate manifest membership or reply 4. Never mutate nonce, replay or timing state based on unauthenticated metadata.
2. Validate the confirmed token or reply 2. For a known token require acquisition greater than the highest authenticated acquisition seen for that stream, else reply 3. Advance that high-water mark and invalidate older queued values, even if the new observation later expires. A late older reading must never roll the stream back.
3. Use integer microseconds and widened checked arithmetic. With R = 1,000,000, calculate B = ceil((G+qg)R/(R−rhoGppm)) and L = floor(max(0,d−qs)R/(R+rhoSppm)). G is master elapsed from g0, d is authenticated elapsed. Check consistency exactly by cross multiplication before rounding. If (d−qs) clipped at zero times (R−rhoGppm) exceeds (G+qg) times (R+rhoSppm), reply 5 and require renewed evidence. Reject overflow or discontinuity. The research fallback L=0 is disabled in this profile.
4. Compute U = B−max(0,L−bs)+bu. If U>D reply 1. Otherwise queue at most the latest eligible reading per stream and reply 0. At actual handoff recompute with current G, checking authorization, same session, token, latest acquisition and remaining post-check bound. If delayed beyond bu, do not consume without a new check. Invalidate on any failure. At most one distinct required slot earns credit per acquisition. A receipt is not a second authorization.
5. The linearization point of release is the consumer's committed read under the same per-peer serialization as revocation, session replacement, anchor retirement, stream supersession and slot credit. Capture a generation-stamped queue reference including configuration revision, session, anchor, stream and acquisition. Compare all fields to live state and re-evaluate U at that point. Revocation and expiration win ties. Never export an unchecked queue pointer as current data. After preemption or deferred use, repeat the check before consumption if the age budget or authority could have changed. An external consumer must implement equivalent checking or receive historical data only.
6. Keep independent counters for authenticated packets, admitted readings, releases, misses, late samples, unverified timing, replay, invalid tag, unknown peer, unsupported stream, handshake failure, queue overflow and restart. Never label every drop malicious. Report session state, last unique authenticated activity, last admitted acquisition, last release and reachability separately. Duplicates never refresh activity. Label activity recent only within three longest configured periods, capped by session lifetime. Show sleeping, synchronizing, unavailable, expired and revoked separately. Receipt of in-flight data cannot prove current liveness.

## 4. Adaptive renewal policy

Use the [planning derivation](../scheduling.md) with all times in microseconds. For each peer and stream compute a=(1+ρg)/(1−ρg), c=(1−ρs)/(1+ρs), K=a(δ+r)+2qg/(1−ρg)+2qs/(1+ρs)+bs+bu and H=(D−K)/(a−c). Convert ppm to fractions. Round K up and H down. If K>D mark the plan uncertifiable. If a=c and K≤D set H infinite subject to session limits. Zero horizon means immediate acquisition only. Planning values never replace the actual verifier.

**Inputs.** Before a run record demand periods and phases, wake windows, candidate transmission opportunities and costs, planning delay allowances δ (challenge to sensor mark) and r (sampling mark to check), renewal completion allowance F including 14, retries and listening guard, and radio reservations. Use measured per-mode estimates or clearly labeled pilot assumptions. A forecast is not a deadline guarantee. If no estimates exist, use a standalone challenge for each acquisition as the initial control. Do not infer a one-way bound from half of RTT.

**Decision rule.** Replan at each wake, receipt opportunity, demand change, loss, reset, confirmation and timer deadline. Use the master clock for the calendar. Convert each duration to an upper real-time bound with gateway rate and interval uncertainty. For planning a future acquisition use the latest permitted acquisition mark, or its use deadline as a conservative substitute. Compute horizon from original g0, which is earlier than the sensor mark.

1. For each required occasion through at least the first projected uncovered demand per stream, test whether its latest mark falls within H and the current session. Ignore nonconfirmed evidence. Determine each peer's earliest uncovered demand and the streams sharing it. If a horizon is infinite use the next session deadline as a planning boundary. For an uncertifiable stream schedule a fresh challenge if feasible, report forecast risk and retain the hard gate.
2. Enumerate common awake opportunities through that demand. A renewal must finish before intended acquisition, allowing F. Its start must also be recent enough to cover that acquisition under H. Reserve radio time in both directions and for the observation. An existing receipt may carry 22 only if actually being sent. Its benefit begins after confirmation. No overlapping renewals per peer. Treat BARRIER as a reserved in-flight exchange. Only ACTIVE can start renewal.
3. Sort peers by fewest remaining opportunities, then earliest last feasible opportunity, then lowest numeric sensor ID. For each, reserve the feasible opportunity with lowest incremental total energy, breaking ties toward the latest feasible start. Include wake, receive, transmit, crypto and confirmation costs. Remove conflicting resources after each reservation. Treat a future piggyback as conditional and hold a standalone fallback where possible. Replan if it disappears. Honor existing in-flight reservations first.
4. Execute only due actions. Send 11 standalone or 22 on an eligible receipt. Pending evidence never earns coverage. If no opportunity remains, mark a projected miss, attempt a best-effort fresh exchange in otherwise unused capacity and report actual coverage at use. No priority or emergency exception bypasses authentication.
5. A sensor independently requests renewal on lost continuity, missing evidence or predicted expiry using its own elapsed upper bound (z+qs)/(1−ρs) compared with H, when planning parameters are shared. Otherwise the master controls predictive renewal. Session rotation overrides all timing plans.

This is an online heuristic with no optimality claim. Enforce maximum missed runs and minimum coverage as evaluation constraints in the [offline benchmark](../scheduling.md). Compare identical radio budgets and report violations instead of counting a skipped reading as an energy saving.
