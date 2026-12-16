# Profile v1.1 review and conformance plan

[Wire format](protocol.md) · [Operations](operations.md) · [Prior timing tests](../validation.md)

The wire arithmetic and state traces below are design checks. The later [firmware and radio experiments](../../REPORT.md) cover a subset of these cases. Independent interoperability and electrical energy measurements remain open. See [formal verification](verification/README.md) for separate model results. The specified method, suite, timers and thresholds are experimental choices.

## Layout checks

Checked the ten protected record rows against independent sums of their component widths and the 38-byte header-plus-tag overhead. All ten matched. The manifest occupies 1 + 57 × stream count bytes and stays local. The exporter context is 78 bytes before CBOR byte-string wrapping. A protected sample with one signed 32-bit value is 76 bytes. In a loss-free startup the READY, ANCHOR, CONFIRM, CONFIRMED and ACTIVATED records add 250 bytes beyond the four EDHOC flights. A sample with a normal receipt uses 119 bytes. A standalone renewal costs 212 bytes. Piggybacking adds 16 + 58 + 42 + 58 = 174 bytes to an existing exchange, saving 38 profile bytes and one datagram. This is not a measured energy saving.

**Worked encoding.** Synthetic sensor ID 0000002a, SID 0102030405060708, sequence 4, stream 1, acquisition 1, token 10 through 1f hex, elapsed 1,000,000 µs, raw value −25. Fields below are hex, with spaces for readability.

| Item | Expected bytes |
|---|---|
| Header and associated data | 4941 02 20 0000002a 0102030405060708 00000004 0026 |
| Nonce | 0102030405060708 00000004 |
| Plaintext before encryption | 0001 0000000000000001 101112131415161718191a1b1c1d1e1f 00000000000f4240 ffffffe7 |

Only the header, ciphertext and tag go on the wire. The worked layout is not a cryptographic known-answer vector. Confirm the four actual EDHOC body lengths against the 228-byte cap using the selected library. For message_1 the expected bytes are 00 04 58 20, the 32-byte ephemeral public key, 48 and the eight X bytes, giving 45 body bytes.

## Trace review

- **Lost 04.** Sensor remains WAIT_4 and repeats 03. Master WAIT_READY returns original 04. No second set of keys and no change to the old live session. Only verified READY commits.
- **Lost first ANCHOR.** Master is PENDING. Duplicate READY or master timer causes the same token and bytes to be resent with the same g0. Sensor marks the first verified reception. Excess delay can make an otherwise correct reading expire.
- **Lost 23.** Master holds BARRIER. Sensor stays WAIT_CONFIRM and repeats the exact 12. Cached 23 triggers 14. Only proof of activation opens the gate. If the cache has expired, timeout starts a fresh exchange. No measurement depends on unconfirmed receipt at the sensor.
- **Delayed 22.** Sensor can have closed the original SAMPLE transaction. An otherwise valid new token may still initiate confirmation. The old receipt cannot acknowledge a different sample. A duplicate 22 never moves the sensor mark.
- **Renewal crosses a sample.** While PENDING the master may admit an old-token reading. Promotion invalidates an old queued reading before handoff. A later arrival tied to a retired token earns no credit.
- **One-sided restart.** If the sensor restarts it sends a fresh 01, replacing the old state at READY. If the master restarts it ignores unknown SIDs. The sensor eventually exhausts control retries or misses three receipts and starts over. This requires future communication opportunities and eventual delivery.
- **Simultaneous reset.** Both discard transient state. A fresh handshake requires working entropy, valid pins and current revision. A cached old READY cannot commit without the matching staged context.

## Required acceptance tests before research deployment

| ID | Condition | Pass criterion |
|---|---|---|
| C01 | Independent implementations use the same provisioned credentials and deterministic test inputs | Identical credential bytes, EDHOC transcript outputs, exporter context, directional keys, SID and protected records. Never log production keys |
| C02 | Wrong key, role, ID, method, suite, revision, bearer or manifest | No authorized sample or replacement through the mismatched context |
| C03 | Invalid lengths, wrong direction, unknown type, malformed CBOR, surplus bytes | Bounded rejection, no application effect |
| C04 | Bit changes to record header, ciphertext or tag | No receipt or replay advancement from an unauthenticated record |
| C05 | Duplicate, reordered and out-of-window records, including offsets 63 and 64 | At most one admission. Unseen offset 63 can pass the replay window, offset 64 cannot. Stream ordering remains independent |
| C06 | Repeat each transaction after dropping each flight in turn | Exact cached bytes or specified timeout, no double credit or repeated anchor mark |
| C07 | Timing boundary, counter discontinuity, delayed use or pre-anchor buffered input | Follow the timing test oracles. No unverified claim of physical age |
| C08 | Revocation, queued sample and renewal happen together | Revocation wins. No cached reply, new session or queued release |
| C09 | Counter or lifetime limit, entropy unavailable on reset | No further use of expired keys and no startup without entropy |
| C10 | Sustained loss, scarce wake windows or mutually incompatible deadlines | Explicit coverage misses. No widening of deadline or authentication fallback |
| C11 | Clock envelope unknown or sleep stops timing | Invalidate affected evidence. Full handshake if security state or lifetime is uncertain |
| C12 | One sensor credential disclosed in a controlled model | Other sensors retain independent authorization. No claim of truthful measurements for the disclosed credential |
| C13 | Trigger renewal while 23 is delayed | Master stays in BARRIER and sends no new 11 or 22 until activation proof |
| C14 | Drop first 14 on an idle peer | Duplicate 23 gets exact cached 14. Only one anchor mark and one activation |
| C15 | Deliver a verified, timely new-token sample ahead of 14 | Master opens once, replies with 21 and ignores late 14. Invalid samples cannot open the gate |
| C16 | Previous-generation 13 or 14 arrives in a later exchange | Stale reference cannot renew, promote or extend a timer |
| C17 | Reset during WAIT_3 or WAIT_READY with original candidate alive | Failed attempt consumes budget. Already-open candidate expires before next retry under clock premises. Delayed first arrivals may still cause a reported outage |
| C18 | Wake deferral consumes remaining budget | No new attempt without 24 s remaining. Stop on exhaustion, report unavailable and respect cooldown |
| C19 | SEALED policy with software-exporting signer | Enrollment or startup fails closed. No automatic switch to LAB |
| C20 | v1 traffic or 01 version byte with valid legacy credential | Reject before dispatch. Verify 02 in both exporter and protected header |
| C21 | Consumer preempted while revocation, supersession or expiry occurs | Recheck under serialization. Old handle gives no release or credit |
| C22 | A previously unseen in-flight sample arrives after an unobserved remote reset | A timely valid sample may pass. Do not report confirmed current liveness |

## ESP-IDF compatibility gates

Use [the inspected dependencies and source links](../verification/README.md) as the starting reference, ESP-IDF v6.1.1 and libedhoc commit 0363bd3af02265e919e888b60ccffb4606b68f16. Verify actual configuration, not just Kconfig defaults.

- Set CONFIG_LIBEDHOC_MAX_LEN_OF_CONN_ID ≥ 8 on both ends. The inspected default is 1. Require a four-byte kid, full CCS, three private exporter labels 32768–32770, raw 78-byte context and 32/32/8-byte outputs.
- Verify PSA support for Montgomery-255 ECDH, SHA-256, HKDF extract and expand, ChaCha20-Poly1305 and key permissions. The inspected suite 4 backend uses Compact25519 for signing and exports key bytes into RAM. Restrict that path to LAB. For SEALED verify signing by handle and denial of private-key export.
- Check every EDHOC flight fits 228 bytes, all ten record lengths, session entropy after power cycling and timer continuity in each admitted power mode. Document stack, heap, callback queue sizing and worst-case handoff delay. Do not treat header availability as a successful build.

## Research gates

1. Verify ESP-IDF library support, heap and stack requirements, suite 4 and key storage on the exact target. Any incompatible suite or framing change requires a new reviewed profile, never automatic downgrade.
2. Generate and independently cross-check full known-answer vectors for this profile. Published EDHOC and AEAD examples test primitives and other configurations.
3. Extend the idealized verification to concurrent cryptographic transcripts, cache and reset behavior. Separately verify time assumptions against external acquisition and use traces.
4. Compare the scheduler with fixed intervals, independent renewal, preemptive Echo and the offline benchmark at equal security and coverage. Include idle and radio costs. Do not claim a deployable industrial assurance level or thesis novelty from this specification alone.
