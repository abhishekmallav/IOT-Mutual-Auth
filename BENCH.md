# 50 Hz hardware study · 16 December 2026

**Recommendation.** Keep the four-receipt window and the calculated renewal horizon for this two-board lab. Three normal runs each delivered 500 out of 500 readings at a target of 50 Hz. These runs lasted about ten seconds each. They establish a repeatable short test, with no claim about all-day operation.

## Setup and evidence

One ESP32 master on COM5 and one ESP32-CAM on COM6 used encrypted ESP-NOW on channel 6. Both reported dual-core ESP32-D0WD-V3 rev 3.1. The sensor generated counters. The camera was idle. The master required the existing mutual authentication, replay checks and 34 ms age gate. Only the finite instrumented tests used the additional workload modes. Neither the 10-second rotating-code control nor internet time drives these timestamps.

[Main measurements](v11/results/bench50/metrics.csv) · [Reverse-order normal](v11/results/repeats/normal/metrics.csv) · [Reverse-order early](v11/results/repeats/early/metrics.csv) · [Reset log](v11/results/bench50/interruption.log) · [Firmware hash](v11/results/bench50/image.log)

The instrumented binary was 833,216 bytes, 3,408 bytes larger than the saved 829,808-byte normal image. esptool verified both writes. The trial folders record the local build hash. The runner does not independently attest the installed binary. Each trial starts with a USB reset and new enrollment. A 100-reading smoke test is separate from the three primary runs.

## Throughput, CPU and memory

| Normal run | Releases / attempts | Matched | Release Hz | Mean / P95 RTT ms | Master CPU | Sensor CPU | Largest age bound ms |
|---|---:|---:|---:|---:|---:|---:|---:|
| First | 500/500 | 500 | 50.0390 | 9.868 / 13.781 | 8.479% | 9.241% | 18.332 |
| Second | 500/500 | 500 | 50.0311 | 9.676 / 13.281 | 8.468% | 9.247% | 18.639 |
| After early renewal | 500/500 | 500 | 50.0237 | 9.755 / 13.466 | 8.459% | 9.225% | 15.061 |

- Release rate = (releases − 1) × 1,000,000 / (last release µs − first release µs). The first reading starts the clock. Arrival jitter explains the slight excess over 50. This measures steady delivery between endpoints, excluding setup and any missing leading or trailing slots. See the counts alongside the rate.
- Per-core scheduled utilization = 100 × (1 − change in idle task runtime / elapsed timer time). Average the two core percentages for chip utilization. Three-run means were **8.47% master and 9.24% sensor**. Core 0 ran about 16.94% and 18.48% respectively. Core 1 was almost entirely idle. The ESP timer backs FreeRTOS runtime counters. A cross-core call updates idle accounting at each boundary. Snapshots bracket the first and final sample processing or send, excluding handshake and final receipt drain. They include measurement overhead. Interrupts can be charged to the interrupted task. This is whole-device scheduled load, with no separate attribution to crypto.
- Minimum reported free heap across these runs was **174,404 B master and 174,460 B sensor**. The smallest remaining main-task stack was **28,500 B master and 28,612 B sensor** out of 32,768 B. These are low-water marks through reporting, including enrollment. Other task stacks and any absolute RAM baseline remain unmeasured. The additional free_heap field is a snapshot near teardown.

## Delivery, false acceptance and false rejection

The master counts verified, fresh-sequence SAMPLE arrivals before the age decision. A receipt can report a refusal. PDR here is verified arrivals / submitted readings. Useful delivery is releases / planned readings. Receipt success is matched replies / submissions. All three were **1,500/1,500** on the primary normal runs. Radio retries below the application are outside these ratios.

With normal synthetic readings treated as eligible, the observed rejection fraction was **0/1,500**. This is a lab proxy for false rejection. An independently timestamped physical source would be needed to confirm actual eligibility. There were no missing normal readings to classify.

The tamper trial and repeats/control0 through control9 each sent 50 legitimate samples, one altered tag and one duplicate. All 550 legitimate samples were released. The master recorded 11 bad tags and 11 replay refusals. Observed false acceptance was **0/11 for each class**. The 22 controls test two fixed cases. They do not estimate a real-world forgery probability.

For zero events in n independent trials with a constant event probability p, P(0) = (1 − p)^n. The one-sided 95% upper limit is 1 − 0.05^(1/n). That gives 0.200% for 1,500 and 23.84% for 11. These are illustrations of sample-size uncertainty. Repeated traffic on one pair can be correlated.

## Injected clock-rate error

The sensor scales only the signed elapsed interval before record protection. With d in microseconds, the transmitted value is floor(d × (1,000,000 + ppm) / 1,000,000). The radio, actual oscillators, send schedule, master checks and handshake are unchanged. The ±1,000 ppm points probe the design envelope. The ±50,000 ppm points are deliberately outside it.

| Injected rate | Verified / sent | Released | Age refusals | Inconsistent or uncertain | Matched receipts |
|---|---:|---:|---:|---:|---:|
| −1,000 ppm | 200/200 | 200 | 0 | 0 | 200 |
| +1,000 ppm | 200/200 | 200 | 0 | 0 | 200 |
| −50,000 ppm | 200/200 | 117 | 83 | 0 | 200 |
| +50,000 ppm | 200/200 | 183 | 0 | 17 | 200 |

At 0.8 seconds from an anchor, 1,000 ppm shifts the interval by 0.8 ms and 50,000 ppm by 40 ms. Underreporting elapsed time increases estimated age. Overreporting can conflict with the master's elapsed time and trigger renewal. The master cannot detect every incorrect clock claim. The mathematical guarantee depends on the original oscillator assumptions. Extreme-error releases have no independent physical freshness validation. These are four test points, not an oscillator calibration or maximum tolerable drift.

## Synthetic scaling and scheduling

The streams case puts a source label in the upper byte of the protected 32-bit value and the slot in the lower 24 bits. The master released **100 readings each for labels 0, 1, 2 and 3**, at 50 Hz aggregate or 12.5 Hz per label. One sender, key pair, session and channel were shared. Radio contention and per-peer memory need additional physical devices.

The first sequence ran normal twice then early. The repeat reversed the order to early then normal. Each row below held for every corresponding trial. Both policies piggyback renewal and reserve the same scheduling margin. The early policy shortens the planning horizon. Neither changes the release gate.

| Renewal horizon | Trials | Renewals per 500 | Application send calls, both boards | Application bytes per 500 | Bytes per release |
|---|---:|---:|---:|---:|---:|
| Calculated 834.749 ms | 3 | 12 | 1,036 | 61,588 | 123.176 |
| Early 400 ms | 2 | 29 | 1,087 | 64,546 | 129.092 |

Using the calculated horizon saved 17 renewals and 2,958 bytes per 500 releases, or **4.58% of application bytes** relative to early renewal. Each avoided renewal saved 174 bytes in these runs. Send counts start at each side's first measured sample and include subsequent control records through the end. They exclude link headers, hidden retries, startup and radio idle time. Both policies released all readings. The Wi-Fi power-save setting remained off. This experiment measures renewal overhead. Coordinated sleep and a joule-optimal schedule remain open.

For a synchronized voltage and current trace, compute E ≈ Σ Vᵢ Iᵢ Δtᵢ and joules per useful reading = E / releases. Use seconds, volts and amperes and align the same measurement windows. Measure both boards and idle time separately. No electrical meter was available. A reduction in packet bytes cannot be converted directly to an energy saving.

## Restart and real power loss

One second after both boards reported ACTIVE in a 1,000-slot trial, the host interrupted the session with a paired RTS reset, enrolled fresh identities and started a 100-slot trial. **100/100 released and matched.** From reset request through completion of that entire new trial took 6.765 s. This includes transmission and cleanup. Time to first release was not measured. This differs from the earlier same-boot recovery after withheld receipts.

Actual supply removal remains untested. The USB adapters provide reset signals. The experiment had no controlled supply switch. The signing identities are volatile, so a trusted operator must verify the boards before reenrollment after a power cycle. For a manual lab test, stop the collector, disconnect all power sources, reconnect the same verified boards, confirm port assignments, then run the smoke command below in a new directory. Record the actual interruption independently. This verifies host-assisted return to service only.

## Reproduce in Windows Command Prompt

Stop LIVE.cmd with STOP-LIVE.cmd and let it release both ports. The bench config is isolated from the normal and rejection builds. Only flash when needed. Use fresh output folder names. The attached boards were left on the instrumented image, which accepts normal live commands.

~~~bat
cd /d D:\VS-Code\Platform-IO\IOT-Auth\v11
call activate.cmd
idf.py -B build-bench -DSDKCONFIG=sdkconfig.bench "-DSDKCONFIG_DEFAULTS=sdkconfig.defaults;bench.defaults" build
idf.py -B build-bench -DSDKCONFIG=sdkconfig.bench "-DSDKCONFIG_DEFAULTS=sdkconfig.defaults;bench.defaults" -p COM5 -b 460800 flash
idf.py -B build-bench -DSDKCONFIG=sdkconfig.bench "-DSDKCONFIG_DEFAULTS=sdkconfig.defaults;bench.defaults" -p COM6 -b 460800 flash
python bench.py results\smoke-new --smoke
python bench.py results\study-new
python bench.py results\repeat-new --reverse
python bench.py results\repeat-new --controls
python -m unittest
cd ..
python dashboard\build.py
python dashboard\check.py
start dashboard\index.html
python build_report.py
~~~

Use Rate trials and Controls in the recorded dashboard. Select bench50 or a repeats folder and open a row to see CPU, heap, stack, rate and counters. Live monitoring remains separate. Bench runtime measurements require a completed finite run. Recompute metrics from existing logs with python bench.py results\bench50 --summarize inside v11. The report generator refreshes the archive and embeds this dated analysis. Review new results before editing the numerical conclusions. See [normal firmware restoration](FLASHING.md).
