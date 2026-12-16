# ESP-NOW security baseline pilot

This historical comparison used 60-second codes. The later [10-second test](control-10s/master.log) recorded two rotations and no rejects in 150 checks. The [wrong-seed control](control-10s-wrong/master.log) recorded ten rejects. The current [configuration guide](../../FLASHING.md) explains how to select other periods. The original CSV and hashes are preserved.

[Trial CSV](security.csv) · [Reproduction commands](../README.md) · [First pass](security01/) · [Reverse pass](security02/)

The ESP32 master on COM5 and ESP32-CAM sensor on COM6 ran the same 807,728-byte ESP-IDF application. Both app writes verified. The binary SHA-256 was `6c4b34fd2f6aa66ce53a825c50f9630ce95c156c201bd51532ba9431dde80092`. Both boards returned to the serial menu.

Each cell contains two 100-request runs with a reboot before each run. The first pass ran plaintext, CCMP and OTP in ascending rate order within each mode. The second reversed both orders. Requests and echoes were 76 bytes, channel 6, power saving off, no application retries. All 1,800 slots produced unique requests and valid echoes. Neither board reported queue drops or MAC send failures.

| Mode | Rate (Hz) | Mean RTT by pass (µs) | p95 RTT by pass (µs) |
|---|---:|---:|---:|
| Plaintext | 10 | 5706 / 5762 | 8843 / 8898 |
| Plaintext | 50 | 5340 / 5521 | 8609 / 8687 |
| Plaintext | 100 | 5309 / 5667 | 7898 / 8935 |
| CCMP | 10 | 6249 / 6006 | 8993 / 8881 |
| CCMP | 50 | 6427 / 6133 | 9239 / 9008 |
| CCMP | 100 | 6241 / 6038 | 9155 / 9584 |
| Rotating code | 10 | 9403 / 8064 | 15526 / 11271 |
| Rotating code | 50 | 8391 / 8232 | 12633 / 11256 |
| Rotating code | 100 | 9102 / 8389 | 13442 / 11771 |

Across six equal runs per mode, mean RTT was 5.551 ms for plaintext, 6.182 ms for CCMP and 8.597 ms for OTP. Differences include radio variation, filtering and instrumentation. OTP recomputed HMAC for each generation and verification. The master spent 714 µs per OTP check on average and the sensor spent 709 µs. Sensor verification occurs after the RTT timestamp. Caching a code per minute would change this cost.

## Separate controls

- [Mismatched keys](negative01/) produced zero echoes for ten submissions in each mode. OTP explicitly rejected all ten requests. CCMP produced no master application delivery despite zero reported MAC send failures. The cause of individual losses is unobservable here. A dashboard should report confirmed OTP rejects separately from missing CCMP deliveries.
- [Aligned](rollover02/), [300 ms ahead](ahead01/) and [300 ms behind](behind01/) each delivered 50 of 50 across a minute change at 10 Hz. Each shifted run used the adjacent slot three times at the master and three times at the sensor. The aligned run used it zero times. These are injected offsets. Firmware self-tests separately checked both 500 ms boundaries and rejection one microsecond outside them. The initial rollover01 boot failed an inverted PSA assertion before radio setup and was excluded.
- [Wi-Fi UDP regression](udpcheck/) returned ten of ten echoes. The [earlier Wi-Fi comparison](README.md) used a different build.

CCMP is the preferred link baseline for the next experiment. The shared code is visible on air, does not bind the payload or sender and can be reused. Neither experiment demonstrates v1.1 mutual authentication or replay resistance. A single pair and two passes per rate cannot establish scalability, general false-rejection rates or energy cost.
