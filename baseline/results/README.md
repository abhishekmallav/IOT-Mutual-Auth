# Two-board baseline measurements

These measurements describe the original radio pilot. See the [security comparison](security.md), [current report](../../REPORT.md) and [firmware guide](../../FLASHING.md) for subsequent builds and tests.

16 December 2026 · [Comparison CSV](comparison.csv) · [How to repeat](../README.md)

Both boards ran the 804,272-byte native ESP-IDF 6.1.1 image with SHA-256 `f8028e6162ea32ec1325de65b77c4b56b426a58f72b0c3cb60a6bdf59dfaed9b`. The bootloader, partition table and app writes verified on both devices. COM5 was the ESP32 master and COM6 was the ESP32-CAM sensor. The camera was unused. Both returned to the serial menu after testing.

Each cell combines two 100-request trials at 76 bytes per request and echo, channel 6, power saving disabled. The first pass ran ESP-NOW then UDP at 10, 50 and 100 Hz. The second reversed both orders. The master rebooted between transports. The sensor rebooted before each trial. No application retries. All 1,200 scheduled requests were submitted, received once and echoed successfully. No reported queue drops or missed slots.

| Rate | ESP-NOW mean RTT | UDP mean RTT | ESP-NOW P95 by pass | UDP P95 by pass |
|---|---:|---:|---:|---:|
| 10 Hz | 5.529 ms | 8.954 ms | 8.597 / 8.687 ms | 13.727 / 13.196 ms |
| 50 Hz | 5.400 ms | 8.675 ms | 8.797 / 8.521 ms | 14.150 / 13.807 ms |
| 100 Hz | 5.215 ms | 9.517 ms | 8.470 / 8.583 ms | 16.477 / 24.753 ms |

Equal-size run means give 5.381 ms for ESP-NOW and 9.048 ms for UDP across all rates. Maximum observed RTT was 11.593 ms and 38.047 ms respectively. Per-run means were truncated to integer microseconds on the sensor. Percentiles are separate per run. No pooled percentile or one-way latency can be recovered from these summaries.

These are exploratory measurements of plaintext ESP-NOW unicast and WPA2 Wi-Fi UDP through the master SoftAP. They cannot isolate cryptographic cost. Protocol v1.1 was not running. At 100 Hz a 10 ms interval is shorter than the UDP P95 in both runs. Requests can overlap, so successful delivery does not imply a reply within that interval. Physical spacing, ambient traffic, signal strength and power were not recorded. Two runs per condition do not establish reliability or statistical significance.

Raw serial logs for [first master](pilot01/master.log), [first sensor](pilot01/sensor.log), [second master](pilot02/master.log) and [second sensor](pilot02/sensor.log) include device identifiers. Redact identifiers before public release.
