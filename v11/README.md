# v1.1 two-board experiment

[50 Hz hardware measurements and reproduction commands](../BENCH.md) ? [Instrumented data](../v11/results/bench50/metrics.csv)

This ESP-IDF application implements the laboratory path of the [research profile](../research/v1.1/protocol.md). It runs one classic ESP32 master and one ESP32-CAM sensor. The sensor generates a dimensionless counter. The camera and plant interfaces are unused. [Results](results/README.md) · [Record processing](main/profile.c) · [Radio](main/radio.c) · [Bench runner](run.py)

## Live mode and receipt windows

Use [the dashboard guide](../TESTING.md) to run the collector. A zero count in the trusted USB command selects continuous operation. The link configuration contains the radio address, public pin, rate, count, fault mode, receipt window, sensor ID and master peer count. The master uses one Wi-Fi interface and two possible peer tasks. The TX semaphore is shared. Verification state and input queues are per pair. Sensor IDs are 1 and 3. The master ID is 2. Window width is bound through the lab revision byte of the exporter context. Both ends must have the same settings.

This is a lab extension to the one-outstanding-sample design. Authenticated matching uses the request sequence and a local ticket deadline. The sensor retires tickets in transmission order and counts consecutive timeouts there. An expired ticket cannot produce a matched reply. An independently valid combined challenge can still renew timing. The code never moves an old acquisition into a new token. Master authentication, ordered acquisition, replay and age checks apply independently to each sample.

In live mode three unanswered tickets, control exhaustion, about five seconds without authenticated progress after activation, or a session nearing its lifetime limit cause the affected task to destroy traffic keys and clear its state. The master waits for a new flight. The sensor delays 16.020–17.020 seconds with jitter, using a 30.040 second cooldown after repeated setup failures. Each attempt uses fresh ephemeral material. Session replacement is local, with no overlapping live context. The lab still needs USB reenrollment on power loss. The boot wrapping key is software-managed and provides no hardware isolation.

## Firmware choices

[Flashing and rejection commands](../FLASHING.md) cover both roles. The normal build is shared by both boards. The separate build-reject directory is for a sensor-only, finite negative control. It announces a different public key from the protected signer. Use --reject-image with that sensor. The normal master and all its checks are unchanged. A plain ESP-NOW run uses the separate baseline project on both boards.

## Reproduce

Use the [compatibility project's pinned SDK and libedhoc checkout](../compatibility/README.md). Run from this directory in Command Prompt. Close serial monitors first. Flash only the designated lab boards. The firmware replaces the current application. Use the baseline project's flash procedure to return to those earlier modes.

```bat
call activate.cmd
idf.py -DV11_REJECT_SENSOR=OFF -DV11_OPTIMIZE=ON build
idf.py -p COM5 -b 115200 flash
idf.py -p COM6 -b 115200 flash
python run.py results/new-pass --master COM5 --sensor COM6 --rates 10 50 100 --count 100 --controls
```

Set V11_OPTIMIZE to OFF at build time to use SDK default optimization for the main component. ON applies -O2 to that component including libedhoc, zcbor and Compact25519. Neither changes the SDK PSA build. Each invocation needs a new directory. Every trial reboots both devices. Exit code 2 indicates an incomplete normal trial after activation. Other nonzero results signal a runner, setup or control failure. Inspect individual logs and counts even if the script succeeds.

## Enrollment and boundaries

- Trust the physically connected USB devices and the host. After Wi-Fi starts, each device generates a fresh Ed25519 key in RAM. The host cross-pins the public keys and station addresses and supplies a fresh PMK and one independent LMK per pair over USB. Live sensors share that enrollment PMK. The link keys are separate from the per-pair signing pins, session keys and timing anchors. The serial log allowlist excludes the provisioning lines. The board wraps its generated signing key using a one-use random nonce and a volatile PSA key. The credential callback unwraps it only to import it for signing and wipes its buffer. Live mode keeps the wrapped identity across session recovery. Reset discards the enrollment. The software signing path and RAM copies require the LAB policy.
- The lab uses network 1, master 2, sensor IDs 1 and optionally 3, and a revision value matching the selected window. No persistent registry, revocation record, secure boot, rollback protection, sealed key provider or durable identity is claimed. Reboot is reenrollment. This experiment cannot detect an unauthorized device substituted at trusted enrollment.
- Native ESP-NOW CCMP unicast runs on channel 6 with power saving disabled. A bounded 16-frame queue separates radio callbacks from serialized protocol state. The application handshake uses libedhoc method 0, suite 4, four flights, pinned CCS credentials and the probe's credential adapter. The code uses a pinned internal libedhoc field for the responder connection ID. Directional keys and SID derive from labels 32768 through 32770 with the manifest hash and both connection IDs.
- ChaCha20-Poly1305 protects the 22-byte header and record body. Each direction has a sequence space and a 64-bit replay bitmap. Exact cached duplicates can prompt a retry. Only eligible authenticated records advance replay state. Activation requires READY, ANCHOR, CONFIRM, CONFIRMED and ACTIVATED or qualifying telemetry as barrier proof. No data is used for control.
- Finite test mode ends the trial on terminal failure. Live mode retries with a fresh handshake and the same pinned credentials. No full 90-second recovery calendar, concurrent live-session replacement, 24-hour rotation test, multi-peer scheduling, UDP mode, durable queue or physical driver guarantees. Persistent trust and recovery after a power cycle still require further work. A fixed trial timeout limits finite mode to minutes. This implementation has not been independently verified for EDHOC interoperability, canonical encodings, side channels or all conformance cases.

## Pilot timing and counters

Stream 1 uses a synthetic value, unit code 5, exponent 0, period floor(1,000,000 / Hz) µs and phase 0. The sensor starts scheduling 10 ms after activation. Master release means a second passing freshness check in the serialized in-memory sink. No deferred external consumer exists. The master tracks the latest authenticated acquisition even when too old. There is no credit calculation against a synchronized demand calendar.

The pilot assumes a 34 ms deadline, 100 µs each for acquisition lag, post-check lag and both interval uncertainties, symmetric 1000 ppm rate bounds and a combined planning allowance of 30 ms. These values exercise renewal and have not been calibrated. The single-stream planning horizon is 834,749 µs. At a receipt opportunity the master looks ahead one period plus 50 ms and can attach a future token. The sensor requests standalone renewal on forecast expiry. Retries preserve the first challenge mark. The actual integer age test runs independently. No energy optimization across peers is claimed.

The master reports admitted and released acquisitions. The sensor's admitted count is matching positive receipts. Its RTT starts before sample encryption and ends after receipt authentication. It includes both endpoints' record processing. The earlier [baseline RTT](../baseline/README.md) ended at the receive callback and used a 76-byte echo. A v1.1 sample is 76 bytes and the receipt is 43 or 59 bytes. Direct subtraction would confound message length, timing boundaries and processing. Only matched replies contribute to RTT. Missing replies can bias the reported mean downwards.

SESSION and ACTIVE report local elapsed microseconds. Sensor timing begins before EDHOC setup and master timing begins at first flight admission. Retries include handshake duplicates. The CSV combines counters from STATS and RADIO. Verification time includes record AEAD opens, including failures. Mean and p95 are sensor receipt times. Zero latency on a run without answers means no measurement. Control trials deliberately alter a tag and replay an older valid record, omit the first CONFIRM, or provision an incorrect peer pin. A failed proof is expected only in the two wrong-pin controls.
