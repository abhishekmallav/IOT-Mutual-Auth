# ESP32 firmware, roles and rejection tests

[50 Hz hardware measurements and reproduction commands](BENCH.md) ? [Instrumented data](v11/results/bench50/metrics.csv)

Use **Windows Command Prompt** on the lab PC. In a PowerShell tab enter `cmd.exe` first. The examples use COM5 for the ESP32 master and COM6 for the ESP32-CAM sensor. Check the ports on your computer. Use a fresh results directory name every time.

[Full test guide](TESTING.md) · [Report](REPORT.md) · [Live dashboard](http://127.0.0.1:8765/)

## Which file goes on which board?

| What you want | COM5 master | COM6 sensor |
|---|---|---|
| Normal authenticated lab, including live monitoring | v11/build/iot_v11.bin | Same image |
| Wrong-identity test using the runner | Normal v1.1 | Normal v1.1 |
| Deliberately mismatched sensor firmware | Normal v1.1 | v11/build-reject/iot_v11.bin |
| Plain ESP-NOW or rotating-code experiments | baseline/build/iot_baseline.bin | Same baseline image |

The two v1.1 files have the same filename but live in **different build directories**. Keep the rejection build off the master. Use the project flash commands below to write the correct bootloader, partition table and app. The app alone is not a complete flash image. No whole-chip erase is needed.

- [Radio and USB setup](v11/main/radio.c) generates the board identity, sets up ESP-NOW and receives the role. [Protocol code](v11/main/profile.c) implements authentication, timing and receipts.
- [Live collector](dashboard/live.py) and [finite runner](v11/run.py) send M or S after reset. Flashing does not assign a role. Both boards wait for USB enrollment on each boot. The camera is unused.
- [Baseline firmware](baseline/main/baseline.c) uses a different serial menu and packet format. Mixing one baseline board with one v1.1 board will not produce a valid identity rejection test.

## A. Stop the collector and check ports

Close any serial monitors. Stop the collector with Ctrl+C or the following script. Wait for its ports to close. Do this again whenever switching from live mode to flashing or finite tests.

~~~bat
cd /d D:\VS-Code\Platform-IO\IOT-Auth
call STOP-LIVE.cmd
cd v11
call activate.cmd
python -m serial.tools.list_ports -v
~~~

Only flash the intended test devices. The former COM5 adapter was CP210x and COM6 was CH340. If the numbers changed, replace the ports in all commands below. The local environment uses ESP-IDF 6.1.1 and the [pinned libedhoc checkout](compatibility/README.md).

## B. Flash normal firmware and assign roles

From the activated v11 directory, build once. Flash COM5, then COM6. Stop if any command fails. Look for verified writes on each board.

~~~bat
idf.py -DV11_REJECT_SENSOR=OFF -DV11_OPTIMIZE=ON build
idf.py -p COM5 -b 115200 flash
idf.py -p COM6 -b 115200 flash
~~~

If a board already has the normal firmware, skip its flash command. A third classic ESP32 uses the same normal build. For example, substitute COM7 on the last flash line.

**Choose one way to start the boards.** For live monitoring, go to the project root. The first command below changes directories. The second runs until you stop it.

~~~bat
cd ..
LIVE.cmd --master COM5 --sensors COM6 --hz 10 --window 4
~~~

For two sensors, stop the previous collector, then run `LIVE.cmd --master COM5 --sensors COM6 COM7 --hz 10 --window 4`. All boards require a trusted USB connection. Only the one-sensor radio setup has been physically verified.

## C. Test failed authentication without changing firmware

Recommended first. Run with normal v1.1 on both devices and no collector. The runner first proves that a good pair can communicate. Then it checks an altered tag, an older duplicate, a lost confirmation and both wrong public keys.

~~~bat
cd /d D:\VS-Code\Platform-IO\IOT-Auth\v11
call activate.cmd
python run.py results\identity01 --master COM5 --sensor COM6 --rates 10 --count 10 --controls
type results\identity01\bad_sensor.master.log
type results\identity01\bad_master.sensor.log
~~~

The master should report `PROOF_FAIL,3,` for the incorrect sensor identity. The sensor should report `PROOF_FAIL,2,` for the incorrect master identity. Check for no activation, no sensor submissions and no master releases. A timeout alone does not prove rejection. The key mismatch is introduced by the test runner at USB enrollment. The normal master still performs every identity check.

## D. Flash a deliberately untrusted sensor

Use this test if you want the **sensor image itself** to cause rejection. Leave the normal master on COM5. The following block builds a separate image, flashes COM6 only, and runs a dedicated finite test. Do not launch LIVE.cmd with that image.

~~~bat
cd /d D:\VS-Code\Platform-IO\IOT-Auth\v11
call activate.cmd
idf.py -B build-reject -DV11_REJECT_SENSOR=ON -DV11_OPTIMIZE=ON build
idf.py -B build-reject -DV11_REJECT_SENSOR=ON -p COM6 -b 115200 flash
python run.py results\reject01 --master COM5 --sensor COM6 --reject-image
type results\reject01\reject_image.master.log
type results\reject01\reject_image.sensor.log
~~~

The test board announces a different public key from the one matching its signer. The host pins the announced key as usual. The normal master should reject the actual proof on flight 3. The runner requires the fixture's boot marker and verifies rejection. It does not inject a second pin mismatch in this test. Expected outcome is `PASS: proof rejected at flight 3, no telemetry`. A new board that is simply enrolled with its genuine matching public key would become a trusted lab peer.

**Restore the sensor** before using the ordinary test runner or dashboard. These commands omit -B so they use the normal directory.

~~~bat
idf.py -DV11_REJECT_SENSOR=OFF -DV11_OPTIMIZE=ON build
idf.py -p COM6 -b 115200 flash
python run.py results\restored01 --master COM5 --sensor COM6 --rates 10 --count 10
cd ..
python dashboard\build.py
start "" dashboard\index.html
~~~

In the archive choose Controls → reject01 and Rate trials → restored01. If either port is busy, close the monitor or collector before retrying. If the test reports an unexpected image, verify you flashed the intended directory and port.

## E. Send genuinely unauthenticated packets in an isolated lab

To measure a pair that skips application authentication entirely, change **both boards** to the baseline. The following also prepares them for section F.

~~~bat
cd /d D:\VS-Code\Platform-IO\IOT-Auth\baseline
call activate.cmd
idf.py build
idf.py -p COM5 -b 115200 flash
idf.py -p COM6 -b 115200 flash
python run_pair.py results\plain01 --master COM5 --sensor COM6 --modes now --rates 10 --count 100
python compare.py results\plain01\master.log results\plain01\sensor.log > results\plain01.csv
~~~

This plaintext echo trial has no proof of device identity. It is a performance baseline. Use C or D to measure rejection by the authenticated master.

## F. Set the rotating-code interval

With the updated baseline on **both** boards, choose the period at runtime. In the activated baseline directory run one or more of these examples.

~~~bat
python run_pair.py results\control-code10 --modes otp --otp-period 10 --boundary --rates 10 --count 50
python run_pair.py results\control-code30 --modes otp --otp-period 30 --boundary --rates 10 --count 50
python run_pair.py results\control-wrong10 --modes otp --otp-period 10 --negative --rates 10 --count 10
findstr /B "OTP_PERIOD, AUTH," results\control-code30\master.log
cd ..
python dashboard\build.py
start "" dashboard\index.html
~~~

The supported range is 5–3,600 whole seconds, default 10. The command sends the same setting to both endpoints. Their logs must both confirm OTP_PERIOD. Older fixed-period baseline firmware needs one reflash. The boundary flag shifts both test clocks to two seconds before a change. It does not shorten the configured interval. Keep one rate per control folder with a control- prefix for the dashboard. To reproduce the original one-minute experiment, use --otp-period 60. Restore normal firmware on **both** boards with sections A and B when finished.

## Which secrets and timers belong to which device?

| Item | Scope and behavior |
|---|---|
| v1.1 signing identity | Every board generates a separate Ed25519 key pair at boot. The master pins each sensor public key and station address separately. The host transfers public keys over trusted USB. No fleet-wide OTP seed is used for identity. |
| ESP-NOW link | The live collector generates one 16-byte PMK for the enrollment and a different 16-byte LMK per master–sensor pair. This common PMK is not a rotating-code seed. |
| Session keys | Each pair performs a separate EDHOC exchange. Keys differ by session and direction. The master tracks session ID, counters, 64-bit replay window and timing evidence per sensor. |
| Timing anchor | The master generates a random nonzero 16-byte token for a particular pair and session. Multiple readings can use it. Renewal replaces it. The token is not the message authentication tag. |
| Per-record protection | Each protected message has its own 16-byte authentication tag covering its header and encrypted body. A retransmission uses the same protected bytes. |
| OTP baseline only | A fresh random 32-byte seed is sent to the two endpoints for each trial. They compute the same six-digit number for a given time slot. With one seed shared fleet-wide, every holder could generate the same code. The lab runner tests one pair and does not implement that fleet. |

**The live protocol has no fixed six-digit timer.** Its current forecast horizon is 834,749 µs. Actual renewal can occur earlier because the master looks ahead by one sampling period plus 50 ms. Its 34 ms reading-age limit is independent. The planning constants and plan() function live in [profile.c](v11/main/profile.c). There is no live --otp-period flag. Changing the safety budget to force a ten-second renewal would change the experiment. Use the OTP baseline when a fixed code period is the test subject.

At 10 Hz the sensor attempts one reading every 100 ms. The live dashboard refreshes about every 250 ms. Neither value sets the duration of an authentication code. Session recovery within a boot retains the enrolled signing identity and creates fresh session keys. A power cycle requires trusted enrollment again.
