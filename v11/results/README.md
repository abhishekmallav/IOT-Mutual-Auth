# ESP32 v1.1 bench results

[50 Hz hardware measurements and reproduction commands](../../BENCH.md) ? [Instrumented data](../../v11/results/bench50/metrics.csv)

**Follow-up.** The [current report](../../REPORT.md) adds the one-, two- and four-receipt comparisons, [final four-slot test](final-w4/runs.csv) and live radio recovery captures. The figures and firmware hashes below describe the earlier single-slot experiment. They do not describe the current build. See [flashing and negative tests](../../FLASHING.md).

16 December 2026 · [Repeat the experiment](../README.md) · [Initial controls](pilot/runs.csv) · [SDK default](rates01/runs.csv) · [Optimized](optimized/runs.csv)

One connected ESP32 master on COM5 and one ESP32-CAM sensor on COM6 exchanged synthetic records on channel 6. Each point is one scheduled 100-reading run. A delivered sample and a receipt matched by the sensor are distinct outcomes. The 100 Hz deadline for closing an outstanding sample is 10 ms. The freshness gate uses a separate 34 ms budget.

## Builds

| Main component | App bytes | Binary SHA-256 |
|---|---:|---|
| SDK default (-Og) | 833776 | `3509fb7e4caa4d400bab5c0f80653277cee08e0215042c0392f30f6961258edb` |
| Optimized (-O2) | 827712 | `3f0f43581f7bdd5b2cf10275d52f930574bcbee4a3366de0bdcf6430ddcf0d8a` |

The optimization applies only to the main component. The optimized build uses -fno-strict-aliasing for zcbor_common.c. The linked ESP-IDF radio and PSA libraries use the same settings in both builds.

## Scheduled readings

| Build | Hz | Sent | Master releases | Matched receipts | Mean RTT (ms) | p95 (ms) | Sensor active (s) | Renewals |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Default | 10 | 100 | 100 | 100 | 9.957 | 12.860 | 5.237 | 14 |
| Default | 50 | 100 | 100 | 100 | 9.619 | 12.605 | 5.234 | 2 |
| Default | 100 | 4 | 4 | 1 | — | — | 5.236 | 0 |
| Optimized | 10 | 100 | 100 | 100 | 9.137 | 12.085 | 3.068 | 14 |
| Optimized | 50 | 100 | 100 | 100 | 9.066 | 13.093 | 3.089 | 2 |
| Optimized repeat | 100 | 79 | 79 | 69 | — | — | 3.084 | 1 |

At 10 and 50 Hz all 400 scheduled readings across both builds passed the master age check and received a matched positive receipt. The largest computed upper bound at release was 18,703 µs. These are synthetic measurements with uncalibrated assumptions. The sample is too small to establish reliability or statistical significance.

At 100 Hz the sensor stopped after three consecutive missing receipts on both fully logged trials. The master received every submitted sample in those trials. That still leaves 96 and 21 unsent slots respectively. The optimized repeat recorded one master MAC failure. Matched-only latency would omit the timeouts, so the table suppresses those percentiles. The receipt budget and single outstanding sample rule are limiting factors worth testing separately. Do not interpret missing receipts as evidence of an authentication failure.

The [first optimized 100 Hz sensor capture](optimized/rate2.sensor.log) reports 99 submissions and 86 answers. Its master STATS line was missing, so that run is excluded from the paired table. The runner now retains partial UART lines across read timeouts. The [repeat capture](recheck/runs.csv) is a separate trial. The first default CSV parser zeroed both setup times for interrupted trials. The two affected fields per board were restored from the original SESSION and ACTIVE lines. The [consistency test](../test_results.py) compares each CSV row with its serial log.

## Controls

Both initial wrong-pin trials stopped before activation. A wrong master pin failed at EDHOC flight 2 and a wrong sensor pin at flight 3. No samples were sent. In the record control the sensor sent an altered tag before the valid sample and replayed the original packet after newer traffic. The master reported one invalid tag and one replay with ten valid releases. Omitting the initial CONFIRM triggered recovery with ten valid releases. A USB reset timeout interrupted the optimized control sequence before its loss trial, so the runner now retries pre-enrollment reset separately from radio traffic.

The [full optimized control repeat](controls/runs.csv) passed both wrong-pin checks, the altered-tag and replay checks and the confirmation-loss check. Neither negative enrollment case authorized traffic. This original experiment did not measure electrical energy, real sensor accuracy, long-term drift, multi-device contention or autonomous recovery.
