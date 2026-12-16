# Energy-efficient scheduling of authenticated measurements

Theory note 2 · 16 December 2026 · [Security and bound](foundation.md) · [Worked validation](validation.md)

**Decision.** Schedule evidence renewal and sampling jointly. The optimizer decides what communication to attempt. Only the receiver's independent verifier decides whether an observation is usable. A forecast can waste energy or cause a miss. It must never authorize stale data.

## 1. How long can an anchor serve?

Let $x=t_s-t_a$ be real elapsed time from sensor anchor to acquisition mark. Let $\delta$ and $r$ be planning allowances for challenge start to anchor and acquisition mark to final check, respectively. They include authentication, queueing and scheduling. Set

$$
a=\frac{1+\rho_g}{1-\rho_g},\qquad c=\frac{1-\rho_s}{1+\rho_s}.
$$

Conditional on both allowances holding, $G\le(1+\rho_g)(\delta+x+r)+q_g$ and $d\ge(1-\rho_s)x-q_s$. Substituting in the [age theorem](foundation.md) and dropping the helpful clipping gives

$$
U\le K+(a-c)x,\qquad
K=a(\delta+r)+\frac{2q_g}{1-\rho_g}+\frac{2q_s}{1+\rho_s}+b_s+b_u.
$$

The factor two covers error in the reported interval and the verifier's uncertainty about that error. For $K\le D_i$ and $a>c$ the sufficient planning horizon in real seconds is

$$
H_i=\frac{D_i-K}{a-c}.
$$

If $a=c$ and $K\le D_i$, drift imposes no renewal deadline. Session lifetime, revocation, sequence space and continuity still apply. If $K>D_i$ the envelope certifies no opportunity, even immediately after renewal. A real observation may still pass. If $K=D_i$ and drift is nonzero the sufficient horizon is zero. Convert real horizons conservatively for local timers and reserve enough time for renewal **before** the next required acquisition. A sensor-side elapsed reading $z$ is within the horizon if $(z+q_s)/(1-\rho_s)\le H_i$.

A percentile delay is a forecast, never an adversarial guarantee. Apply the bound to actual evidence at each use. A missed or unconfirmed renewal cannot reset the planner's verified anchor age. Account for acknowledgments or use a belief over hidden sensor state. Internet time is not a prerequisite.

## 2. Finite-horizon optimization

Use slots $t=1,\ldots,T$ with predefined observation deadlines. A slot can contain ordered micro-operations. Split slots if their order affects feasibility. Define $r_{it}\in\{0,1\}$ as required observations for stream $i$ and $N_i=\sum_t r_{it}>0$. Each required observation needs a distinct acquisition by default. Track acquisition IDs if retransmissions cross slots. Multiple streams from a common sensor share one radio and security state.

### State and actions

For each **device** $j$, construct a layered graph with states at each slot boundary. A state records sleep and wake availability, confirmed session and replay continuity, live anchor evidence or a conservative age bin, pending samples, outstanding confirmations, remaining battery if constrained and the current run of missed required observations for each stream. Include a terminal layer $T+1$.

An arc $e$ represents a complete executable local action in slot $t(e)$ and its outcome. Choices include sleeping, listening, sending ordinary telemetry, attaching a new challenge to an existing master reply, reserving a standalone challenge, acquiring after a challenge, retrying an existing sample or recovering a session. The following rules define the graph.

- Waiting advances elapsed time, including sleep. Round age upward. Unsupported sleep invalidates anchors. Security state loss moves to recovery.
- A challenge attached to an acknowledgment benefits only **subsequent** acquisitions. The packet that triggered the acknowledgment cannot use it. A lost challenge leaves previous valid evidence unchanged. Require evidence of completion before assuming success.
- A recovery arc pays the handshake cost. It creates usable timing evidence only if it also satisfies the challenge and sampling order. A retry retains the original sample time.
- For known traces, precompute $y_{ie}\in\{0,1\}$ from the actual final verifier, demand, acquisition uniqueness and deadline. It is zero for unrelated streams. For planning, use conservative envelopes or forecast outcomes, then replace predicted credits with observed decisions. No free choice of a success variable.
- Exclude actions that violate wake windows, energy limits, half-duplex operation, session capacity or causal order. If an observation misses, count it even when its packet was lost. Prevent the same sample from earning credit twice.
- Include any mandatory reporting or safety traffic as fixed reservations. An ordinary ACK opportunity exists only when the corresponding exchange occurs. Include its marginal bytes and listening cost.

### Exact discrete benchmark for a known trace

Let $x_{je}$ be binary arc selection, $E^S_{je}$ sensor joules, $E^G_{je}$ incremental gateway joules and $b_{jek}$ the occupancy of shared resource $k$ by the arc. Resources may index individual uplink and downlink micro-slots, a single half-duplex radio, CPU verification windows and shared transmit budgets. For a collision-free micro-slot its capacity is one. Model random contention and retransmission in the trace. A total airtime constraint alone does not ensure that simultaneous transmissions fit.

$$
\min_x\ E^G_{\rm base}+\sum_{j,e}x_{je}(w_j E^S_{je}+w_G E^G_{je})
$$

Use unit weights for actual total joules. Alternative weights express battery priorities and must be reported separately. Include background listening, idle, waking, computation, transmission, reception, retries and state persistence. Count gateway idle once. Use measured whole-action energy or mutually exclusive power-state intervals to avoid double counting.

For each device, require one path from its initial state to a common local sink. With outgoing and incoming arc sets $\delta^+(v),\delta^-(v)$ enforce

$$
\sum_{e\in\delta^+(v)}x_{je}-\sum_{e\in\delta^-(v)}x_{je}
=\begin{cases}1&v=\text{source}\\-1&v=\text{sink}\\0&\text{otherwise.}\end{cases}
$$

Shared capacity, usable observations and coverage obey

$$
\sum_{j,e} b_{jek}x_{je}\le C_k,\quad
Y_{it}=\sum_{j,e:t(e)=t} y_{ie}x_{je}\le r_{it},\quad
\sum_t Y_{it}\ge\lceil\alpha_i N_i\rceil.
$$

For a maximum of $m_i$ consecutive missed demands, impose $\sum_{t\in W}Y_{it}\ge1$ for every window $W$ of $m_i+1$ consecutive **required** occasions. Carry missed runs across optimization horizons. Optionally cap each device's energy and impose a gateway budget. If measurement reuse is permitted, state that change explicitly and recheck at every use.

This is a binary linear program for finite precomputed arcs with additive costs and modeled resource conflicts. A selected path corresponds to an executable sequence under the trace, and each represented schedule yields a path. Optimality is relative to the discrete graph, allowed actions and known outcomes. Shared interference that depends on concurrent choices requires joint states or extra conflict constraints.

**Infeasibility is an outcome.** Never remove the security gate to restore feasibility. Report which streams miss their targets. As a separate degraded-service problem minimize maximum fractional coverage shortfall, then total missed demands, then energy. Critical service requirements may instead mandate declaring service unavailable.

## 3. Online decision problem

A trace-aware optimum has information the deployed gateway lacks. For stochastic forecasts choose a policy $\pi$ mapping observable history to actions, minimizing expected cost subject to minimum expected per-stream coverage and a separately specified probability of excessive consecutive misses. Scenarios with the same observed history must share decisions until distinguishable. Keep safety unconditional on forecast quality. Hard coverage is impossible if the adversary can drop all packets.

**Proposed online baseline.** At each decision epoch update only confirmed evidence, estimate each stream's last viable renewal opportunity, reserve capacity for streams with no later opportunity, then compare the incremental energy of renewing now with the expected later cost. Prefer an existing authenticated reply when it reduces total expected energy without displacing another deadline. Replan after loss, sleep, reset or newly observed drift. Preserve a terminal reserve for the next horizon. This heuristic has no claimed approximation ratio.

Compare against per-acquisition challenges, fixed renewal, preemptive Echo with expiry, independent uncertainty-driven renewal, earliest deadline first and the trace-aware optimizer. Give all policies equivalent security, piggyback access, wake information and workloads. Report per-stream coverage, maximum missed run, sensor and gateway joules, and the energy gap at equal achieved obligations. When an online policy misses constraints, report infeasibility rather than an attractive energy ratio.

[Prior work on age and throughput scheduling](https://www.mit.edu/~modiano/papers/CV_J_105.pdf) motivates this comparison. The distinguishing constraint here is evidence of maximum physical sample age at each release, with shared renewal capacity. Novelty and energy savings remain hypotheses.
