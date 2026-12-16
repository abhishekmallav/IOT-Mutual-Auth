# Can an ESP32 trust a sensor reading?

[Explore the knowledge graph](knowledge/index.html) · [AI handoff and query guide](AGENTS.md)

[50 Hz hardware measurements and reproduction commands](BENCH.md) ? [Instrumented data](v11/results/bench50/metrics.csv)

**Latest hardware results.** Three short normal trials released and matched 1,500/1,500 readings. Scheduled CPU averaged 8.47% on the master and 9.24% on the sensor. The calculated renewal schedule used 4.58% fewer application bytes than the 400 ms policy. USB reset with reenrollment succeeded. Supply loss and electrical energy remain unmeasured. The original pilot sections below retain their historical scope.

**Two-board research report • Protocol v1.1 • 16 December 2026**

[Open the recorded dashboard](dashboard/index.html) | [Run the tests](TESTING.md) | [Protocol design](research/v1.1/README.md) | [Complete measurements](v11/results/README.md)

## Live dashboard and receipt-window follow-up

### Firmware and enrollment update

See [the exact build, flash and restoration commands](FLASHING.md). The normal master and sensor use the same application. Trusted USB provisioning assigns each role on boot. Each sensor generates a separate signing key. The master pins each sensor's public key and radio address, then tracks separate link keys, session keys, sequences, replay windows and random 16-byte timing anchors. Live enrollment uses a common ESP-NOW PMK with an independent LMK for each pair. The PMK does not produce six-digit codes. The sensor ID and the selected lab revision are included in the exporter context.

The dedicated build-reject sensor image and runtime baseline period setting were added after the recorded hardware runs. They are build and test options, not additional physical results. The earlier wrong-pin runs used the USB runner to substitute an incorrect pin. The dedicated image announces a mismatched public key instead. Both tests require rejection on the sensor proof. A separate plain ESP-NOW baseline skips authentication on both endpoints.

**Start here for the current firmware.** The numbered sections below preserve the original single-reply study. Its 60-second rotating-code setting, offline-only dashboard and stop-on-loss behavior describe that earlier build. [Launch instructions](TESTING.md) · [Live dashboard on this PC](http://127.0.0.1:8765/) · [Current firmware](v11/README.md)

We tested a change to how long a sensor keeps track of a reply. Each reading still gets its own authenticated receipt. A window of four lets the sensor send the next reading while up to three earlier receipts are outstanding. At 100 Hz, the nominal receipt deadline is now four slots, or 40 ms, capped at 250 ms at slower rates. This is **not** permission to release a 40 ms old reading. The master still evaluates the original 34 ms age limit before release.

### One sensor at 100 Hz

Each run planned 100 readings. The first pass used windows 4, 1 and 2. The second reversed this order. The one-slot comparison applies a strict expiry check when matching authenticated replies. It is a new comparison run. The earlier pilot is documented separately below.

| Pending receipts | Master releases by pass | Matched receipts by pass | Mean matched RTT in ms | P95 in ms |
|---|---:|---:|---:|---:|
| [1](v11/results/window1/runs.csv) / [repeat](v11/results/reverse1/runs.csv) | 41 and 13 | 33 and 9 | 8.076 and 7.566 | 9.224 and 8.412 |
| [2](v11/results/window2/runs.csv) / [repeat](v11/results/reverse2/runs.csv) | 100 and 100 | 100 and 100 | 9.809 and 9.469 | 13.383 and 12.975 |
| [4](v11/results/window4/runs.csv) / [repeat](v11/results/reverse4/runs.csv) | 100 and 100 | 100 and 100 | 10.390 and 9.535 | 16.009 and 13.026 |

The shortest window looks fast because it ignores slow replies and stops early. Both wider windows completed the short trials. Four is the lab default to allow more timing variation. Two also worked and these observations do not establish an optimum. [The lower-rate trials](v11/results/window-check/runs.csv) matched 100/100 at both 10 and 50 Hz. A missing master SESSION line on the 50 Hz capture and on the confirmation-loss control appears as zero in the CSV, meaning unavailable.

After adding per-boot wrapping of the signing key, the [final build check](v11/results/final-w4/runs.csv) matched 100/100 at 100 Hz with window four. Mean matched RTT was 9.315 ms, P95 was 12.611 ms and the largest release bound was 15.150 ms. The image was 829,808 bytes. The altered tag and replay each triggered one rejection. Neither wrong-pin case activated a session. The omitted first confirmation recovered. This preserves the tested security checks. The earlier abstract verification does not prove the new pipeline or concurrent tasks.

**Sustained operation still has misses.** In a [20-second live collector run](dashboard/captures/20261216-044723-normal-100Hz-w4.csv) including initial setup, the last master snapshot had released 1,697 readings by counter 1,703. The sensor reported six misses. It stayed in the first session. The last sensor and master snapshots are 31 ms apart. Their totals must not be treated as a synchronized loss count. The short runs resolved the earlier early-stop symptom, but they do not establish lossless 100 Hz service.

### Recovery and live monitoring

The collector reads real boards every quarter second. Values are synthetic counters. The dashboard distinguishes master releases, matched replies, authentication errors, replays, clock-related refusals, queue drops and stale activity. It identifies recent activity from the master and cannot prove continuous connectivity.

The [first recovery test](dashboard/captures/20261216-044248-outage-10Hz-w4.csv) and [final recovery test](dashboard/captures/20261216-044638-outage-10Hz-w4.csv) deliberately withheld master receipts from sample 20 of the first session. The boards discarded traffic keys and replay state, kept the same enrolled identities and used a fresh handshake. In the final test the sensor reported recovery at 6.843 seconds. The first sampled master report with new releases was at 26.906 seconds, about 20.1 seconds later. The second session reached 105 releases by the last snapshot. This includes retry delay, setup and reporting granularity. It is not a recovery deadline. USB reenrollment is still necessary after a board reset. Finite benchmark runs intentionally stop on terminal failure.

The master supports two enrolled sensors in software. A host test exercised separate addresses, pins, keys and dashboard rows. Only **one physical sensor** was available. Radio contention, RAM headroom and simultaneous recovery with two physical sensors remain unverified.

### Faster code baseline

For new rotating-code experiments use k = floor(t / T), where T is the baseline's --otp-period in whole seconds from 5 through 3,600. The default is 10. The archived pilot used 60. Each test pair shares a fresh 32-byte seed for that trial. The adjacent-slot guard remains 0.5 seconds. At +300 ms injected offset, the [15-second hardware run](baseline/results/control-10s/master.log) recorded 150 checks with zero rejects, six adjacent-code accepts and two rotations. The [incorrect seed](baseline/results/control-10s-wrong/master.log) produced ten rejects from ten checks. The shorter interval does not bind the code to the payload. The authenticated protocol does not use this shared code.

## 1. The answer in plain language (original pilot)

A sensor can prove who sent a message, and the master can check whether the reading is recent enough to use. These are separate questions. A genuine sensor can send an old reading. A faulty or compromised sensor can also sign a false value. Authentication cannot tell whether the measured temperature is true.

We tested two boards. The ESP32-CAM sent a synthetic counter in place of a physical measurement. The ESP32 checked each reading and sent back a receipt. The camera stayed off. A **release** means the master passed the reading through its final software check. Nothing controlled a machine.

**The strongest result** is that every one of 400 planned readings at 10 and 50 readings per second passed the master checks and got a matching reply. This covers four short runs, two rates on two builds. In separate tests, both builds refused the wrong peer identity, rejected an altered message and rejected a replay. The result supports a laboratory demonstration with one sensor.

**The limit** appeared at 100 readings per second. With the optimized build, the repeat trial planned 100 readings, sent 79, released 79 and matched 69 receipts. The other 21 were never sent. The sensor stopped after three consecutive missing receipts. Calling this either “100% reliable” or “31 packets lost on the radio” would be misleading.

### Is more implementation necessary now?

| Your goal | Decision | Reason |
|---|---|---|
| Explain the protocol and show the current prototype | Stop here | The working two-board demonstration and its limits are documented. Use 10 Hz for a demonstration. |
| Claim reliable 100 Hz operation | More work required | A new reading is due every 10 ms. Even at 50 Hz, the optimized 95th percentile reply took 13.093 ms. |
| Leave sensors unattended through resets and outages | More work required | This firmware stops at terminal failure. A person or the USB runner starts a new session. |
| Claim one reply strategy is better | Comparative experiments required | Only one outstanding sample policy was measured. |
| Claim lower energy, many-node performance, industrial readiness or a proven PhD contribution | More evidence required | No measured power, real acquisition ground truth, multi-sensor contention or independent implementation comparison is available. |

The stopping point is appropriate for a **pilot report**. Retain the failed runs. The experiment identified a real limit without relaxing authentication, replay or age checks.

## 2. What we built

| Part | Role in the experiment |
|---|---|
| Master ESP32, COM5 | Checks sensor identity, records challenge start time, verifies telemetry, checks age twice and answers. |
| Sensor ESP32-CAM, COM6 | Checks master identity, marks a verified challenge, generates the next synthetic reading and checks replies. |
| Trusted USB host | Resets both boards, transfers public keys and temporary link keys, collects serial summaries and creates CSV files. |
| Radio | Channel 6, power saving off. ESP-NOW sends directly. The Wi-Fi control used UDP through a WPA2 master access point. |
| Environment | Native ESP-IDF 6.1.1, classic ESP32 silicon revision 3.1, 4 MB flash per board. One sensor and one master. |
| Dashboard | Reads saved results after trials. It cannot observe current connectivity or directly detect attackers. |

### Why keep the original six-digit idea?

The idea is a useful control. It lets us ask how much time a shared rotating code costs and what it can actually prove. The prototype recomputes the code for each message and checks it in both directions.

1. **Plain ESP-NOW** establishes the cost of sending and echoing data.
2. **Wi-Fi UDP** measures a different complete network setup. It includes Wi-Fi security and the IP stack.
3. **ESP-NOW CCMP** adds native encrypted unicast with a link key for the pair.
4. **Rotating code** sends a six-digit value in a four-byte field over plaintext ESP-NOW. It covers the minute number only. A valid code can be copied while it is accepted. A shared seed also cannot distinguish one enrolled sensor from another.
5. **v1.1** runs over encrypted ESP-NOW and adds separate device signatures, short-lived session keys, message integrity, replay checks and evidence about reading age.

The Wi-Fi driver handles native CCMP. The custom v1.1 checks happen after the ESP-NOW receive callback, before release to the application. The original goal of dropping every invalid message inside the radio driver has **not** been demonstrated. The application cannot count every driver-level rejection.

### What happens in v1.1?

- **Enrollment.** Each board creates an Ed25519 signing key after Wi-Fi starts. Only the public key leaves the board. The trusted host tells each side which public key and radio address to expect. Each test boot creates a new identity. Replacing a board during trusted enrollment is outside this test.
- **Mutual authentication.** Four EDHOC messages use method 0 and suite 4. Both boards sign, check their peer's pinned identity, and use temporary X25519 keys. The final flight confirms the exchange. No early telemetry is authorized.
- **Timing.** The sensor sends READY. The master starts a timer and sends a fresh random challenge called an anchor. The sensor verifies it, starts its own timer and confirms. The master acknowledges. The sensor signals activation. A qualifying first sample can also prove activation.
- **Reading.** Each sample carries its stream, acquisition number, anchor, elapsed time and value. The master checks the protected packet, sequence, acquisition order and freshness. It rechecks freshness when releasing the value. It can attach a challenge to the reply for **future** samples.
- **Failure.** A damaged tag cannot advance replay state. A valid old sequence cannot cause a second release. A retry uses the original bytes and original time mark. If a session fails, the lab run ends.

A rogue sender can delay, drop, repeat or change traffic under the research model. The argument assumes keys and randomness are trustworthy, timers stay inside stated limits and sampling is honest. It gives no promise of delivery under jamming, truth from a compromised sensor, safe actuation, or protection from physical key extraction.

## 3. Measurements

**How to read the tables.** Hz means readings per second. One millisecond (ms) equals 1,000 microseconds (µs). Round-trip time (RTT) measures a request and its reply on one clock. P95 is the value at or below which at least 95% of the measured replies fall. A missing reply has no measured latency.

### 3.1 Radio and security controls

Every cell below covers two runs of 100 requests each. Mean RTT values average the two run means. P95 values are listed separately because raw per-packet timings were not retained. The first experiment compared two network setups. The second compared three security modes with a newer firmware image.

| Experiment and mode | 10 Hz mean ms | 50 Hz mean ms | 100 Hz mean ms | Overall mean ms | Largest RTT ms | Received and echoed |
|---|---:|---:|---:|---:|---:|---:|
| Radio, plain ESP-NOW | 5.529 | 5.400 | 5.215 | 5.381 | 11.593 | 600/600 |
| Radio, Wi-Fi UDP | 8.954 | 8.675 | 9.517 | 9.048 | 38.047 | 600/600 |
| Security, plain ESP-NOW | 5.734 | 5.431 | 5.488 | 5.551 | 12.274 | 600/600 |
| Security, CCMP | 6.128 | 6.280 | 6.140 | 6.182 | 15.334 | 600/600 |
| Security, rotating code | 8.734 | 8.312 | 8.746 | 8.597 | 25.154 | 600/600 |

| P95 per pass in ms | 10 Hz | 50 Hz | 100 Hz |
|---|---:|---:|---:|
| Radio, plain ESP-NOW | 8.597 / 8.687 | 8.797 / 8.521 | 8.470 / 8.583 |
| Radio, Wi-Fi UDP | 13.727 / 13.196 | 14.150 / 13.807 | 16.477 / 24.753 |
| Security, plain ESP-NOW | 8.843 / 8.898 | 8.609 / 8.687 | 7.898 / 8.935 |
| Security, CCMP | 8.993 / 8.881 | 9.239 / 9.008 | 9.155 / 9.584 |
| Security, rotating code | 15.526 / 11.271 | 12.633 / 11.256 | 13.442 / 11.771 |

The first comparison showed 3.667 ms lower mean RTT for direct ESP-NOW. Within the second experiment, CCMP added about 0.632 ms and the rotating code added 3.046 ms relative to the same build's plaintext mode. These differences include radio variation, filtering and logging. The rotating code's measured verification time averaged 714 µs on the master and 709 µs on the sensor. Caching the code could change the result.

[Radio CSV](baseline/results/comparison.csv) and [security CSV](baseline/results/security.csv) include each run's median, P95, P99, maximum, delivery, throughput and memory. The [radio notes](baseline/results/README.md) and [security notes](baseline/results/security.md) link to the raw captures.

### 3.2 Protocol v1.1

Each row is **one run** with 100 planned readings. Completion means that the trial finished. It does not prove that another run will finish. The optimized build applies the compiler's -O2 setting to the main component and its portable crypto dependencies. The underlying ESP-IDF radio and PSA libraries kept their settings.

| Build | Hz | Sent | Released | Replies matched | Unsent | Unmatched sent | Mean / P95 ms | Renewals |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Default | 10 | 100 | 100 | 100 | 0 | 0 | 9.957 / 12.860 | 14 |
| Default | 50 | 100 | 100 | 100 | 0 | 0 | 9.619 / 12.605 | 2 |
| Default, stopped | 100 | 4 | 4 | 1 | 96 | 3 | 9.451 / 9.451* | 0 |
| Optimized | 10 | 100 | 100 | 100 | 0 | 0 | 9.137 / 12.085 | 14 |
| Optimized | 50 | 100 | 100 | 100 | 0 | 0 | 9.066 / 13.093 | 2 |
| Optimized repeat, stopped | 100 | 79 | 79 | 69 | 21 | 10 | 8.639 / 10.655* | 1 |

\* These times describe only replies the sensor matched. A single reply in the default 100 Hz trial says very little. Faster-looking means can occur because slow or missing responses were excluded. The sensor checks its timer in a loop, so a reply processed around a slot boundary can have a measured RTT above the nominal interval.

**Why 100 Hz was different.** At 10, 50 and 100 Hz the next reading is due after 100, 20 and 10 ms respectively. The lab firmware tracks one outstanding sample. It closes an unanswered transaction at the next scheduled acquisition or after 250 ms, whichever comes first. Three consecutive unanswered transactions end the sensor trial. The master counts reception separately. A lost or late receipt does not undo a master's release. One master MAC failure was recorded in the optimized repeat. We cannot assign a cause to each missing receipt.

**The 34 ms freshness budget is separate.** It limits the estimated age of a reading at use. The 10 ms interval governs when the next transmission is due. A sample can pass the first test even if the reply is too late for the second.

The first optimized 100 Hz sensor capture recorded 99 submissions and 86 answers, with 14 total misses including one unsent slot. The master's summary was missing. It is [retained separately](v11/results/optimized/rate2.sensor.log) and excluded from paired totals. The repeated 100 Hz trial has both logs. The original default CSV's setup fields for the stopped run were recovered from its logs. The dashboard also flags a pre-enrollment USB timeout and the initial rotating-code boot assertion failure. Neither produced a comparable trial.

### 3.3 Setup, verification and timing evidence

The session column ends at local key derivation. Active includes the subsequent protected activation. The master starts timing when it admits the first flight. The sensor starts before handshake setup. Neither includes complete provisioning or boot time.

| Build, Hz | Sensor session / active s | Master session / active s | Master / sensor authenticated records | Master / sensor verification total ms | Largest release bound ms |
|---|---:|---:|---:|---:|---:|
| Default 10 | 5.212 / 5.237 | 4.939 / 4.975 | 131 / 116 | 103.572 / 92.591 | 15.981 |
| Default 50 | 5.210 / 5.234 | 4.941 / 4.972 | 107 / 104 | 86.257 / 82.375 | 14.488 |
| Default 100* | 5.214 / 5.236 | 4.941 / 4.973 | 7 / 3 | 5.628 / 3.868 | 13.973 |
| Optimized 10 | 3.050 / 3.068 | 2.827 / 2.854 | 131 / 116 | 93.752 / 86.611 | 14.968 |
| Optimized 50 | 3.064 / 3.089 | 2.841 / 2.876 | 107 / 104 | 79.060 / 77.610 | 18.703 |
| Optimized 100* | 3.063 / 3.084 | 2.840 / 2.870 | 84 / 72 | 62.526 / 58.333 | 14.099 |

At 10 Hz sensor activation fell by about 2.17 seconds, or 41.4%. The observed maximum bound among these six runs was 18.703 ms. That left 15.297 ms against the assumed deadline. No late, uncertain, denied, superseded, invalid-tag or replay counts appeared in the six normal paired runs. No queue overflow was reported. The firmware counted retries during setup and control exchanges, including duplicates. For default runs the master/sensor counts were 3/4 each. With optimization they were 2/4 each.

The verification totals include time spent opening protected records. They are not CPU utilization. For example, at optimized 50 Hz, 79,060 µs divided by 107 authenticated master records is about 739 µs per accepted record. This is a workload ratio. It can include attempts that never get accepted. The baseline stops timing at the incoming callback or socket return. v1.1 includes receipt authentication and usually returns a smaller reply. Subtracting those RTTs would not isolate the cost of cryptography.

[Default measurements](v11/results/rates01/runs.csv) | [Optimized measurements](v11/results/optimized/runs.csv) | [100 Hz repeat](v11/results/recheck/runs.csv)

### 3.4 Security and clock tests

| Controlled change | Observation | What it tells us |
|---|---|---|
| Master pinned the wrong sensor | Flight 3 failed. No telemetry. | The master checked the sensor's proof. |
| Sensor pinned the wrong master | Flight 2 failed. No telemetry. | The sensor checked the master's proof. |
| One altered tag and one repeated older record | One invalid tag and one replay counted in each test. All ten genuine samples released once per test. | The tested messages were blocked. This does not cover every possible forgery or replay. |
| First confirmation omitted | 10/10 released on both builds. Optimized sensor active at 3.332 s. | A cached retry repaired one lost control message. It did not recover a destroyed session. |
| Wrong rotating-code seed | 10 checks, 10 rejects, zero echoes | Explicit application rejection. |
| Wrong CCMP local key | 10 submissions, zero application echoes or recorded master deliveries | Consistent with link filtering. The radio's precise drop reasons were unavailable. |
| Rotating code crosses the minute | 50/50 at zero injected offset, 50/50 at +300 ms and 50/50 at −300 ms | Each shifted run used the adjacent code three times on each side. Startup tests covered ±500 ms and one µs outside. |

See [default controls](v11/results/pilot/runs.csv), [optimized controls](v11/results/controls/runs.csv), [wrong keys](baseline/results/negative01/) and [clock tests](baseline/results/security.md). The injected clock shifts were fixed offsets. They do not measure oscillator drift over time. The maximum tolerable hardware error and true false rejection rate remain unknown. There is no independent record of the actual age of every legitimate reading.

### 3.5 Flash, RAM, throughput and energy

| Firmware | Application image, bytes | Lowest recorded sensor free heap, bytes |
|---|---:|---:|
| Original radio pilot | 804,272 | ESP-NOW 199,152 and UDP 189,704 |
| Security comparison | 807,728 | Plain 198,144, CCMP 197,928 and rotating code 197,988 |
| v1.1 default | 833,776 | 177,976 |
| v1.1 optimized | 827,712 | 178,108 |

The optimized application used 6,064 fewer flash bytes than default and 19,984 more than the security comparison image. On the paired rate trials minimum free master heap was 178,180 bytes for default and 178,184 for optimized. Low-water marks include stacks, buffers and the SDK. Differences do not isolate the RAM cost of authentication. Free heap is not allocated RAM.

- The 76-byte baseline requests yielded 6,080, 30,400 and 60,800 request bits per second at 10, 50 and 100 Hz. This excludes replies, radio headers and retries.
- The successful v1.1 runs released 100 readings over nominal 10 s and 2 s windows. That gives 10 and 50 readings per planned second. At four useful bytes each the useful rates are 320 and 1,600 bits/s. Actual sustained peak throughput and maximum node count are unknown.
- CPU percentage requires busy-time measurements over a defined interval. Wall time in verification can include preemption. The pilot lacked CPU counters. The later [50 Hz study](BENCH.md) reports dual-core runtime measurements.
- No current or voltage trace was collected. We cannot report watts, joules, battery life or actual energy savings. The earlier scheduling example uses invented test costs only.
- One pair exercised higher packet rates. One fast sensor cannot represent many independent radios competing for the channel. There was no controlled distance, interference, temperature or sleep study.

## 4. How to calculate the metrics

Use the same units on both sides of a formula. A ratio with a zero denominator is undefined. The dashboard uses a dash when timing is unavailable. Raw logs may store zero in that case.

| Metric | Calculation and interpretation |
|---|---|
| Period | 1 / rate in seconds. Firmware uses floor(1,000,000 / Hz) µs. |
| RTT | Local time at matched response minus local send time. Mean = sum of measured RTTs divided by matched replies. |
| Percentile | Sort n timings low to high. Pick rank ceil(p × n / 100), starting at one. |
| Additional latency | Mean with the feature minus matched control mean. Percentage change = 100 × difference / control mean. |
| Unique delivery | 100 × unique requests received / local submissions. The v1.1 summary records admissions and releases separately. These ratios are not raw link delivery when timing checks reject a sample. |
| Reply success | 100 × replies matched / submissions. Unsent = planned − submitted. Unmatched = submitted − replies matched. |
| Release yield | 100 × releases / planned. Formal coverage also requires each release to satisfy a distinct on-time demand. The firmware does not record those slot assignments. |
| Throughput | Unique accepted requests / stated window in seconds. Multiply by 8 × bytes of interest for bits/s. Distinguish reading bytes, datagram bytes and actual air traffic. |
| False rejection | Timely authorized unique readings incorrectly rejected / all timely authorized unique readings tested. A missing reply alone cannot establish this numerator. |
| Replay rejection | Replay attempts rejected / known replay attempts. One of one in each controlled repeat. A replay sent from the peer in a fresh link frame tests the application. |
| Clock tolerance | Largest tested clock error meeting a stated decision criterion. Offset in ms and rate error in ppm are different quantities. |
| Age slack | Deadline minus upper age bound. A negative value means the reading is too old to certify. |
| CPU | 100 × busy core-seconds / available core-seconds for the same window. State how many cores are counted. |
| Power and energy | P(t) = V(t) × I(t). E = integral of P(t) over time, approximately sum of V × I × interval in seconds. Average power = E / duration. |
| Cost per success | Sensor joules / successful slots, master joules / successful slots and their sum. Zero successes gives no finite cost per success. Include idle, startup, reception and retries consistently. |
| Scalability | Repeat at N physical nodes. Compare each stream's coverage, worst missed run, P95, total throughput and energy at the same demand per sensor. |
| Confidence with zero observed events | For n independent comparable trials, the one-sided 95% upper probability bound is 1 − 0.05^(1/n). This follows from (1 − p)^n = 0.05. Packets in one run share conditions and cannot be counted as independent replications without evidence. |

**Worked 100 Hz example.** The sensor sent 79/100. The master released 79/79 submitted readings. The release yield was 79/100 = 79%. Reply success was 69/79 = 87.34%. Matched replies per planned slot were 69/100 = 69%. The 10 unmatched submissions plus 21 unsent slots explain the difference. The 79 releases cannot establish a sustained rate of 79 Hz because the run stopped early.

## 5. Protocol arithmetic

### 5.1 Rotating code

The prototype uses a shared 32-byte seed. Let t be the local Unix time in seconds.

~~~text
k = floor(t / 60)
digest = HMAC-SHA256(seed, eight-byte big-endian k)
offset = low four bits of digest byte 31
number = big-endian integer from four digest bytes starting at offset
code = (number AND 0x7fffffff) mod 1,000,000
~~~

The receiver checks slot k, also k−1 in the first 0.5 s of the minute and k+1 in the last 0.5 s, including the boundaries. A uniform random guess has a 1/1,000,000 chance against one accepted number and at most 2/1,000,000 if two different numbers work. Observing a still-valid code avoids guessing. The four-byte field replaces four bytes of test fill, so the comparison stayed at 76 bytes.

### 5.2 Session, nonce and replay

The wire prefix is 2 bytes of magic, 1 version, 1 type, 4 sensor ID, 8 exchange or session ID, 4 sequence and 2 body length. Total = 22 bytes. The version byte is 02. Handshake body limit = 250 − 22 = 228 bytes. Protected body limit = 250 − 22 − 16 = 212 bytes.

The local stream manifest has 1 + 57n bytes for n streams. One stream takes 58 bytes. Its physical value would be signed integer × 10^(decimal exponent). The synthetic counter has exponent zero.

~~~text
context = "IOT-AUTH" || version || bearer || network || master || sensor
          || revision || exchange ID || responder ID || SHA-256(manifest)
length  = 8 + 1 + 1 + 8 + 4 + 4 + 4 + 8 + 8 + 32 = 78 bytes
sensor-to-master key = EDHOC exporter(32768, context, 32 bytes)
master-to-sensor key = EDHOC exporter(32769, context, 32 bytes)
session ID           = EDHOC exporter(32770, context, 8 bytes)
nonce                = session ID || 4-byte sequence = 12 bytes
ciphertext and tag   = ChaCha20-Poly1305(direction key, nonce, body, 22-byte header)
~~~

Here || joins byte strings. Responder ID in the context means the fresh connection ID C_R. The earlier master field is the fixed four-byte role identity. Each direction starts at sequence 1 and uses a different key. The 16-byte tag authenticates the complete header and encrypted content. A retry resends cached bytes and does not allocate a second nonce for the same packet.

For the 64-bit replay window let h be the largest accepted sequence, M the bitmap, and n the incoming number. Initially h = M = 0. Bit zero represents h. First authenticate the packet and check whether the control is allowed in this state.

~~~text
Reject n = 0 or n above the session limit.
If n > h, let gap = n − h.
    For gap ≥ 64 set M = 1.
    Otherwise set M = ((M shifted left by gap) AND (2^64 − 1)) OR 1.
    Set h = n.
Otherwise let gap = h − n.
    Reject gap ≥ 64 or an already-set bit at gap.
    Otherwise set bit gap in M.
~~~

An exact cached retry can receive the previous answer without another release. Unauthenticated data cannot move the window. For samples, the acquisition ID must also exceed the stream's previous high-water mark. A genuine late reading consumes its sequence. For a known token the acquisition high-water mark advances even when the age check fails.

### 5.3 Bytes and retry budgets

| Data sent | Profile bytes |
|---|---:|
| Four handshake bodies | 45 + 114 + 89 + 17 = 265 |
| Handshake including four headers | 265 + 88 = 353 |
| READY, ANCHOR, CONFIRM, CONFIRMED, ACTIVATED | 38 + 54 + 58 + 42 + 58 = 250 |
| Loss-free setup before telemetry | 353 + 250 = 603 |
| SAMPLE | 22 + (2 stream + 8 acquisition + 16 token + 8 elapsed + 4 value) + 16 = 76 |
| Normal receipt, combined receipt, REQUEST, REKEY | 43, 59, 43, 38 |
| One sample and normal receipt | 76 + 43 = 119 |
| Standalone timing renewal | 54 + 58 + 42 + 58 = 212 |
| Extra bytes when attaching renewal to an existing receipt | 16 + 58 + 42 + 58 = 174 |

A sample spends 72 bytes beyond its four-byte reading. The useful fraction is 4/76 = 5.26%. A combined renewal saves 38 profile bytes and one datagram relative to a separate challenge. Assuming no retries, N samples, P combined renewals and S standalone renewals, the basic budget is 603 + 119N + 174P + 212S bytes, plus 43 per explicit request and any other extra traffic. For N = 100 and P = 14 with no standalone exchanges this is 14,939 bytes. It is a calculation, not captured airtime. It excludes CCMP, Wi-Fi headers, radio acknowledgments and retries.

The designed per-flight wait is 250 + 500 + 1,000 + 2,000 = 3,750 ms. Three retransmissions give four attempts. A 15 s candidate or cache lifetime must not be extended by duplicates. The specified recovery calendar reserves 24 s per setup, a 16–17 s inter-attempt delay and up to 25 s deferral. Two attempts fit because 2 × 24 + 17 + 25 = 90 s. A new episode follows a 30 s cooldown. For a duration measured locally as z, use (z+q)/(1−ρ) for a conservative upper time and max(0,z−q)/(1+ρ) for a lower time. Expiry uses the upper estimate and minimum waits use the lower estimate.

The full design retires sessions at 24 hours or 2^24 = 16,777,216 records per direction, with replacement beginning at 23 hours or 2^24 − 1,024 = 16,776,192. These long-term policies and the two-attempt calendar are **specification targets**. The measured application performs one short attempt per boot. [Detailed state transitions](research/v1.1/operations.md)

## 6. How old can a reading be?

**Simple idea.** The master knows how long ago it sent a random challenge. The sensor can prove how long it waited after checking that challenge before sampling. Subtract only the waiting time that is certain. Leave a margin for both clocks and any delay before the reading is used. No synchronized wall clock or GPS is required for this calculation.

### 6.1 Variables and assumptions

The physical order is t₀ ≤ tₐ ≤ tₘ ≤ tₛ ≤ tᵥ ≤ tᵤ.

| Symbol | Meaning |
|---|---|
| t₀ | Master starts the timer just before the first release of the challenge. |
| tₐ | Sensor marks the verified challenge. |
| tₘ | Oldest physical contribution to the new reading. No old filter input may precede the anchor. |
| tₛ | Sensor timestamps the acquisition. The lag tₛ − tₘ is at most bₛ. |
| tᵥ | Master makes the final check. |
| tᵤ | Consumer uses the value. The gap tᵤ − tᵥ is at most bᵤ. |
| G and d | Master elapsed reading over t₀ to tᵥ, and sensor elapsed reading over tₐ to tₛ. |
| ρg and ρs | Maximum fractional clock rate errors. Divide parts per million by 1,000,000. |
| qg and qs | Worst errors in the reported intervals. Two independent endpoint error bounds of e allow up to 2e total. |
| D | Maximum age permitted for this stream. |

For any interval x ≤ y, either local clock Cⱼ must obey the following rule, including across any allowed sleep states.

~~~text
0 ≤ ρⱼ < 1
(1 − ρⱼ)(y − x) ≤ Cⱼ(y) − Cⱼ(x) ≤ (1 + ρⱼ)(y − x)
|G − (Cg(tᵥ) − Cg(t₀))| ≤ qg
|d − (Cs(tₛ) − Cs(tₐ))| ≤ qs
~~~

Absolute offsets cancel when subtracting readings from the same clock. Time-varying rates are allowed inside these bounds. If an interval is untrustworthy, the prototype cannot certify age from it.

### 6.2 The bound and its proof

~~~text
B = (G + qg)/(1 − ρg)
L = max(0, d − qs)/(1 + ρs)
A = tᵤ − tₘ
U = B − max(0, L − bₛ) + bᵤ
A ≤ U
~~~

1. Even the slowest allowed master gives tᵥ − t₀ ≤ B.
2. Even the fastest allowed sensor gives tₛ − tₐ ≥ L.
3. Acquisition can precede the timestamp by at most bₛ. It cannot precede the verified challenge. Therefore tₘ − t₀ ≥ tₘ − tₐ ≥ max(0, L − bₛ).
4. Write age as (tᵥ − t₀) − (tₘ − t₀) + (tᵤ − tᵥ). Substitute the bounds. This gives A ≤ U.

Reject negative intervals, arithmetic overflow or L > B. With identity, integrity, replay, token, stream and acquisition checks passed, permit the timing decision only when **U ≤ D**. Recompute at use. If release is delayed beyond bᵤ, check again. A small predicted network delay cannot replace the check.

**Why it cannot generally be tightened.** For consistent evidence choose t₀ = tₐ = 0, tₛ = L, tₘ = max(0,L−bₛ), tᵥ = B and tᵤ = B+bᵤ. Extreme allowable rates and independent interval errors produce the observations. The age equals U. If positive delays can approach zero the same value can be approached. More precise guarantees require more information.

**Earlier special case.** With zero interval error and d/(1+ρs) ≥ bₛ, the formula reduces to G/(1−ρg) − d/(1+ρs) + ε where ε = bₛ+bᵤ. The full version prevents subtracting time that cannot be guaranteed. The theoretical master-only fallback sets L = 0 if post-challenge acquisition remains independently proven. v1.1 disables this fallback.

### 6.3 Integer arithmetic in the firmware

Use µs, R = 1,000,000 and integer rates pg and ps in ppm. Check before rounding. Ceiling rounds up. Floor rounds down.

~~~text
w = max(0, d − qs)
If w × (R − pg) > (G + qg) × (R + ps), reject inconsistent timing.
B = ceil((G + qg) × R / (R − pg))
L = floor(w × R / (R + ps))
U = B − max(0, L − bₛ) + bᵤ
~~~

Example with the pilot's assumed margins, G = 110,000 µs, d = 100,000 µs, both rates 1,000 ppm and qg = qs = bₛ = bᵤ = 100 µs. B = 110,211 µs, L = 99,800 µs and U = 10,611 µs. This clears the 34,000 µs test if all other checks hold. These are worked inputs.

### 6.4 Why a correct reading may be rejected

With perfect clocks, G = 10.080 s, d = 10.000 s and zero margins, U = 80 ms. A 1 ms challenge delay gives a sample age of 79 ms. A 70 ms challenge delay gives a sample age of 10 ms. Both produce the same elapsed readings. A 50 ms deadline forces rejection of both because one possible history is unsafe. Half the round trip cannot resolve the ambiguity.

Other checks from the [worked validation record](research/validation.md) illustrate corner cases.

| Case | Result |
|---|---|
| Both clocks 50 ppm, d = 10 s, bᵤ = 2 ms, other errors zero | At G = 10.080 s the bound is 83.004 ms. At G = 10.120 s it is 123.006 ms. A 100 ms decision changes in the queue. |
| G = 100 ms, d = 3 ms, bₛ = 5 ms, bᵤ = 2 ms, exact clocks | U = 102 ms. No sensor wait is certain. |
| Exact G = 20 ms and d = 21 ms | Inconsistent. Reject. |
| Exact G = 120 ms, d = 20 ms, zero margins | U = 100 ms. Equality passes a 100 ms deadline. One more unbudgeted µs fails. |

### 6.5 Multiple anchors and the offline graph

For the same acquisition and use event, each valid prior anchor gives an upper bound Uⱼ. Therefore A ≤ minⱼ Uⱼ. If challenge A begins at 0 s and reaches the sensor at 0.010 s, and challenge B begins at 5 s and reaches it at 5.100 s, a sample at 10 s used at 10.080 s gives bounds of 90 and 180 ms. The older anchor is better here.

For the stronger offline method, express each trusted measurement z as an interval ℓ ≤ tᵧ − tₓ ≤ h.

~~~text
ℓ = max(0,z−q)/(1+ρ)
h = (z+q)/(1−ρ)
x → y has weight h
y → x has weight −ℓ
~~~

Omit infinite limits. Include causal order, acquisition and use budgets. A negative cycle means the evidence is inconsistent. Otherwise, adding edge inequalities along any path cancels intermediate times. The shortest path from measurement to use gives the smallest upper limit implied by those edges. No path means no finite guarantee. Shortest distances satisfy the edge inequalities by the triangle inequality, so the bound is tight for the represented feasible connected system. Extra anchors improve it only when they supply useful new constraints. The firmware uses one anchor per sample.

### 6.6 Numerical validation

The earlier exact grid used independent gateway and sensor rates g,s from {999,1000,1001} local µs per real ms. Challenge delay h was in {0,1,20,200} ms, wait w in {0,10,1000,10000} ms and final delay p in {0,10,99,100,101,300} ms. Each error eg,es was in {−1,0,1} µs. Both lag budgets were zero.

~~~text
G = g(h+w+p) + eg
d = sw + es
(G+1) × 1001 − max(0,d−1) × 999 − p × 999 × 1001 ≥ 0
~~~

The product 3² × 4 × 4 × 6 × 3² gives 7,776 combinations. Excluding negative readings leaves 7,110. The bound underestimated age zero times and reached equality 48 times. The naive G−d calculation underestimated it 1,176 times after converting units. These are grid counts, not field probabilities.

## 7. When should a sensor renew its timing evidence?

An anchor can be reused for many readings. Uncertainty grows with time. Renew too frequently and the radio sends extra messages. Renew too late and a genuine reading may lack enough evidence.

Let x = tₛ − tₐ. Let δ allow for challenge issuance to sensor verification and r for acquisition mark to final check. They include waiting, verification and radio time. These are planning assumptions.

~~~text
G ≤ (1+ρg)(δ+x+r) + qg
d ≥ (1−ρs)x − qs
a = (1+ρg)/(1−ρg)
c = (1−ρs)/(1+ρs)
K = a(δ+r) + 2qg/(1−ρg) + 2qs/(1+ρs) + bₛ + bᵤ
U ≤ K + (a−c)x
Hᵢ = (Dᵢ−K)/(a−c)  when K ≤ Dᵢ and a > c
~~~

Substitute the largest G and smallest d into the age equation. Removing the helpful clipping can only increase the estimate. The two q terms each appear twice because the reported interval can already be wrong and the verifier must also allow for that uncertainty. Solve K + (a−c)x ≤ Dᵢ for x to get Hᵢ.

- K > Dᵢ means the forecast cannot certify even immediate acquisition. A real reading may still pass its own check.
- K = Dᵢ and a > c allows only immediate acquisition. If a = c and K ≤ Dᵢ there is no drift-driven expiry. Session limits still apply.
- Use ceil(K) and floor(H) in integer planning. A sensor's local elapsed reading z is safe for planning if (z+qs)/(1−ρs) ≤ Hᵢ.
- Forecasts cannot authorize release. Only confirmed timing evidence counts. The master measures from the first challenge send, including retries.

**Hardware pilot calculation.** D = 34,000 µs. Both clock allowances are 1,000 ppm = 0.001. Both q terms and both lag budgets are 100 µs each. δ+r = 30,000 µs. Therefore a = 1001/999 and c = 999/1001. K is approximately 30,660.06046 µs and rounds up to 30,661. H = floor(3,339 × 999,999 / 4,000) = **834,749 µs**. The master looks ahead one period plus 50 ms and can attach renewal to a receipt. The sensor can request renewal when its own forecast expires. Fourteen renewals in a ten-second trial and two in a two-second trial are consistent with different trial durations. They do not establish energy savings.

**Independent theoretical example.** Both clocks at 50 ppm, δ+r = 80 ms, q terms zero, bₛ+bᵤ = 2 ms and D = 100 ms yield K = 82.0080004 ms and H ≈ 89.9599978 s before integer rounding. At 89 s the envelope gives 99.808 ms. At 90 s it gives 100.008 ms. With zero drift, K = 82 ms and drift causes no expiry.

## 8. Energy scheduling for several sensors

This is the research model. It has not been deployed on the two-board bench. The goal is to spend the least energy while still meeting the required readings, each with trustworthy age evidence.

### 8.1 Describe the choices

Divide time into slots t = 1,…,T. For stream i, let rᵢₜ be 1 when a reading is required and 0 otherwise. The total demand Nᵢ = Σₜ rᵢₜ must be positive. Each sensor j follows a path through a graph. At each slot the state records the battery, sleep state, session, confirmed anchor, queued work and missed readings. An edge e is a feasible choice such as sleeping, sampling, replying, renewing, retrying or recovering. Split the slot if the order of actions matters.

A delayed retry keeps its original acquisition time. An anchor sent in a receipt only helps later samples. Sleeping still advances time and may invalidate evidence. The verifier determines whether a unique acquisition qualifies. An optimizer cannot simply choose to declare success.

| Symbol | Meaning |
|---|---|
| xⱼₑ | Binary choice, 1 if device j takes edge e. |
| Eˢⱼₑ and Eᴳⱼₑ | Sensor energy and extra master energy for that choice, in joules. |
| wⱼ and wG | Weights for battery priorities. Set all to one for total joules. |
| bⱼₑₖ and Cₖ | Amount of resource k consumed by the edge and the available capacity. |
| yᵢₑ | 1 only if the edge delivers a distinct eligible observation for stream i on that known trace. |
| Yᵢₜ | Credited observation for that slot. |
| αᵢ and mᵢ | Minimum required coverage fraction and largest allowed run of missed demands. |

### 8.2 Exact optimization on a known trace

~~~text
Minimize    gateway base energy + Σⱼ,ₑ xⱼₑ (wⱼ Eˢⱼₑ + wG Eᴳⱼₑ)

For every device j and graph state v,
    sum of outgoing choices − sum of incoming choices
        = +1 at the starting state
        = −1 at the final state
        =  0 everywhere else

For each resource k,                  Σⱼ,ₑ bⱼₑₖ xⱼₑ ≤ Cₖ
For each stream i and time t,          Yᵢₜ = Σ over j,e with t(e)=t of yᵢₑ xⱼₑ ≤ rᵢₜ
For each stream i,                     Σₜ Yᵢₜ ≥ ceil(αᵢ Nᵢ)
For every window W of mᵢ+1 demands,    Σ over t in W of Yᵢₜ ≥ 1
Coverageᵢ = Σₜ Yᵢₜ / Nᵢ
Worst stream coverage = min over i of Coverageᵢ
~~~

The flow equations select one continuous schedule per device. The capacity equation prevents two uses of one radio at the same instant. Reserve downlink, uplink, CPU and mandatory messages separately where needed. The window rule ensures there is at least one success in every group of mᵢ+1 consecutive required observations. Carry the missed count across planning windows.

Add optional battery limits Σₑ xⱼₑ Eˢⱼₑ ≤ battery budgetⱼ and a corresponding master budget. Count idle power once, including time spent listening. A schedule that saves power by dropping required readings fails the constraints. If no schedule works, report that result. A separate degraded-service calculation can first minimize maximum fractional shortfall, then missed demands, then energy. Never weaken verification.

This binary linear program is exact only for the choices and resource conflicts represented in its graph. Interference that depends on simultaneous choices needs additional joint constraints.

### 8.3 Online scheduling

The real master does not know the future. A policy π maps observable history to actions. The stochastic problem minimizes expected energy Eπ[cost] under Eπ[Coverageᵢ] ≥ αᵢ and a stated probability limit Prπ(longest missed run > mᵢ) ≤ εᵢ. Histories that look identical must lead to the same decision until new evidence arrives. No policy can promise delivery if all radio traffic is blocked.

For acquisition time t and completion allowance F, a candidate start s must satisfy s+F ≤ t and t−s ≤ H, hence t−H ≤ s ≤ t−F in common time units. Reserve wake and radio windows. Serve peers with fewest remaining opportunities first, then earliest last opportunity and lowest sensor ID. Pick the feasible action with lowest incremental cost, preferring a later start on ties. Replan after loss or confirmation. This is a heuristic. Compare the energy gap 100 × (online cost − offline cost) / offline cost only at equal obligations and positive offline cost.

**Worked example.** One downlink per slot. Sensor A needs a reading by slot 2 and can renew in slot 1 for 2 mJ or slot 2 for 1 mJ. B needs one by slot 3 and can renew in slot 2 for 1 mJ or slot 3 for 5 mJ. Each can choose any subset of two available slots. That gives 4 × 4 = 16 combinations. Five satisfy coverage and capacity.

| A slots | B slots | Extra cost |
|---|---|---:|
| 1 | 2 | 3 mJ |
| 1 | 3 | 7 mJ |
| 1 | 2 and 3 | 8 mJ |
| 2 | 3 | 6 mJ |
| 1 and 2 | 3 | 8 mJ |

The cheapest joint schedule costs 3 mJ. Delaying A to slot 2 forces B into slot 3 and costs 6 mJ. The illustrative difference is (6−3)/6 = 50%. **This is not a measured ESP32 power saving.** If both need slot 2 exclusively, no schedule can meet both demands.

## 9. What the research supports

The previous [search record](research/search-log.md) contains 263 result appearances and 214 distinct URL strings. The [evidence matrix](research/evidence.md) covers six directly relevant ESP-NOW studies and nine related studies. This was a bounded scoping review. URL counts are not counts of independent papers. Existing work already covers device authentication, replay, counters and clock correction. The [research gap](research/review.md) is whether coordinating scarce renewal opportunities across sleepy sensors can reduce energy while preserving a defensible upper bound on physical measurement age at every use.

The strongest comparison would give a conventional authenticated challenge system the same wake windows, clocks and opportunities to attach challenges to replies. Compare it with per-acquisition challenges, fixed renewal, independent renewal, earliest-deadline scheduling and the trace-aware optimization above. Equal security and equal achieved coverage are essential. No claim of global novelty or proven energy advantage follows from this pilot.

### Formal verification and its limits

The [saved v1.1 verification record](research/v1.1/verification/README.md) reports 29 expected outcomes across eight Z3 models. SAT means an example exists. UNSAT means no example satisfies the exact encoded assumptions. Some deliberately weakened tests should produce SAT. The earlier renewal race motivated the activation barrier.

| Model | Main condition tested |
|---|---|
| Agreement | Release requires the matching peer evidence and session epoch. |
| Freshness | Release with age A > D is excluded when the stated bounds hold. |
| Handoff | Revision, session, anchor, stream and acquisition must still match at use. |
| Isolation | Independent ideal roots do not grant access to another honest session. |
| Renewal | Issued generations minus activated generations stays between zero and one. A second renewal cannot start while the barrier is closed. |
| Replay | An accepted sequence remains marked or falls outside the 64-record window. |
| Retry | Four attempts tolerate at most three failed legs under the model's timing and delivery assumptions. Four lost responses can prevent progress. |
| Recovery | Two attempts fit the stated budget. A delayed new first message can still produce contention. |

These are separate abstract checks with ideal cryptography. They do not prove the entire C implementation. The [22 conformance cases](research/v1.1/conformance.md) are a test plan. The [emulated compatibility probe](compatibility/results.md) verified the chosen library paths using public fixtures before physical testing. The USB-enrolled firmware uses real per-boot keys. Independent interoperability, protected storage, persistent revocation, actual clock calibration and safe use by a physical consumer remain open.

### Final recommendation

Keep the optimized 10 Hz demonstration and the recorded 50 Hz result. Present 100 Hz as a measured limitation. For an unattended trial, durable enrollment and recovery come first. If 100 Hz becomes a requirement, measure receipt delays separately and compare alternative schedules while keeping every reading's identity, replay, ordering and age checks intact. Do not treat this bench as a production controller.

### Supporting material

- [Full age derivation](research/foundation.md), [numerical examples](research/validation.md) and [energy model](research/scheduling.md)
- [Wire layout and cryptography](research/v1.1/protocol.md), [renewal and recovery](research/v1.1/operations.md) and [audit changes](research/v1.1/README.md)
- [Baseline firmware](baseline/main/baseline.c), [protocol firmware](v11/main/profile.c), [radio code](v11/main/radio.c) and [test runner](v11/run.py)
- [Dashboard and test instructions](TESTING.md). All results in this report come from saved project records. The dashboard can include later trials without changing this report.
