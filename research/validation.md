# Analytical and numerical validation record

16 December 2026 · [Freshness theorem](foundation.md) · [Scheduling model](scheduling.md)

These are synthetic checks and mathematical examples. No board measurements, cryptographic implementation, protocol model checker or general optimization solver were used. Values below are test inputs, not ESP32 specifications or industrial deadlines.

## 1. What a receiver cannot distinguish

With exact clocks, $G=10.080$ s, $d=10.000$ s and zero timestamp and use error, the following two histories give identical elapsed evidence. Times are real seconds relative to master issuance.

| History | Anchor | Acquisition | Use | True age |
|---|---:|---:|---:|---:|
| Short downlink | 0.001 | 10.001 | 10.080 | 79 ms |
| Long downlink | 0.070 | 10.070 | 10.080 | 10 ms |

The upper bound is 80 ms. With a 50 ms deadline a safe master rejects both, even though the second is timely. This is an evidence limitation. Guessing half the residual as one-way delay would incorrectly admit the first. As the first anchor approaches zero, the 80 ms bound is approached.

## 2. Exact finite-grid check

Evaluated the Cartesian product below using integer cross multiplication. Rates are deliberately exaggerated to expose sign errors. Real event durations are in milliseconds, local readings in microseconds. Set $b_s=b_u=0$, $\rho_g=\rho_s=0.001$ and $q_g=q_s=1$ microsecond.

| Parameter | Values |
|---|---|
| Gateway and sensor rates $g,s$ independently, local µs per real ms | 999, 1000, 1001 |
| Challenge delay $h$ in ms | 0, 1, 20, 200 |
| Anchor to acquisition $w$ in ms | 0, 10, 1000, 10000 |
| Acquisition to use $p$ in ms | 0, 10, 99, 100, 101, 300 |
| Interval errors $e_g,e_s$ independently in µs | −1, 0, 1 |

Compute $G=g(h+w+p)+e_g$ and $d=sw+e_s$. Exclude negative readings. The checked inequality, after multiplying milliseconds by the positive denominator $999\cdot1001$, was

$$
(G+1)1001-\max(0,d-1)999-p\cdot999\cdot1001\ge0.
$$

| Result | Count |
|---|---:|
| Combinations before excluding negative readings | 7,776 |
| Admissible readings | 7,110 |
| Underestimates by the derived bound | 0 |
| Equality cases | 48 |
| Underestimates by naive $G-d$ after unit conversion | 1,176 |

Counts describe this grid only. They are not estimated failure probabilities. Constant-rate tests complement the interval proof, which also covers time-varying rates inside the envelope.

## 3. Boundary and invalidation cases

| Case | Calculation or observation | Required decision |
|---|---|---|
| Queued reading | Both errors 50 ppm, $d=10$ s, zero quantization, $b_s=0$, $b_u=2$ ms. $G=10.080$ s gives 83.004 ms. At $G=10.120$ s it gives 123.006 ms | At a 100 ms deadline accept at the first check only if used within budget. Recheck and reject after queueing |
| Acquisition lag | Exact clocks, $G=100$ ms, $d=3$ ms, $b_s=5$ ms, $b_u=2$ ms | Bound is 102 ms because acquisition cannot precede the anchor. Do not subtract 3 ms as guaranteed elapsed acquisition time |
| Contradiction | Exact clocks, $G=20$ ms, $d=21$ ms | Reject inconsistent history. Never clamp a negative age to zero and accept |
| Equality | Exact clocks, $G=120$ ms, $d=20$ ms, zero budgets, deadline 100 ms | Accept at equality. An additional microsecond of unbudgeted delay requires a new check |
| Two anchors | Exact clocks. Challenge A at 0, anchor A at 0.010, challenge B at 5, anchor B at 5.100, sample at 10 and use at 10.080 s | Bounds are 90 and 180 ms. Minimum is 90 ms. Keeping only the newest would miss a 100 ms deadline |
| Stopped sensor timer | Post-challenge acquisition remains provable but rate is unknown | Use master-only bound. If acquisition order is also uncertain, reject |
| Replayed challenge | A repeated challenge arrives later with the same reference | Keep the original start mark or reject. Moving it forward could understate age |
| Master restart | Anchor start or replay state lost | No credit until state is safely restored through fresh establishment |
| Cached sensor register | Oldest contribution precedes challenge | Reject for this claim even if the packet and timer are authentic |

These are derived test oracles for subsequent firmware tests. The grid above was evaluated independently of this table.

## 4. Planning horizon check

Take 50 ppm per clock, $\delta+r=80$ ms, zero quantization, $b_s+b_u=2$ ms and $D=100$ ms. The planning envelope gives $K=82.0080004$ ms and $H=89.9599978$ s. At an anchor age of 89 s it yields 99.808 ms. At 90 s it yields 100.008 ms. The latter loses the sufficient planning guarantee. Actual evidence may still pass. With zero drift and the same budgets, $K=82$ ms and there is no drift-driven expiry.

## 5. Exhaustive two-sensor scheduling check

There are three downlink opportunities, each with capacity one. A requires a reading at the end of slot 2 and B at the end of slot 3. Each listed renewal precedes its associated acquisition and stays valid through use. Both readings must be served. All renewals succeed. Common telemetry and idle energy are excluded because they are identical across schedules.

| Sensor | Slot 1 | Slot 2 | Slot 3 |
|---|---:|---:|---:|
| A | 2 mJ | 1 mJ | unavailable |
| B | unavailable | 1 mJ | 5 mJ |

Each peer can choose any subset of its two opportunities. Of 16 joint subsets, 5 satisfy both coverage and shared capacity. Exhaustive enumeration, including redundant renewals, produced the following costs.

| A renews in | B renews in | Incremental mJ |
|---|---|---:|
| 1 | 2 | 3 |
| 1 | 3 | 7 |
| 1 | 2 and 3 | 8 |
| 2 | 3 | 6 |
| 1 and 2 | 3 | 8 |

The optimum costs 3 mJ. A policy that waits for slot 2 and prioritizes A's earlier deadline then pays 6 mJ. Independent cheapest choices both request slot 2 and are infeasible. If B loses slot 3 and A loses slot 1, full service is impossible. This counterexample establishes that local cheapest choices need coordination. The 50% difference applies only to incremental costs in this example.

## 6. Remaining falsification work

Measure the oldest contributing acquisition and actual use on one independent timebase. Include oscillator temperature variation, sleep transitions, counter rollover, simultaneous restart, radio contention and missed acknowledgments. Classify reference measurements that straddle a deadline as uncertain. Validate timer assumptions independently of the observations used to score the scheduler. Compare policies at equal coverage and security. A single verified release older than its deadline contradicts the claimed deployment guarantee and requires investigating the assumptions, implementation or proof.
