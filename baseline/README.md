# ESP32 radio baselines

[Native application](main/baseline.c) · [Laptop UDP sensor](udp_sensor.py) · [CSV comparison](compare.py)

One classic ESP32 image supports both roles. The reference modes are plaintext ESP-NOW unicast and UDP over a WPA2-PSK SoftAP hosted by the master. Two additional ESP-NOW modes test native CCMP and the original rotating code separately. These are isolated lab measurements. None implements the v1.1 handshake or application replay protection. Use the same channel, distance, orientation, power source, payload and schedule in paired runs.

## Build and run

From Command Prompt in this directory use `call activate.cmd` and `idf.py build`. The local setup uses ESP-IDF v6.1.1 in D:\Espressif. On another computer use a normal activated ESP-IDF shell. The default build targets esp32 with 4 MB flash. The serial console is 115200 baud. Flashing replaces the current bootloader, partition table and application. Only on a board designated for this test, use `idf.py -p COM5 flash monitor`, substituting the actual port. Do not erase the whole device.

### Repeat the physical pilot

Flash the baseline build onto both boards first. See [the flashing guide](../FLASHING.md). Close other serial monitors and use Command Prompt in this directory. Choose a new output directory for each pass. [The runner](run_pair.py) uses pySerial from the activated SDK, resets both boards, reads both station addresses, generates a temporary WPA2 password for UDP, and leaves both boards at the menu after a successful run.

```bat
call activate.cmd
python run_pair.py results/repeat01 --master COM5 --sensor COM6
python run_pair.py results/repeat02 --master COM5 --sensor COM6 --modes udp now --rates 100 50 10
python compare.py results/repeat01/master.log results/repeat01/sensor.log results/repeat02/master.log results/repeat02/sensor.log > results/repeat.csv
```

Wait for BASELINE_SELFTEST_PASS, the station MAC and the prompt. Type one command and Enter. Characters are not echoed. Press reset to switch mode or rerun a sensor. Keep the master running. Wait at least two seconds and collect the last MASTER line before starting another run from that endpoint. Use a unique temporary 12–63 character ASCII password without whitespace in place of PASSWORD. Never use production credentials or connect the test network to plant equipment.

| Mode | Master command | Sensor command |
|---|---|---|
| ESP-NOW | `master now` | `sensor now 58:2a:bd:d9:71:b4 10 100 76` |
| Wi-Fi UDP | `master udp PASSWORD` | `sensor udp PASSWORD 10 100 76` |

These manual commands cover plain ESP-NOW and UDP. Use the paired runner for otp and ccmp. The MAC above belongs to the board identified on COM5. Substitute the master's printed station MAC if roles change. The final three arguments are rate (1–100 Hz), planned slots (1–1000) and total datagram length (24–250 bytes). Wait for the master's READY before starting sensors. Both use channel 6, power saving disabled, no application retries and up to eight simultaneous sensor endpoints. Master records hold eight runs, with inactive slots reusable after 60 seconds. Use one active lab AP with this SSID. A sensor connection timeout aborts the test. Discard interrupted runs marked LINK_DOWN.

**One-board UDP test.** Start the ESP32 in master UDP mode. Join IOT-Auth-LAB on the laptop, accepting the lack of internet access. Run `python udp_sensor.py --hz 10 --count 100 --size 76` in this directory. The client targets 192.168.4.1 port 49160. This is a laptop smoke test. The comparison script keeps it under pc_udp. A second compatible radio is needed for ESP-NOW and a second ESP32 for the matched comparison.

### ESP-NOW security experiments

[Measurements and limitations](results/security.md). Use the paired runner for these modes. It resets both boards before each trial, pins the remote station address at each end, and sends fresh temporary keys over the two trusted USB serial links. No keys are needed on the command line. Keep the lab physically isolated.

```bat
python run_pair.py results/passA --modes now ccmp otp
python run_pair.py results/passB --modes otp ccmp now --rates 100 50 10
python compare.py results/passA/master.log results/passA/sensor.log results/passB/master.log results/passB/sensor.log > results/security-repeat.csv
python run_pair.py results/negative --negative --modes ccmp otp --count 10 --rates 10
python run_pair.py results/rollover --boundary --modes otp --count 50 --rates 10
python run_pair.py results/ahead --boundary --modes otp --count 50 --rates 10 --sensor-skew-ms 300
python run_pair.py results/behind --boundary --modes otp --count 50 --rates 10 --sensor-skew-ms -300
```

- **ccmp** configures an encrypted ESP-NOW peer on each board with a 16-byte PMK and a 16-byte LMK. The negative control changes the sensor LMK. An absent application request cannot identify the specific radio drop reason.
- **otp** uses plaintext ESP-NOW and a 32-byte shared seed. Each side takes the floor of Unix seconds divided by the chosen period in seconds (default 10, archived pilot 60), encodes that counter as eight big-endian bytes and computes HMAC-SHA256. Dynamic truncation to 31 bits followed by reduction modulo one million gives the code. IT1Q and IT1E reserve the last four bytes for its big-endian integer, replacing four fill bytes in the fixed 76-byte test. The master checks the request and generates a code for the echo. The sensor checks the echo. The code covers only the counter. Anyone observing it can reuse it within the acceptance window. MAC pinning alone does not establish identity.
- **Timing** uses a separate host timestamp sent to each board at startup and the local monotonic timer thereafter. A receiver accepts the preceding slot within 500 ms after rollover and the next slot within 500 ms before rollover, inclusive. The boundary trial shifts both clocks by the same amount to start near second 8 of a 10-second interval. Serial and scheduler delays remain uncalibrated.

The current runner sends --otp-period to both boards. Use whole seconds from 5 through 3600. For example, run `python run_pair.py results/control-period30 --modes otp --otp-period 30 --boundary --rates 10 --count 50`. The time shift places the start about two seconds before the next change. Verify OTP_PERIOD,30 in both logs. Older fixed-period builds need to be updated before use with this runner. The 500 ms boundary guard does not change. Each trial gets a new pair seed.

Each AUTH row contains mode, OTP checks, OTP rejects, adjacent-slot accepts, observed slot changes, cumulative OTP verification microseconds, peer filter drops, malformed requests and receive queue overflows, in that order. Use the last row per board per boot. The CCMP driver does not populate the OTP counters. RTT ends at the sensor callback, before echo verification. It includes request construction, master processing and echo generation. Compare the OTP verification timer separately.

## Measurements

Capture each serial console as plain UTF-8, without timestamps or terminal prefixes. Include the final MASTER snapshot (allow two seconds after DONE). For a laptop run save its stdout as the sensor log. From Command Prompt run:

```bat
python compare.py master.log sensor.log > comparison.csv
python -m unittest -v
```

Records begin with START, READY, MASTER or SENSOR. The master prints cumulative rows once per second when a run changes. The sensor prints one final summary. For each transport and random run ID the last supplied master snapshot is used. Missing master data gives blank delivery and throughput fields. An incomplete master log may understate delivery even if it passes consistency checks. Keep original logs and discard trials with counter resets, reused IDs or missing final snapshots.

- **Delivery** is unique master requests divided by sensor submissions accepted by the local API. Echo success uses valid replies divided by submissions. Missed schedule slots and API errors remain separate. Neither MAC success nor an echo is proof of device identity.
- **Request throughput** counts unique request datagram bits per planned window, excluding replies, radio headers and link retries. The window is count/rate. The extra one-second reply drain is excluded. The master also emits first-to-last span and average time from receive callback or socket return to echo submission, including queue delays.
- **RTT** uses one local monotonic clock from before packet construction through the sensor receive callback or socket return. It includes any wait for the previous ESP-NOW send callback. Only the first matching echo within one second is counted. Percentiles use nearest rank. No one-way latency or synchronization claim. If there are no replies the raw firmware timing fields are zero and comparison fields are blank.
- Queue drops and ESP-NOW callback failures are device-wide snapshots. The master's invalid and no-slot counters are global too. Do not sum cumulative rows. The MAC counter is irrelevant on UDP. Minimum free heap is the lifetime low-water mark. Setup time includes network initialization and station association when applicable. The current probe does not measure CPU utilization, RF airtime or electrical energy.

Each request contains ASCII IB1Q (IT1Q for OTP), a nonzero 32-bit run ID, zero-based 32-bit slot, 32-bit planned count, 64-bit sensor timestamp in microseconds and a repeating low sequence byte as fill, with the OTP exception described above. Integers are big-endian. Echoes change Q to E. Master duplicate tracking uses a per-run bitmap. The timestamp is meaningful only to its originator.

## Original pilot validation on 16 December 2026

Built natively with ESP-IDF v6.1.1 for esp32. The app image was 804,272 bytes. QEMU passed the startup checks and reached the serial menu. The checks cover packet lengths, malformed input, duplicate counting, echo matching, stale replies and percentiles. Host tests verified dropped, duplicate and malformed replies on loopback, log joining, incomplete snapshot detection and missing data. The two ESP32-D0WD-V3 revision 3.1 boards on COM5 and COM6 passed flash verification. See the [physical measurements](results/README.md).
