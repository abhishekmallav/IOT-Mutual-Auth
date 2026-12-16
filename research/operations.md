# Peer state machines, renewal and recovery

Normative companion to [research profile v1](protocol.md) · [Conformance cases](conformance.md)

## 1. State and precedence

Maintain one live session and at most one handshake candidate per enrolled pair. Each tracks its own exchange identifier, timers, flight cache and, once available, SID, keys, directional counters and replay state. A candidate has no sample authority. A revocation, local reset, missing entropy or uncertain nonce state overrides every other transition. Cancel dependent application work and wipe affected secrets. A disabled device cannot be reenabled by radio traffic.

Dispatch only after framing, direction, peer and state checks. A protected message additionally needs the correct SID, valid tag and replay processing. Unlisted events leave state unchanged with no reply. Process per-peer transitions serially, including timers. Handle revocation and expiry before simultaneous packet events. Check session and anchor generation again when handing off queued work. Use monotonic time for all timeouts. Never let an unsolicited packet extend a timer.

### Successful startup and first reading

| Step | Sensor | Master |
|---|---|---|
| 1 | Send 01 and wait for 02 | Stage candidate and send 02 |
| 2 | Authenticate master and send 03 | Authenticate sensor and send 04, stage application keys |
| 3 | Verify 04 and send READY #1 | Verify READY, replace live session atomically, mark g0 and send ANCHOR #1 |
| 4 | Verify token, mark sensor time and send CONFIRM #2 referencing #1 | Match both reference and token, promote anchor and send CONFIRMED #2 referencing #2 |
| 5 | Verify CONFIRMED, acquire new reading and send SAMPLE #3 | Verify and admit if eligible. Send RECEIPT #3 referencing #3 or attach a future challenge |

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
| WAIT_CONFIRM | 23 matches outstanding 12 | Activate new token, discard old local mark → ACTIVE |
| ACTIVE | Timing mark lost, expiry forecast or result 2 or 5 | Suspend sampling, send 13 → WAIT_ANCHOR |
| Any live state | Authenticated REKEY, control retry exhaustion, session limit or uncertain security state | Invalidate local state → BACKOFF |
| BACKOFF | Delay elapsed, enabled and entropy ready | Fresh 01 → WAIT_2 |

During renewal an older SAMPLE may finish separately. Close its outstanding retry on accepting a new challenge. Late receipts may update diagnostics only. Process a type 22 token using the same freshness rules as 11 even if its receipt is late. An old receipt cannot cancel a newer renewal. For result 1 drop the expired sample and request renewal if the current plan no longer meets the deadline. Result 3 closes the old sample. Result 4 disables the affected stream pending configuration review. A combined challenge takes precedence over a new REQUEST. When in WAIT_ANCHOR for a REQUEST, accept a newer 11 or 22. Initial READY requires 11. Loss of timing during WAIT_CONFIRM requires restarting the session to avoid promoting an unusable token.

### Master transitions per sensor

| State | Event | Action and next state |
|---|---|---|
| DISABLED | Local enrollment | Enable → IDLE |
| IDLE or live | Eligible fresh 01, no candidate | Allocate candidate and send 02 → candidate WAIT_3, live state unchanged |
| Candidate WAIT_3 | Verified 03 | Generate 04, stage keys → candidate WAIT_READY |
| Candidate WAIT_READY | Valid READY #1 | Commit new session, issue 11 → PENDING without old token |
| Candidate pending | Invalid proof or candidate lifetime elapsed | Wipe candidate, retain any still-valid live state |
| ACTIVE | Scheduler chooses renewal or receives 13 | Issue 11 or attach 22 to a new receipt → PENDING with old token |
| PENDING | Matching CONFIRM with token and reference | Promote pending token, retire previous, send 23 → ACTIVE |
| PENDING | 13 while a renewal is outstanding | Resend the exact pending challenge, preserving g0 |
| ACTIVE or PENDING | Valid 20 for confirmed token | Apply admission rules and return 21, or 22 only if ACTIVE and scheduling a new token |
| PENDING | No confirmation after retry budget | Invalidate pending and live context → IDLE. The sensor's own timeout or missing responses triggers a new handshake |
| Live | Renewal of cryptographic session due | Send 24 once, cease issuing anchors, invalidate live session → IDLE. Permit an already staged fresh handshake to finish |
| Any | Revocation | Wipe all state, disable registry entry → DISABLED |

At most one pending token per peer. Record g0 immediately before the **first** release of a challenge, including one inside a receipt. Do not move g0 on retransmission. The sensor records an anchor only after checking the entire challenge, before initiating a new acquisition. Tokens and their generating sequence must match. Ignore challenge sequences no greater than the highest previously processed challenge, except exact duplicates that trigger cached replies. Never reinstate a retired token. A sensor that has already lost a timing mark must restart if a duplicate is its only evidence.

Old confirmed samples remain eligible during PENDING only while their original mark is valid. At promotion discard queued samples dependent on the retired mark. If the master alone loses timing continuity but retains trustworthy session and replay state, purge old timing evidence and send a new 11. If a pending exchange was interrupted or the security lifetime clock is also uncertain, start over with a new session instead.

## 2. Replay, reliability and bounded storage

Per direction keep highest verified sequence h and a 64-bit bitmap with bit zero for h. Start at h=0, bitmap zero. Reject zero and values over the configured limit. For a verified new number n above h, shift the bitmap left by n−h, clearing it if the difference is at least 64, set bit zero and advance h. For n≤h reject distances ≥64, otherwise reject a set bit or set the corresponding missing bit. Never advance on tag failure. Serialize the update with acceptance. Authenticate and validate type and length before committing. Semantic rejection still consumes the sequence. Acquisition order and control references are checked independently.

Cache exact incoming datagram and matching reply bytes for one handshake per pair, the latest READY, token exchange, REQUEST and latest sample transaction. Hold at most one outstanding SAMPLE per device. Cache only within the retransmission lifetime, and invalidate on replacement, revocation or expiry. Exact duplicate bytes from the same endpoint may cause only their still-relevant cached reply, never a repeated state change, new nonce allocation, re-anchoring, delivery or slot credit. Suppress stale challenge replies after retirement. A byte-different duplicate is discarded. An uncached duplicate is ignored. Reply cache misses recover by timeout. Cap duplicate replies to one per retry interval per transaction.

| Waiting for | Retry owner and action |
|---|---|
| 02 or 04 | Sensor resends exact 01 or 03. Master answers duplicate 01 with 02 and duplicate 03 with 04 while the candidate remains valid |
| 11 after READY | Sensor retries READY. Master resends original 11 while pending |
| 11 after REQUEST | Sensor retries REQUEST. Master repeats existing challenge without starting a second renewal |
| 12 after 11 or 22 | Master retries exact 11 or 22. Sensor repeats cached 12 with original anchor mark |
| 23 after 12 | Sensor retries exact 12. Master repeats original 23, without promoting twice |
| 21 or 22 after 20 | Sensor retries unchanged 20 at most once if predicted useful and its next observation is not blocked. No response counts as unknown delivery. Never regenerate the same acquisition under a fresh token |

**Provisional laboratory constants.** Initial control timeout 250 ms. After retries wait 500, 1000 and 2000 ms respectively. Three retries after the original, then give up at 3750 ms. Candidate and response-cache lifetime 15 seconds from creation, never extended by duplicates. After failure wait a uniformly randomized interval from zero to min(30 s, 0.5 s × 2^k), where k counts consecutive failed establishment attempts starting at zero. Reset k only on confirmed ACTIVE. The master admits at most two new candidates per enrolled peer per second and one outstanding candidate per peer. Unknown addresses receive no response. Match retransmissions before rate limiting new attempts. Handshake candidate expiry wins over delayed retry. These values require measurement. Schedule a continuous awake interval covering each control transaction. Unexpected sleep does not stop the timeout clock.

For data wait until the earlier of 250 ms, next scheduled acquisition or local useful lifetime. After one optional retry, allow at most another 250 ms bounded by those same deadlines. Close and count a missing receipt even if a retry was skipped. Three consecutive unacknowledged transactions trigger a fresh handshake. Reset this count on matching receipt. Silent sensors with no traffic revalidate before their next demand if the session expired. A missing receipt proves neither loss nor rejection.

**Cryptographic lifetime.** Both sides independently retire the session at 24 hours from local key derivation or 2^24 distinct records sent or received in either direction, whichever comes first. Enforce the limit on sequence value as well. Start replacement at 23 hours or sequence 2^24−1024. The sensor initiates. A master reaching its own soft limit sends REKEY if possible. Hard limits prohibit even cached replies. Treat uncertain lifetime as expired. These are conservative research policy choices, separate from timing renewal.

## 3. Admission and use

1. Match bearer, address, enabled registry, sensor ID, live SID, direction, tag and replay window. Reject structural errors silently. Validate manifest membership or reply 4. Never mutate nonce, replay or timing state based on unauthenticated metadata.
2. Validate the confirmed token or reply 2. For a known token require acquisition greater than the highest authenticated acquisition seen for that stream, else reply 3. Advance that high-water mark and invalidate older queued values, even if the new observation later expires. A late older reading must never roll the stream back.
3. Use integer microseconds and widened checked arithmetic. With R = 1,000,000, calculate B = ceil((G+qg)R/(R−rhoGppm)) and L = floor(max(0,d−qs)R/(R+rhoSppm)). G is master elapsed from g0, d is authenticated elapsed. Check consistency exactly by cross multiplication before rounding. If (d−qs) clipped at zero times (R−rhoGppm) exceeds (G+qg) times (R+rhoSppm), reply 5 and require renewed evidence. Reject overflow or discontinuity. The research fallback L=0 is disabled in this profile.
4. Compute U = B−max(0,L−bs)+bu. If U>D reply 1. Otherwise queue at most the latest eligible reading per stream and reply 0. At actual handoff recompute with current G, checking authorization, same session, token, latest acquisition and remaining post-check bound. If delayed beyond bu, do not consume without a new check. Invalidate on any failure. At most one distinct required slot earns credit per acquisition. A receipt is not a second authorization.
5. Keep independent counters for authenticated packets, admitted readings, releases, misses, late samples, unverified timing, replay, invalid tag, unknown peer, unsupported stream, handshake failure, queue overflow and restart. Never label every drop malicious. Active peers have confirmed timing and recent verified activity within three longest configured stream periods, capped by session expiry. Show sleeping and expired peers separately.

## 4. Adaptive renewal policy

Use the [planning derivation](scheduling.md) with all times in microseconds. For each peer and stream compute a=(1+ρg)/(1−ρg), c=(1−ρs)/(1+ρs), K=a(δ+r)+2qg/(1−ρg)+2qs/(1+ρs)+bs+bu and H=(D−K)/(a−c). Convert ppm to fractions. Round K up and H down. If K>D mark the plan uncertifiable. If a=c and K≤D set H infinite subject to session limits. Zero horizon means immediate acquisition only. Planning values never replace the actual verifier.

**Inputs.** Before a run record demand periods and phases, wake windows, candidate transmission opportunities and costs, planning delay allowances δ (challenge to sensor mark) and r (sampling mark to check), renewal completion allowance F including retries, and radio reservations. Use measured per-mode estimates or clearly labeled pilot assumptions. A forecast is not a deadline guarantee. If no estimates exist, use a standalone challenge for each acquisition as the initial control. Do not infer a one-way bound from half of RTT.

**Decision rule.** Replan at each wake, receipt opportunity, demand change, loss, reset, confirmation and timer deadline. Use the master clock for the calendar. Convert each duration to an upper real-time bound with gateway rate and interval uncertainty. For planning a future acquisition use the latest permitted acquisition mark, or its use deadline as a conservative substitute. Compute horizon from original g0, which is earlier than the sensor mark.

1. For each required occasion through at least the first projected uncovered demand per stream, test whether its latest mark falls within H and the current session. Ignore nonconfirmed evidence. Determine each peer's earliest uncovered demand and the streams sharing it. If a horizon is infinite use the next session deadline as a planning boundary. For an uncertifiable stream schedule a fresh challenge if feasible, report forecast risk and retain the hard gate.
2. Enumerate common awake opportunities through that demand. A renewal must finish before intended acquisition, allowing F. Its start must also be recent enough to cover that acquisition under H. Reserve radio time in both directions and for the observation. An existing receipt may carry 22 only if actually being sent. Its benefit begins after confirmation. No overlapping renewals per peer.
3. Sort peers by fewest remaining opportunities, then earliest last feasible opportunity, then lowest numeric sensor ID. For each, reserve the feasible opportunity with lowest incremental total energy, breaking ties toward the latest feasible start. Include wake, receive, transmit, crypto and confirmation costs. Remove conflicting resources after each reservation. Treat a future piggyback as conditional and hold a standalone fallback where possible. Replan if it disappears. Honor existing in-flight reservations first.
4. Execute only due actions. Send 11 standalone or 22 on an eligible receipt. Pending evidence never earns coverage. If no opportunity remains, mark a projected miss, attempt a best-effort fresh exchange in otherwise unused capacity and report actual coverage at use. No priority or emergency exception bypasses authentication.
5. A sensor independently requests renewal on lost continuity, missing evidence or predicted expiry using its own elapsed upper bound (z+qs)/(1−ρs) compared with H, when planning parameters are shared. Otherwise the master controls predictive renewal. Session rotation overrides all timing plans.

This is an online heuristic with no optimality claim. Enforce maximum missed runs and minimum coverage as evaluation constraints in the [offline benchmark](scheduling.md). Compare identical radio budgets and report violations instead of counting a skipped reading as an energy saving.
