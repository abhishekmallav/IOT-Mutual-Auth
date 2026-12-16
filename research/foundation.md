# Authenticated measurement age in an ESP32 star

Theory note 1 · 16 December 2026 · [Scheduling model](scheduling.md) · [Validation record](validation.md) · [Review](review.md)

**Claim under study.** Whenever a master releases a reading from an honest enrolled sensor for a specified use, its oldest contributing measurement is at most $D_i$ real seconds old. The bound applies to that use only. A missing reading is reported as unavailable. The protocol cannot guarantee continuous service over an arbitrarily disrupted radio link.

## 1. Threat model and security contract

The system consists of one trusted master and individually provisioned sensors. The execution boundary is the master application handing a reading to its consumer. If a separate controller uses the reading later, include its delay or move the check there. Encrypted ESP-NOW unicast is the primary bearer. Repeat the model over Wi-Fi UDP. Link acceptance, application admission and actual use are distinct events.

| Actor or event | Assumed capability | Required outcome |
|---|---|---|
| Unenrolled radio participant | Observe traffic, submit arbitrary bytes or claim an address | No admission from an address or shared time code alone |
| Network adversary | Copy, lose, delay, reorder or duplicate messages, including challenges and time updates, with no symmetry or finite delay assumption | No forged identity, repeated acceptance of a packet or release beyond deadline. Service can be lost |
| Compromised sensor | Reveal that peer's credentials and report arbitrary samples or elapsed times | Other identities stay isolated assuming independent credentials. No age or truth claim for this peer |
| Reset or power loss | Erase volatile timers, sequence windows, anchors or sessions on either side | Discard invalid state and establish a new authenticated context before resuming affected operations |
| Clock failure | Internet time jumps, sleep changes rate, local clock stops or wraps | Ignore wall-clock steps. Disallow a timing path if continuity or its rate envelope cannot be justified |
| Master compromise, physical manipulation of trusted timers, dishonest sampling firmware | Break an assumption needed for the proof | Outside the guarantee. Detection of physically false measurements is a separate problem |

The network may observe metadata. Confidentiality should come from established authenticated encryption. It is not proved by the age theorem. Exclude side channels, physical key extraction from honest peers, availability under sustained interference and guarantees of safe plant behavior. The dashboard must distinguish expired readings, unverifiable age, invalid authentication, duplicates and absence of data. None alone proves malicious intent.

### Required invariants

1. **Mutual agreement.** Use an established mutually authenticated exchange with peer confirmation. Both sides agree on identities, roles, suite, session and direction. Trust roots are provisioned independently of radio discovery. A sensor acts on challenges only from its authorized master. Revocation disables the credential and its live contexts.
2. **Message binding.** Authenticate version, type, peer, direction, session, challenge reference, sequence, elapsed-time representation, acquisition mode, stream, units and value together, explicitly or through authenticated context. Never reuse a nonce under the same key. Reject ambiguous encodings. A short reference must unambiguously identify a live challenge.
3. **Fresh challenges.** A master records its start mark before releasing an unpredictable, unique session-bound challenge. A sensor marks the anchor after full verification. Repeated challenge delivery must never move the master's original start mark forward. Never relabel existing samples as newly acquired.
4. **Ordering.** Check integrity before committing replay state. Atomically admit each sequence once per direction and session, including under concurrency. Maintain a separate per-stream acquisition order for latest-only consumers. An authenticated expired message can consume a replay slot without producing an observation. A cached admitted reading may be reused only if the application allows it and rechecks age.
5. **State loss.** On loss of replay or nonce state invalidate the context and rekey with fresh entropy. Do not restore an old session from a rolled-back snapshot. On a timing discontinuity invalidate every dependent anchor. Require a fresh challenge if timing alone was lost. Exclude old sessions after replacement. An unobserved remote reset cannot instantly invalidate already transmitted readings. Reliable post-reset randomness or a nonrollbackable epoch is a prerequisite.
6. **Fail closed.** No decision may rely on predicted delay, average drift, untrusted NTP time or scheduler output. Missing evidence, arithmetic overflow, inconsistent timing, unknown units and ambiguous counter wrap yield no release. The shared 60-second code and ±0.5-second tolerance are experimental controls outside these guarantees.

These are assumptions and protocol obligations for later verification, not a proof of a particular handshake. See [EDHOC](https://www.rfc-editor.org/rfc/rfc9528.html), [OSCORE state loss](https://www.rfc-editor.org/rfc/rfc8613.html#section-7.5) and [CoAP Echo](https://www.rfc-editor.org/rfc/rfc9175.html#section-2).

## 2. Time model

Use physical seconds for proofs. Absolute time is never transmitted or required. Define the real event order

$$
t_0 \le t_a \le t_m \le t_s \le t_v \le t_u .
$$

| Event | Meaning |
|---|---|
| $t_0$ | Master starts the challenge timer |
| $t_a$ | Sensor marks the verified challenge |
| $t_m$ | Oldest physical sample contributing to the reading |
| $t_s$ | Sensor timestamps that acquisition, at most $b_s$ real seconds after $t_m$ |
| $t_v$ | Master makes its final eligibility check |
| $t_u$ | Actual use, no more than $b_u$ real seconds after the check |

Flush cached or pre-anchor filter inputs. If a sensor exposes only a register-read time and its update latency is unknown, the theorem covers register-read age only. A claim about physical sampling requires a justified driver and filter contract.

For each local monotonic clock $C_j$, $j\in\{g,s\}$, assume every used interval $x\le y$ satisfies

$$
(1-\rho_j)(y-x)\le C_j(y)-C_j(x)\le(1+\rho_j)(y-x),\qquad 0\le\rho_j<1.
$$

This allows time-varying rates. Local elapsed readings $G,d$ differ from the corresponding ideal clock increments over $[t_0,t_v]$ and $[t_a,t_s]$ by at most $q_g,q_s$ local seconds. These are **interval** errors. If two endpoint errors are each bounded by $e$, use $2e$ unless a tighter bound is justified. Convert ppm to fractions. Bound each admitted sleep mode and temperature range or invalidate the affected timing path.

## 3. Single-anchor theorem

Define

$$
B=\frac{G+q_g}{1-\rho_g},\qquad
L=\frac{\max(0,d-q_s)}{1+\rho_s}.
$$

For consistent evidence the following is an upper bound on real measurement age at use.

$$
\boxed{A=t_u-t_m\ \le\ U=B-\max(0,L-b_s)+b_u}
$$

**Proof.** The slowest allowed master gives $t_v-t_0\le B$. The fastest allowed sensor gives $t_s-t_a\ge L$. Since acquisition can precede its mark by at most $b_s$ and cannot precede the anchor, $t_m-t_0\ge t_m-t_a\ge\max(0,L-b_s)$. Subtract this lower bound from the first upper bound and add $t_u-t_v\le b_u$. Network and queue delays are included through the final check. No division of a round trip by two is justified or needed. ∎

Reject negative elapsed readings and $L>B$ before checking the deadline. With all invariants satisfied, release exactly when $U\le D_i$ for this timing test. Round upper terms up, lower terms down. A task without a finite post-check delay must recheck at consumption. Even a valid bound at packet receipt can expire while queued.

**Tightness for the stated observations.** Take $t_0=t_a=0$, $t_s=L$, $t_m=\max(0,L-b_s)$, $t_v=B$ and $t_u=B+b_u$. Use the extreme clock rates and admissible endpoint errors giving the observed increments. This history attains $U$ for $L\le B$ in the model with nonnegative delays and independent bounded errors. If delays must be positive but can approach zero, this is a supremum where feasible. Known minimum processing times or correlated errors may tighten it. No rule using only these observations can guarantee a smaller universal bound in this model.

**Fallback.** If the sensor rate is unknown but post-challenge acquisition remains independently guaranteed, set $L=0$. If that order is unknown, discard the reading. If the master loses elapsed-time continuity there is no such fallback. Unbounded network delay can always prevent progress. A sequence number alone never bounds the age of first delivery.

## 4. Multiple anchors and the limit of renewal

For multiple valid anchors, each preceding the same acquisition in the same continuous clock domain, compute $U_j$ against the same use event. Then $U_{\min}=\min_j U_j$ is safe. Retain a small set of anchors when affordable. A newer challenge can suffer a longer downlink delay and yield a worse bound. Every elapsed value must be authenticated or derived from authenticated marks in a common epoch.

For a stronger offline reference, assign a real time variable to each event. Convert each trusted interval into $\ell\le t_y-t_x\le h$. For a local increment $z$ the interval is $[\max(0,z-q)/(1+\rho),(z+q)/(1-\rho)]$. Include causal edges, known acquisition and use budgets and observations available by the decision. Never introduce an assumed maximum radio delay into this verification graph.

Add edges $x\to y$ of weight $h$ and $y\to x$ of weight $-\ell$, omitting infinite upper limits. A negative cycle means inconsistent evidence. Otherwise the shortest path from measurement to use bounds $t_u-t_m$ from above. With no path the upper bound is unbounded. Each path telescopes. For a feasible connected difference system the shortest distances from the source attain the bound, because every edge satisfies the triangle inequality. This is the standard [simple temporal network result](https://www.sciencedirect.com/science/article/pii/0004370291900066). Exactness is relative to the encoded constraints. Relaxing correlated quantization errors can leave slack. An online implementation can use the simpler minimum until a measurable advantage justifies more work.

**Research test.** Compare the graph with the minimum over anchors. If every path merely selects one anchor and follows the same local interval constraints, the graph adds no benefit. A strict improvement needs extra evidence, such as tighter cross-event intervals. Do not claim an improvement from storing more timestamps alone.

## 5. What is proved and what remains empirical

The age inequality and single-anchor worst case follow under the stated assumptions. Message authenticity, acquisition honesty and timer envelopes are premises. The [validation record](validation.md) supplies numerical checks and falsification cases. [Scheduling](scheduling.md) treats this verifier as a hard gate. Hardware measurements must establish realistic error budgets and costs before making claims about an ESP32 deployment.
