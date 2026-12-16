# ESP32 authenticated sensor telemetry

Can a master ESP32 verify who sent a sensor reading, detect a replay and decide whether the reading is still fresh enough to use? This research project implements those checks on two ESP32 boards and measures their cost.

[Hardware results](BENCH.md) · [Research report](REPORT.md) · [Flashing guide](FLASHING.md) · [Run tests](TESTING.md) · [AI handoff](AGENTS.md)

## Explore without hardware

Download or clone the project and open these HTML files locally in a browser. A repository hosting site may show the HTML source instead of the interactive page.

- [Complete offline report](ESP32-Project-Report.html) combines the literature survey, mathematics, protocol, results and a downloadable archive of source files and firmware snapshots.
- [Recorded dashboard](dashboard/index.html) lets you compare runs. Select **Rate trials → bench50** for the 50 Hz measurements or **Controls** for rejection and recovery tests.
- [Knowledge graph](knowledge/index.html) connects research questions to code and test evidence. Search for `process_sample` to follow a reading through the master. Agents can query [graph.json](knowledge/graph.json) using the [handoff guide](AGENTS.md).

## How the system works

1. A trusted PC enrolls the boards over USB. The same firmware can serve as master or sensor. Each board generates a signing identity at boot.
2. The peers authenticate each other using EDHOC over encrypted ESP-NOW. They derive session keys for protected records.
3. The master verifies each record, checks for replay and calculates an upper bound on the age of the reading. The lab allows release only within **34 ms**. The sensor can track up to four outstanding receipts.
4. Python tools collect serial counters and turn them into live views and saved experiments. The dashboard distinguishes readings released by the master from replies matched by the sensor.

The [baseline experiments](baseline/README.md) compare Wi-Fi UDP, ESP-NOW, link encryption and a shared rotating code. The 10-second code belongs to that comparison. Protocol v1.1 uses separate sensor identities and checks records after the radio driver delivers them.

## What the hardware showed

Three short [50 Hz trials](BENCH.md#throughput-cpu-and-memory) on one ESP32 master and one ESP32-CAM sensor released and matched **1,500 of 1,500** synthetic readings. Scheduled CPU utilization averaged 8.47% on the master and 9.24% on the sensor. The [renewal comparison](BENCH.md#synthetic-scaling-and-scheduling) reduced application bytes by 4.58% relative to earlier renewal.

Four synthetic source labels shared a single radio and session. Independent multi-sensor contention, electrical energy and recovery after actual supply loss remain open. The prototype cannot verify that a trusted sensor reported a physically accurate value.

## Build and run

The firmware uses native ESP-IDF, C, CMake and FreeRTOS. Reproduction on the lab PC used **ESP-IDF 6.1.1**, Python 3.12 with pyserial and a pinned libedhoc checkout with its submodules. Follow [dependency setup](compatibility/README.md#local-dependencies) first. Adjust the local SDK, tools and library paths in [activate.cmd](v11/activate.cmd) for your machine.

In Windows Command Prompt, from the repository root, build the normal dual-role firmware.

~~~bat
cd v11
call activate.cmd
idf.py -DV11_REJECT_SENSOR=OFF -DV11_OPTIMIZE=ON build
cd ..
~~~

Follow [the flash and enrollment instructions](FLASHING.md) before connecting the dashboard. Flashing replaces the application on each selected board. For CPU and memory measurements, use the [instrumented build and bench commands](BENCH.md#reproduce-in-windows-command-prompt).

With compatible firmware on both boards, replace the example ports with the actual master and sensor ports.

~~~bat
LIVE.cmd --master COM5 --sensors COM6 --hz 50 --window 4
~~~

Open [the live dashboard](http://127.0.0.1:8765/). Run [STOP-LIVE.cmd](STOP-LIVE.cmd) from a second terminal before using those serial ports for other tests. See [TESTING.md](TESTING.md) for finite trials, additional sensors and troubleshooting.

### Check the saved data without boards

Run these commands in the activated Python environment from the repository root. They read the recorded results without flashing or resetting either board.

~~~bat
python knowledge/graph.py --check
python dashboard/check.py
python dashboard/test_live.py
cd v11
python -m unittest
cd ..\baseline
python -m unittest
cd ..
~~~

## Project structure

| Location | Contents |
|---|---|
| [research/](research/) | [Literature review](research/review.md), [evidence matrix](research/evidence.md), theory and earlier designs |
| [research/v1.1/](research/v1.1/) | [Wire format and keys](research/v1.1/protocol.md), [state machines](research/v1.1/operations.md), [conformance plan](research/v1.1/conformance.md) and [formal checks](research/v1.1/verification/README.md) |
| [compatibility/](compatibility/) | [Cryptography probe](compatibility/main/probe.c) and [emulator results](compatibility/results.md) |
| [baseline/](baseline/) | [Comparison firmware](baseline/main/baseline.c), [paired runner](baseline/run_pair.py) and [baseline data](baseline/results/) |
| [v11/main/](v11/main/) | [Radio and enrollment](v11/main/radio.c), [authenticated protocol](v11/main/profile.c) and [shared definitions](v11/main/lab.h) |
| [v11/](v11/) | [Trial runner](v11/run.py), [instrumented runner](v11/bench.py), [results](v11/results/) and [50 Hz CSV](v11/results/bench50/metrics.csv) |
| [dashboard/](dashboard/) | [Live collector](dashboard/live.py), [recorded dashboard builder](dashboard/build.py) and [captures](dashboard/captures/) |
| [knowledge/](knowledge/) | [Graph builder and query tool](knowledge/graph.py), viewer and machine-readable relationships |
| [build_report.py](build_report.py) | Rebuilds the consolidated report with markdown-it-py and the four firmware builds or extracted image snapshots |

## Report reading guide

| Question | Where to look |
|---|---|
| How do the radio modes compare? | [Pilot measurements](REPORT.md#3-measurements) and [receipt-window follow-up](REPORT.md#live-dashboard-and-receipt-window-follow-up) |
| How are metrics and cryptographic overhead calculated? | [Metric formulas](REPORT.md#4-how-to-calculate-the-metrics) and [protocol arithmetic](REPORT.md#5-protocol-arithmetic) |
| What makes a reading too old? | [Freshness proof](REPORT.md#6-how-old-can-a-reading-be) and [injected clock errors](BENCH.md#injected-clock-rate-error) |
| How often should timing evidence be renewed? | [Renewal rule](REPORT.md#7-when-should-a-sensor-renew-its-timing-evidence) and [energy scheduling](REPORT.md#8-energy-scheduling-for-several-sensors) |
| What did the negative tests establish? | [Delivery and rejection rates](BENCH.md#delivery-false-acceptance-and-false-rejection) and [restart limitations](BENCH.md#restart-and-real-power-loss) |

Preserve the dated evidence by using a fresh output directory for each experiment. Serial hardware addresses in the committed baseline logs are masked. Before sharing new captures, review them for device identifiers and credentials.
