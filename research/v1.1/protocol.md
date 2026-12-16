# ESP32 authenticated telemetry protocol · research profile v1.1

16 December 2026 · Draft for implementation review · [State machines and renewal](operations.md) · [Conformance cases](conformance.md) · [Timing theorem](../foundation.md) · [Optimization model](../scheduling.md)

This document and the operations document are normative for this experimental profile. MUST denotes a requirement. The protocol transports measurements from one sensor to one master, with mutually authenticated control traffic in the reverse direction. It does not authorize equipment commands. It adds authenticated timing evidence to an established handshake. The datagram wrapper, exporter contexts and records below are project-specific. They are not an IETF standard or a formal security proof.

**Compatibility.** Wire version 02 is incompatible with [v1](../protocol.md). Reject any other version before dispatch. Change the configured revision when migrating, retire old sessions and do a full handshake. Never fall back on version or suite errors. The version is in the exporter context and protected headers. The previous profile remains a research control. See [verification scope](verification/README.md).

## 1. Deployment and trust

Use native ESP-IDF encrypted ESP-NOW unicast on a common configured radio channel. Configure a nondefault PMK and unique random 16-byte LMK per pair at provisioning. The ESP-NOW PMK protects local LMKs. Neither supplies the application identity. No broadcast enrollment, discovery, plaintext fallback or shared time code in v1.1. An independent Wi-Fi UDP experiment uses the same datagrams on provisioned addresses and port 49160 at both endpoints. A source address selects a candidate registry entry only. Use a dedicated interface or configured socket for these experiments. The maximum datagram is 250 bytes including this profile's framing, excluding bearer headers. No fragmentation. The ESP-NOW callback copies into a bounded queue and returns. Authentication gates application delivery, outside the internal MAC. A MAC send result never substitutes for a protocol response. See [ESP-IDF ESP-NOW](https://docs.espressif.com/projects/esp-idf/en/stable/esp32/api-reference/network/esp_now.html).

**Trust model.** Apply the [foundation assumptions](../foundation.md). The master and each honest sensor have protected credentials, independent fresh entropy and trustworthy sampling and timer behavior. Delay, loss, reordering and resets are allowed. Authentication cannot establish physical truth, continuous service or that an unobserved peer has not just rebooted. Do not publish any reading to users or controllers as current without a use-time check.

## 2. Enrollment and key lifecycle

Provision over a trusted local channel. Generate a separate Ed25519 signing key on each endpoint. Export only its public key. Assign one nonzero network ID (8 bytes), unique nonzero endpoint IDs (4 bytes each), and a monotonically increasing per-pair configuration revision (4 bytes). An ID is the raw four-byte credential kid, including leading zeroes. Never reassign an ID within a network. The sensor pins exactly one authorized master. The master maps every sensor ID to its exact credential, role, link address, permitted streams and enabled status. Disallow duplicate public keys under different IDs. Verify fingerprints out of band before enabling.

Use the deterministic CBOR Claims Set (CCS) bytes for both credentials, in diagnostic notation **{8:{1:{1:1,2:kid,-1:6,-2:publicKey}}}**. Here kid and publicKey are byte strings of length 4 and 32. This is a confirmation claim containing a public OKP Ed25519 COSE_Key. No private field, optional claims or reserialization variants. ID_CRED is {4:kid}, transmitted using RFC 9528 compact kid encoding. Resolve by pin, never by an untrusted supplied public key.

Each revision fixes the bearer, ID pair, keys and a byte-identical stream manifest. Manifest encoding is count:u8 followed by 1–255 entries sorted by unique nonzero stream ID. Each entry is stream:u16, unitCode:u16, decimalExponent:i8, D:u64, bs:u32, bu:u32, qg:u32, qs:u32, rhoGppm:u32, rhoSppm:u32, period:u64, phase:u64, minimumCoveragePermille:u16, maxConsecutiveMisses:u16. Times are microseconds, period and D positive, phase less than period, rates below 1,000,000 and coverage 1–1000. The epoch for the demand calendar is master-local run start. Unit codes are 1 kelvin, 2 pascal, 3 percent relative humidity, 4 metre per second squared and 5 dimensionless. Value = signed integer × 10^decimalExponent in that unit. Other units require a new profile. Each stream's approved driver must guarantee post-anchor acquisition, lag bs and the configured timer envelope. Disable a stream lacking those guarantees. Provision wake windows and radio budgets as testbed settings. They cannot relax security checks.

Persist identity keys, peer pins, link keys, revision, manifest and revocation status in protected storage. Require authenticated boot, protected secret storage and rollback-resistant revision handling for a deployment claim. If unavailable, label the testbed accordingly. Never persist traffic secrets, replay windows or anchors. Never log keys. Protect provisioning backups separately. Block startup on unavailable entropy or invalid configuration.

**Signing policy.** Provision a required mode per endpoint. LAB permits signing-key bytes in trusted volatile RAM for the duration of a signing operation. Restrict debugging and core dumps, avoid secret logging, erase temporary material on success and error and document the residual RAM exposure. SEALED requires generation and signing inside a non-exporting provider, including recovery. Disable the credential if that guarantee is unavailable. Never switch modes automatically. Only the public key leaves the device. Bind any policy change to a new revision and trusted reprovisioning. Mode is an operational assertion, not remote attestation.

**Rotation and revocation.** On credential, manifest or bearer change suspend the pair, invalidate sessions and queued readings, stage matching new revisions at both ends, verify fingerprints and revision, then enable a fresh handshake. Never accept both old and new pins as an implicit fallback. For compromise disable the entry first, invalidate its link peer and sessions, rotate affected keys and reprovision through the trusted channel. A compromised master requires repinning across its fleet. An offline revoked sensor cannot learn revocation immediately. Master-side rejection is authoritative. Revocation is persistent and wins over cached replies.

## 3. Datagram grammar

All profile integers are unsigned big-endian unless marked signed (two's complement). Hexadecimal types below use two digits. Byte strings are raw bytes. CBOR is confined to EDHOC and its credentials. There is exactly one message per datagram. Reject noncanonical, truncated, surplus or cross-direction data. No optional extension bytes.

| Offset | Bytes | Field |
|---:|---:|---|
| 0 | 2 | Magic 49 41 hex (ASCII IA) |
| 2 | 1 | Version 02 hex (profile v1.1) |
| 3 | 1 | Type |
| 4 | 4 | Sensor ID, even in master responses |
| 8 | 8 | Exchange ID for 01–04, session ID otherwise |
| 16 | 4 | Sequence, zero for handshake, positive otherwise |
| 20 | 2 | Body length N, excluding record tag |
| 22 | N | EDHOC bytes or encrypted body |
| 22+N | 0 or 16 | No outer tag for handshake, otherwise AEAD tag |

The handshake cap is 228 body bytes. Protected records allow 212. Parse lengths in widened arithmetic before allocation. The only types are those below. Drop invalid packets without protocol errors. The wrapper of a handshake is routing metadata until authenticated identities and exporter bindings agree. Never change established state based solely on wrapper data.

## 4. Mutual authentication

Use [RFC 9528](https://www.rfc-editor.org/rfc/rfc9528.html) method 0 (both sign), suite 4 only (X25519 ephemeral DH, EdDSA with Ed25519, SHA-256 and ChaCha20/Poly1305), mandatory message_4, no EAD, no suite negotiation or resumption. Use the RFC algorithms for transcripts, credentials, signature inputs, key derivation, public-key validation and confirmation. Reject invalid or all-zero DH output. Use new ephemeral keys on each new exchange. Verify the implementation separately against [RFC 9529](https://www.rfc-editor.org/rfc/rfc9529.html) for supported example suites. Those examples do not constitute v1.1 vectors.

Each handshake body is exactly the corresponding RFC CBOR sequence, with no CoAP correlation prefix. The sensor chooses a fresh random 8-byte exchange ID X and uses X as C_I (CBOR byte string). The master chooses a fresh, distinct 8-byte C_R. Reject active collisions. Correlate by configured sensor ID, X, bearer and expected flight. Reuse cached exact bytes only for retransmissions.

| Type | Direction | Body and transition |
|---|---|---|
| 01 | Sensor → master | message_1 = METHOD 0, SUITES_I 4, G_X, C_I. Master verifies profile and X equality, allocates a bounded candidate and replies 02. No identity accepted yet. |
| 02 | Master → sensor | message_2 as defined in RFC §5.3. Sensor verifies the responder with its pinned master credential and correct role before sending 03. |
| 03 | Sensor → master | message_3 per §5.4. Master verifies the initiator against the named enabled sensor and address, checks authorization, then sends 04. |
| 04 | Master → sensor | message_4 per §5.5. Sensor verifies explicit confirmation before deriving usable application state and sending READY. |

Follow RFC processing, including erasure, for each flight. Silent abort on cryptographic failure of the candidate. A malformed unrelated flight never destroys a valid session. No early telemetry. The master stages a new application context after 03 and generating 04. The sensor stages its context after verifying 04. Both require protected traffic below for profile binding. Do not install a staged context over a live context simply on receipt of 01 or 03.

## 5. Exporter and record protection

Use the [RFC 9528 exporter](https://www.rfc-editor.org/rfc/rfc9528.html#section-4.2.1). Context is one byte string whose contents concatenate, in order, ASCII IOT-AUTH with no terminator, version:u8 (02 hex), bearer:u8 (1 ESP-NOW, 2 UDP), network ID, master ID, sensor ID, revision, X, C_R, and SHA-256 of the manifest bytes. Use the same integer encodings as the header. Pass raw context bytes to an API that encodes the exporter context as a CBOR byte string exactly once. Reserve these decimal private-use labels within this deployment. No other application may use these label/context pairs.

| Label | Bytes | Purpose |
|---:|---:|---|
| 32768 | 32 | Sensor → master key |
| 32769 | 32 | Master → sensor key |
| 32770 | 8 | Session ID (SID) |

Abort and start a new exchange if SID collides with another live or pending SID for this pair. Erase exporter material once these outputs have been derived. Do not use the long-term keys for telemetry. These profile records are not OSCORE. Run standard EDHOC/OSCORE/Echo separately as a control.

Protect every non-handshake record with [RFC 8439 §2.8](https://www.rfc-editor.org/rfc/rfc8439.html#section-2.8) ChaCha20-Poly1305, directional key, 12-byte nonce SID || sequence:u32, all 22 header bytes as associated data, exact body as plaintext and full 16-byte tag. Different keys separate directions. Each direction starts at 1, shared by all its record types. Allocate atomically before encryption, burn skipped values, never wrap. Retransmit cached bytes without rerunning encryption. If the counter is uncertain, destroy the context. Verify before parsing or acting on plaintext.

## 6. Protected record bodies

S is sensor, M master. All lengths below are exact. An anchor token is a fresh unpredictable nonzero 16-byte value scoped to a session. At most one renewal may be unconfirmed. Ref is the sequence of the packet being answered, always in the opposite direction.

| Hex | From | Fields in wire order | N | Datagram |
|---|---|---|---:|---:|
| 10 READY | S | empty | 0 | 38 |
| 11 ANCHOR | M | token:16 | 16 | 54 |
| 12 CONFIRM | S | ref:u32, token:16 | 20 | 58 |
| 13 REQUEST | S | reason:u8, lastAnchorSeq:u32 | 5 | 43 |
| 14 ACTIVATED | S | ref:u32, token:16 | 20 | 58 |
| 20 SAMPLE | S | stream:u16, acquisition:u64, token:16, elapsed:u64, value:i32 | 38 | 76 |
| 21 RECEIPT | M | ref:u32, result:u8 | 5 | 43 |
| 22 RECEIPT_ANCHOR | M | ref:u32, result:u8, token:16 | 21 | 59 |
| 23 CONFIRMED | M | ref:u32 | 4 | 42 |
| 24 REKEY | M | empty | 0 | 38 |

READY is always sequence 1. The master's first record is ANCHOR sequence 1. CONFIRM references 11 or 22. CONFIRMED acknowledges 12. ACTIVATED references the exact sequence of 23 and echoes the token from the associated 11 or 22. It is mandatory even on an idle sensor. The master cannot start a subsequent renewal until it has verified 14 or equivalent proof from a valid subsequent SAMPLE for that token. No acknowledgment of 14 is needed. REQUEST includes the sequence of the last locally activated 11 or 22 in this session, retained even on timing loss. If unknown, restart the session. A stale request cannot initiate renewal. REQUEST reason is 1 for no valid anchor, 2 for predicted expiry or 3 for lost timing continuity. It requests 11, not a new identity. REKEY requests a full handshake. No other reason values.

SAMPLE carries exactly one reading. Acquisition is a strictly increasing nonzero per-stream counter assigned at physical acquisition within the session. Never renumber a cached value. Elapsed is the sensor's monotonic microseconds from the verified token mark to acquisition timestamp. A retransmitted sample is byte-identical. New samples have new acquisition and sequence values. v1.1 sends one anchor per sample. Multiple-anchor graph analysis remains an offline experiment.

Receipt results are 0 admitted for possible use, 1 too old at receipt, 2 anchor absent or uncertain, 3 superseded acquisition, 4 stream denied and 5 timing contradiction. No receipt on failed authentication, invalid encoding or unknown session. A positive receipt never asserts actual consumption. Type 22 combines a receipt with a challenge for future acquisitions only. Process both fields independently subject to the ordering rules in [operations](operations.md). The radio acknowledgment has no such semantics.

## 7. Scope and comparison

The original shared six-digit rotating code remains an isolated 60-second laboratory baseline with a ±0.5-second boundary policy. It has no v1.1 type, credential or fallback. v1.1 spends 72 bytes beyond a four-byte reading, including header, timing and tag. Include this cost, confirmation traffic, wake time and any underlying CCMP overhead in energy comparisons. The full control exchange is deliberately explicit for a first research profile. Its benefit versus preemptive Echo and a simpler per-acquisition challenge must be measured.
