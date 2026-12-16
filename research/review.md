# Can an ESP32 master tell when an authenticated reading is too old to use?

**Research decision memo · 16 December 2026**  
[15-study evidence matrix and standards](evidence.md) · [Search methods, queries and discovery index](search-log.md)

## Recommendation

Study how much energy a sensor network needs to deliver **authenticated measurements with a verifiable maximum age at the point of use**. Start with a mutually authenticated ESP32 star over encrypted ESP-NOW. Repeat the core comparison over Wi-Fi UDP. Keep the original rotating code as an isolated historical control. No firmware or hardware results are claimed here.

Suppose a sensor samples pressure at 10:00:00.000. Its packet is authentic, has a new sequence number and reaches the master after 80 ms. A task uses it after another 40 ms. With a 100 ms maximum age the reading is too old, even though it passed every packet check at reception. Equally, a new authenticated packet can carry a cached reading. This example is illustrative. The actual deadline must come from the monitored process.

**Central research question.** Given a fixed energy or airtime budget and sensors with different age limits, how many required observations can a gateway supply on time while bounding the age of every reading it releases, across sleep, intermittent connectivity and loss of session state?

## What the search establishes

The [matrix](evidence.md) separates six direct ESP-NOW studies from nine transferable studies. Evidence quality varies. This is a rapid, structured scoping review with a bounded title screen and targeted paper inspection. The searches do not establish global priority. A submission-grade systematic review needs independent screening, further database coverage, full-text decisions and citation tracking as detailed in the [log](search-log.md).

| Candidate claim | Prior work | Decision |
|---|---|---|
| First mutual authentication with replay testing, latency and power on ESP-NOW | 01 and 02 already address much of this | Drop |
| Time code, counter or nonce for freshness | 07, 12 and RFCs 6238, 8613, 9175 | Retain as controls |
| Recovery without writing every counter to flash | 08 and RFC 8613 | Compare with re-establishment and persistent reservation |
| Adaptive drift correction or a maximum age metric | 09, 10, 11, 14, 15 | Use as foundations |
| Jointly allocate scarce downlink opportunities to maintain trustworthy sample-age bounds across many sleepy peers, with explicit invalidation on state loss | The closest records address parts of this problem. I did not find a direct evaluation of this combination in the reviewed set. | Candidate requiring proof and falsification |

The strongest challenge to novelty is an ordinary secure session plus a preemptive CoAP Echo, acquisition after that challenge, a monotonic timer and adaptive renewal. If that combination matches the proposal, a new packet format has little research value. The thesis should explain **when fresh evidence is mathematically necessary**, how the gateway schedules it, and what the measured trade-off costs.

## A candidate model to test

Assume honest sampling firmware and master, provisioned per-device identities, mutually authenticated sessions, unforgeable message protection and unpredictable challenges. The network can lose, delay, reorder and duplicate traffic. The master may lose internet time. The endpoint clocks need no shared epoch. Where used, their monotonic rates must be bounded even over temperature and sleep. Treat loss of continuity as a state transition.

1. The master records local time g₀ before releasing a fresh authenticated challenge bound to a peer and session. The sensor records a local anchor only after verifying that challenge.
2. The sensor takes a new measurement after the anchor. It authenticates the session, direction, challenge reference, sequence, elapsed sensor time d from anchor to sampling, reading and relevant acquisition metadata. A fresh signature over a cached value does not qualify.
3. The master verifies identity, integrity, session and replay state. It records elapsed master time G from g₀ to **use**. Recheck cached data at every use. If the final check precedes use, reserve a justified worst-case delay.
4. Let clock rates in local seconds per real second lie within 1 ± ρg and 1 ± ρs respectively, with both errors below one. Let ε cover acquisition uncertainty, timer rounding and any remaining use delay, in real seconds. A candidate conservative bound in seconds is

   **U = G / (1 − ρg) − d / (1 + ρs) + ε.**

   The first term upper-bounds real elapsed time since challenge issuance. The second is a lower bound on how much of that time passed before sampling, because the sensor anchor follows issuance. Subtracting the latter leaves an upper bound on sample age. Delaying a challenge can make this bound looser. No symmetric network delay or internet time estimate is required. This derivation is a starting proposition, not a claim of novelty or a verified implementation.

5. Reject inconsistent timing evidence. Release only if U is within that stream's deadline and all security checks succeed. Enforce anti-rollback ordering separately where a newer sample must never be replaced by an older one. A valid but expired sample is a deadline miss, not proof of malicious intent.

**Numerical check.** With G = 10.080 s, d = 10.000 s, both errors 50 ppm and ε = 2 ms, U is approximately 83.0 ms. At G = 10.120 s the same sample has U approximately 123.0 ms. The 100 ms decision changes while the authenticated bytes stay identical. These are illustrative inputs, not ESP32 oscillator specifications.

**Fallback.** If the sensor rate cannot be trusted but acquisition after the challenge is guaranteed, disregard d and use G / (1 − ρg) + ε. If anchor continuity or session freshness is lost, demand fresh evidence. A sensor must never resume a key with a reused cryptographic nonce. If the master loses trusted elapsed time or replay state, invalidate affected contexts and re-establish them. A remote reset is not instantly observable. Prior in-flight readings may remain eligible until their deadline or observed session replacement. Do not promise immediate detection.

**Scope.** The bound concerns the sampling event specified by the sensor driver. For filtered or buffered sensors define the oldest contributing sample and bound any internal delay. A compromised sensor can lie about d or the reading. Hardware trust or process validation would require separate research. Under prolonged interference the system may provide no usable readings. Authentication provides no availability guarantee.

## Three linked contributions worth investigating

1. **Theory.** For the evidence observable at the master, construct two admissible timing histories producing the same transcript. Derive the largest feasible age and show when no safe receiver can accept. Test whether successive authenticated exchanges tighten the single-anchor bound by intersecting feasible clock histories. Include quantization, asymmetric delay and reset. Prove the best attainable bound or supply a counterexample.
2. **Scheduling.** Give the gateway a limited number of transmissions per interval. Choose which sensors need a new challenge, which can receive one on an existing acknowledgment and which can keep sending. Model sleep windows, loss and different deadlines. Minimize energy subject to per-stream coverage and the age rule. Compare a small-instance optimum with a practical online policy and report its gap. A deterministic acceptance rule must remain independent of any statistical prediction used to schedule radio traffic.
3. **Systems evidence.** Test whether savings persist on physical ESP32s after counting receiver wake time, master traffic, session renewal, retries and dashboard load. Publish timing traces, current traces, calibration, configurations and negative findings. Explain the traffic and drift conditions at which a simpler policy wins.

For cryptographic agreement and replay properties use a symbolic model with explicit state loss. Use separate timed reasoning for the inequality and scheduling. A symbolic authentication proof alone does not establish a real-time guarantee.

## Controls and study design

| Arm | Purpose |
|---|---|
| Shared six-digit code, 60 s, ±0.5 s only near boundaries, then per-device codes | Preserve the original idea and isolate group compromise. Both allow reuse within an interval. Never use for production or treat as equal-security energy competitors. |
| ESP-NOW CCMP alone, then a mutual session with sequence checks | Separate link cost, peer authentication and duplicate rejection from age checks. |
| Fresh authenticated challenge for every acquisition | Simple strong reference without sensor drift dependence. |
| Reusable preemptive challenge with conservative expiry, then uncertainty-driven renewal per sensor | Closest practical competitors. Give them the same piggyback opportunities, sleep information and security level. |
| Proposed joint scheduling, then remove each component individually | Identify the value of elapsed-time evidence, multiple anchors and coordination separately. |
| Wi-Fi UDP with CoAP, EDHOC, OSCORE and Echo | Standards reference. Also run matched message logic over both bearers to isolate transport effects. Label any adaptation of Echo over ESP-NOW explicitly. |

Use native ESP-IDF. Pin board revision, SDK, radio configuration, channel, frame sizes, credential suite, retry budget and power mode. Treat ESP-NOW as application verification over non-IP link frames. Its receive callback is not a programmable MAC firewall. At the documented 17-encrypted-peer ceiling, test larger networks separately with multiple gateways. Count only visible rejection reasons.

**Primary endpoints**

- Coverage = required observation slots supplied with an authenticated, sufficiently recent reading / all required slots. Count at most one success per slot. Also report worst-stream coverage and consecutive misses.
- Total joules per successful slot, with sensor and master reported separately. Count idle time, calibration and recovery. Zero successes means undefined cost and zero coverage.
- Safety violations = readings released beyond the deadline according to an independent reference. Report uncertainty around the deadline separately. A policy that drops everything fails the coverage endpoint.

**Secondary endpoints.** Measure authentication and end-to-end latency distributions, scaling by physical node count, integrated energy, bytes and airtime, accepted throughput, RAM and flash, CPU time, rejection of legitimate timely samples, duplicate acceptance, clock tolerance and unique delivery ratio. Record restart recovery time, extra control traffic, flash writes and age-bound slack. Separate late arrival from inability to certify an actually timely reading.

**Pilot.** Use one master and two sensors first. Record acquisition and use markers on the same external analyzer and measure current on synchronized rails. Test a delayed first delivery, old cached sample, reordered legitimate packets, sleep, independent restarts, simultaneous restart, loss of internet time and gateway queueing. Use controlled lab traces. Compare always-on and sleeping operation, then expand node count and mixed deadlines. Keep dashboard export off for primary runs and repeat with it enabled. Predefine process deadlines, minimum acceptable coverage and a practically meaningful energy difference before confirmatory tests.

**Inference.** Randomize policy order within matched board and channel blocks. Use independent runs as replication units, with confidence intervals clustered by run. Size the study from pilot variance. Report tail latency, paired energy differences and coverage at equal budgets. Zero observed violations does not prove security. For n independent trials with zero events the one-sided 95% binomial upper bound is 1 − 0.05^(1/n). Do not use packet count as n when errors cluster.

## Decision before implementation

Proceed to a formal model and an expanded citation check. Retain the protocol thesis only if a tighter bound, a meaningful scheduling guarantee or a reproducible energy–coverage improvement survives the strongest baseline. If conventional adaptive Echo achieves the same frontier, publish a comparative systems result or narrow the question to limits under state loss. Do not introduce a custom cipher, a shared production credential or a claim of global priority.
