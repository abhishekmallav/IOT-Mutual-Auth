# How to run the ESP32 tests and see the dashboard

[50 Hz hardware measurements and reproduction commands](BENCH.md) ? [Instrumented data](v11/results/bench50/metrics.csv)

[Read the research report](REPORT.md) | [Open the offline dashboard](dashboard/index.html) | [Firmware details](v11/README.md)

**Need the firmware or a deliberately untrusted sensor?** [Flashing and identity guide](FLASHING.md) covers the normal master and sensor, the separate rejection image, restoration and the baseline period setting. Ordinary roles use the same v1.1 image. STOP-LIVE.cmd releases the ports after the collector exits.

## Start the real-time dashboard

**Double-click [LIVE.cmd](LIVE.cmd)** with both boards connected and no serial monitor open. A console opens and then your browser opens [the live dashboard](http://127.0.0.1:8765/). Leave the console running. If the page already opens, do not start another collector. Press Ctrl+C in its console or double-click [STOP-LIVE.cmd](STOP-LIVE.cmd) before using the ports for another test. Closing the browser alone leaves the collector running.

- Select a sensor and watch releases per second or the most recent calculated age bound. The orange dashed reference is the configured rate or the 34 ms limit.
- **Pause view** freezes the displayed snapshot only. **Save snapshot** downloads JSON with both peers' counters and recent history. **Recorded trials** opens the separate CSV comparison.
- The sensor sends a synthetic counter. The master reports the last released value. Both endpoints emit current-session summaries about every 250 ms. These are sampled counters, not per-packet logs or camera frames. The browser polls the local collector four times a second.
- The recent count needs an authenticated session with a release, recent master activity within 0.5 s plus three sample periods, and a fresh USB report. A new handshake resets the counters. Check Session events for the recovery timeline.
- USB is the trusted enrollment channel. Check COM ports before launching. Starting the collector reboots the specified boards and enrolls their public keys for this run. A board power cycle or disconnected cable requires checking the ports and restarting the collector. Routine radio-session failures recover on device without trusting a new identity.
- The server listens on the local machine only. By default it writes a timestamped CSV in dashboard/captures. Use --no-log for long displays without a capture. LIVE records use the column header. JOIN contains device ID and local attempt number. RECOVER adds the planned wait in milliseconds. The snapshots stay separate from controlled trials.

### Change settings or add a second sensor

Run **one** of these commands at a time from Windows Command Prompt in the project root. Replace COM7 with your actual third port. Stop the current collector before switching. The standalone archive server uses the same default port.

~~~bat
LIVE.cmd --hz 10 --window 4
LIVE.cmd --hz 100 --window 4 --duration 30
LIVE.cmd --master COM5 --sensors COM6 COM7 --hz 10 --window 4
LIVE.cmd --mode tamper --duration 30
LIVE.cmd --mode outage --duration 40
~~~

The last two are controlled tests. Tamper sends a damaged copy and an older duplicate. Outage deliberately withholds receipts starting at sample 20 in the first session. Look for RECOVER, a new handshake and a new release. Normal mode does not inject these events.

For the third ESP32, flash the same current v11 image onto the new sensor using section 6 with its port. The master and first sensor also need this updated build. Connect all three over USB, verify their port assignments, then use the two-sensor command above. The master has ID 2 and sensors get IDs 1 and 3 by list position. Each sensor gets a distinct address pin, signing identity, link key, receive queue, session keys and replay state. The master staggers initial setup. The current maximum is two sensors. Host tests cover enrollment and separation. A second physical sensor has not yet been tested. Start at 10 Hz.

### Compare receipt strategies

From the v11 directory in an activated Command Prompt, with the collector stopped, run the following. Each output directory must be new. A window of 1 closes at the next scheduled slot. Windows of 2 and 4 allow replies to overlap until their corresponding slot deadline, capped at 250 ms. Each sample still has its own authenticated receipt.

~~~bat
python run.py results\compare1 --rates 100 --count 100 --window 1
python run.py results\compare2 --rates 100 --count 100 --window 2
python run.py results\compare4 --rates 100 --count 100 --window 4 --controls
cd ..
python dashboard\build.py
~~~

The new default is four slots. Trials are finite and deliberately stop on terminal loss for comparable measurements. Automatic re-establishment runs only in continuous live mode. For live host tests run `python dashboard\test_live.py` from the project root in the activated environment.

The shared-code baseline in section 7 defaults to **10 seconds**. Set --otp-period on the updated baseline runner to choose 5–3,600 seconds. Reflash both baseline boards once to enable the new option. The historical 60-second records are unchanged. This setting does not affect the authenticated protocol's challenge interval, freshness budget or cryptographic lifetime.

## 1. See the existing results immediately

Double-click **dashboard/index.html** in File Explorer. You can also open it from the project root in Windows Command Prompt.

~~~bat
cd /d D:\VS-Code\Platform-IO\IOT-Auth
start "" dashboard\index.html
~~~

No boards, Python packages, account or internet connection are needed to view the saved page. In VS Code use File Explorer or an external browser if clicking the link opens HTML source.

The original snapshot had 53 rows across three views. Later tests add more rows.

| Select | What to look for |
|---|---|
| Rate trials → dataset optimized → rate 50 | 100 sent, 100 released, 100 matched. Mean 9.066 ms. |
| Rate trials → dataset recheck → rate 100 | 79 sent, 79 released, 69 matched. The run stopped early. |
| Controls → dataset controls → Tag and replay | One bad tag, one replay, ten valid readings released. |
| Controls → dataset controls → Wrong sensor pin or Wrong master pin | No session and no telemetry. Check the corresponding log for PROOF_FAIL. |
| Controls → negative01, ahead01 or behind01 | Rotating-code rejects or neighboring-minute acceptance. A missing CCMP master row does not identify a specific rejection reason. |
| Baselines → comparison | Original plain ESP-NOW and Wi-Fi UDP data. |
| Baselines → security | Plain ESP-NOW, CCMP and rotating code on the subsequent build. |

Click a row. **Green** shows matched replies, **orange** shows submitted packets without a matched reply, and **striped gray** shows unsent slots. Each bar uses planned slots as its denominator. Wrong-pin controls deliberately do not send data. The detail panel shows the master and sensor separately. Expand **All recorded fields** for raw counters. Use **Export filtered CSV** to save the current tab and filters. Open **Capture gaps and excluded files** to review missing evidence.

The page displays completed records from disk. It does not poll the radio, count currently connected devices, issue commands or classify packet loss as an attack. The recorded setup had one master and one sensor. The dashboard can be used while the boards are unplugged.

## 2. Update the page after a test

Use Python 3.12 on this workstation. From the project root run the following commands after the runner has written the CSV.

~~~bat
python dashboard\build.py
python dashboard\check.py
start "" dashboard\index.html
~~~

If the page is already open, refresh it after rebuilding. The check compares the dashboard with the local records, including the original 100 Hz repeat. Keep the original result folders if you want to use that check.

**Optional local server.** In a separate Command Prompt at the project root run the following command.

~~~bat
python dashboard\build.py --serve
~~~

Visit [the local dashboard](http://127.0.0.1:8765/) and refresh after each completed trial. Each refresh reads the result files again. It serves only the generated page on this computer. Press Ctrl+C in that window to stop. Rerun the ordinary build command when you want to refresh the offline copy.

## 3. Run a short test on the two boards

The last verified flash put the optimized v1.1 application on both boards. If the firmware has not changed, skip flashing. Use **Command Prompt** for these examples. In a PowerShell terminal, enter `cmd.exe` first. The ESP-IDF activation file changes the current Command Prompt environment.

1. Connect both boards using USB data cables. Close ESP-IDF Monitor, Arduino Serial Monitor and any other program that owns either serial port.
2. Confirm COM5 is the ESP32 master with the CP210x adapter and COM6 is the ESP32-CAM sensor with the CH340 adapter. Port numbers can change. Replace the examples with the actual pair.
3. Use a new result directory for every command. The runner creates it. Do not pre-create it. Keep both boards powered throughout the test.

~~~bat
cd /d D:\VS-Code\Platform-IO\IOT-Auth\v11
call activate.cmd
python -m serial.tools.list_ports -v
python run.py results\demo01 --master COM5 --sensor COM6 --rates 10 --count 100
echo %ERRORLEVEL%
cd ..
python dashboard\build.py
start "" dashboard\index.html
~~~

Choose **Rate trials → demo01**. The runner resets both boards, exchanges new public identity pins over trusted USB and installs temporary link keys. It starts both roles and saves a summary. These are lab identities. Trust the physical USB connections. The script prints the trial type, Hz, releases, replies, mean µs and renewals. You do not need to type keys or open a serial monitor.

## 4. Repeat the main experiment and security controls

Open a new Command Prompt for the next block. Start with 10 and 50 Hz. These are the two rates where both saved builds completed the full schedule.

~~~bat
cd /d D:\VS-Code\Platform-IO\IOT-Auth\v11
call activate.cmd
python run.py results\study01 --master COM5 --sensor COM6 --rates 10 50 --count 100 --controls
echo %ERRORLEVEL%
python -m unittest -v
cd ..
python dashboard\build.py
~~~

The four extra controls run at 10 Hz with ten planned slots each. The tag/replay trial should record one of each reject. The confirmation-loss trial should recover. Incorrect peer pins should prevent the session. Look under **Controls → study01**. The main study rows appear under **Rate trials → study01**. A startup trial with good pins must also work for the negative cases to be meaningful.

**Optional 100 Hz stress test.** Use it to reproduce the limit. It is not required for the normal demonstration.

~~~bat
cd /d D:\VS-Code\Platform-IO\IOT-Auth\v11
call activate.cmd
python run.py results\stress01 --master COM5 --sensor COM6 --rates 100 --count 100
echo %ERRORLEVEL%
cd ..
python dashboard\build.py
~~~

The runner accepts 1–100 Hz and 1–1,000 slots. At 100 Hz, one slot lasts 10 ms. If three consecutive replies are missing the sensor stops and the master may remain awake until its timeout. Wait for the command to finish. Do not discard an incomplete result.

- Exit 0 means the runner finished without a failed check. Inspect the counters for actual delivery.
- Exit 2 after **Incomplete trial, retained in CSV** means an activated run ended early. Argument errors also use code 2 and show usage text.
- A traceback or missing summary means you should inspect the logs before drawing a conclusion. Run again in another folder. The finite trial runner retries a failed USB reset before enrollment and preserves a lost session as a failed trial.

## 5. Where the data lives

| File or field | Meaning |
|---|---|
| v11/results/study01/runs.csv | Two consecutive rows per trial, master followed by sensor. The dashboard combines each pair once. |
| rate0.master.log and rate0.sensor.log | First rate supplied on the command line. rate1 is the second rate. |
| tamper, loss, bad_sensor, bad_master logs | Control evidence, one file per role. Wrong-pin tests should show PROOF_FAIL on flight 3 for the wrong sensor or flight 2 for the wrong master. |
| session_us, active_us | Local elapsed time to key derivation and activation. Divide by 1,000 for ms. |
| authenticated, admitted, released | Unique authenticated records including control messages, accepted readings and final software releases. Sensor admitted counts positive replies. |
| late, uncertain, denied, stale | Age over limit, missing or inconsistent time evidence, stream not allowed, superseded acquisition. |
| bad_tag, replay, malformed, unknown | Integrity errors, replay rejects, invalid frames, filtered input. They do not establish intent. |
| submitted, answers, misses | Sensor submissions, matched receipts, and missed or unanswered work. Unsent = count − submitted. |
| renewals, retries, failed_tx, overflow, mac_fail | Timing renewals, repeated messages, local send failures, queue drops and MAC callback failures. |
| verify_us, max_age_us, min_heap | Total verification elapsed µs, maximum computed release bound in µs, and minimum free heap in bytes. |
| mean_us, p95_us | Matched round-trip times. Zero with no answer means unavailable. |
| baseline/results/*.csv | Comparison tables built from paired baseline logs. Each row is one trial. |

Never add the sensor's and master's counters together to count readings. The same reading often appears on both sides. Avoid exporting raw serial logs publicly without checking for board identifiers.

## 6. Build or restore v1.1 only when needed

Flashing replaces the application. Use the two designated lab boards only. The local activation script expects ESP-IDF at D:\Espressif\esp-idf-v6.1.1 and the pinned libedhoc checkout at D:\Espressif\libedhoc. See [dependency versions](compatibility/README.md). Close any serial monitors.

~~~bat
cd /d D:\VS-Code\Platform-IO\IOT-Auth\v11
call activate.cmd
idf.py -DV11_REJECT_SENSOR=OFF -DV11_OPTIMIZE=ON build
idf.py -p COM5 -b 115200 flash
idf.py -p COM6 -b 115200 flash
~~~

Verify the build succeeds and both writes report verified data. Stop if either fails. A prior COM5 write at 460800 baud was interrupted. The 115200 setting worked on both devices. To reproduce the default build use `idf.py -DV11_OPTIMIZE=OFF build` and flash both. Save each build to a clearly named result directory. The CSV does not automatically record compiler flags. Restore ON on both boards after the comparison.

## 7. Optional original baseline experiments

These require different firmware. Skip this section if you only want to see the recorded comparisons or keep v1.1 installed. Always switch both devices together. Use a new Command Prompt.

~~~bat
cd /d D:\VS-Code\Platform-IO\IOT-Auth\baseline
call activate.cmd
idf.py build
idf.py -p COM5 -b 115200 flash
idf.py -p COM6 -b 115200 flash
python run_pair.py results\baseA --master COM5 --sensor COM6 --modes now udp --rates 10 50 100 --count 100
python run_pair.py results\baseB --master COM5 --sensor COM6 --modes udp now --rates 100 50 10 --count 100
python compare.py results\baseA\master.log results\baseA\sensor.log results\baseB\master.log results\baseB\sensor.log > results\radio-repeat.csv
python run_pair.py results\secureA --modes now ccmp otp --rates 10 50 100
python run_pair.py results\secureB --modes otp ccmp now --rates 100 50 10
python compare.py results\secureA\master.log results\secureA\sensor.log results\secureB\master.log results\secureB\sensor.log > results\secure-repeat.csv
python -m unittest -v
cd ..
python dashboard\build.py
~~~

The baseline runner defaults to COM5 and COM6. Add explicit port options to every command if needed. Use fresh CSV filenames so redirection does not replace an older comparison. In the dashboard select **Baselines → radio-repeat** or **secure-repeat**. The current baseline binary has the extra security modes, so it may differ from the original radio-only pilot.

To run the plain, unauthenticated baseline alone use `python run_pair.py results\plain01 --modes now --rates 10 --count 100` with both boards on baseline. To test the v1.1 master refusing a sensor, follow [section D of the flashing guide](FLASHING.md) instead.

For separate clock and incorrect-key tests, keep the baseline firmware installed. Use one rate per control folder and start each new folder name with **control-** so the dashboard can identify the logs.

~~~bat
cd /d D:\VS-Code\Platform-IO\IOT-Auth\baseline
call activate.cmd
python run_pair.py results\control-wrong01 --negative --modes ccmp otp --count 10 --rates 10
python run_pair.py results\control-aligned01 --otp-period 10 --boundary --modes otp --count 50 --rates 10
python run_pair.py results\control-ahead01 --boundary --modes otp --count 50 --rates 10 --sensor-skew-ms 300
python run_pair.py results\control-behind01 --boundary --modes otp --count 50 --rates 10 --sensor-skew-ms -300
cd ..
python dashboard\build.py
~~~

For another interval, substitute e.g. --otp-period 30 in the aligned example and choose a new control folder. The boundary trial starts two seconds before the next change. Verify OTP_PERIOD,30 in both logs. Select **Controls** and the relevant folder. A missing master row is shown as unavailable. For a wrong rotating-code seed inspect the explicit rejection count. Do not mix negative controls into the latency comparison. Restore v1.1 with section 6 before using run.py again.

## 8. Recheck the research without boards

The dashboard build and consistency check in section 2 use only Python's standard library. For the saved UART checks and loopback tests use the activated ESP-IDF Python environment.

~~~bat
cd /d D:\VS-Code\Platform-IO\IOT-Auth\v11
call activate.cmd
python -m unittest -v
cd ..\baseline
python -m unittest -v
~~~

For the separate [emulated crypto probe](compatibility/README.md), use a new Command Prompt, enter the compatibility directory, run `call activate.cmd`, then `idf.py build` and `idf.py qemu`. Its public test credentials must stay in the emulator.

For the [formal models](research/v1.1/verification/README.md), use a Command Prompt with Z3 available. The original run used Z3 5.5.0. From the project root run the following interactive Command Prompt command.

~~~bat
cd research\v1.1\verification
for %F in (*.smt2) do (echo %F & z3 -T:30 "%F")
~~~

Compare each sequence with the verification record. Some SAT answers are expected examples of deliberately weakened rules. The original record has 29 expected answers in eight files. These checks are independent of the hardware measurements.

## Troubleshooting

- **Port busy or no LAB announcement.** Close other terminals using the port, confirm the USB cable and board assignments, then check that both boards have v1.1. The baseline image prints a different menu.
- **Existing directory.** Pick a new suffix. The runners protect prior captures from replacement.
- **No new row.** Wait for the paired CSV rows. Rebuild the offline page or refresh the local server. Check both filters. Baseline performance runs also need compare.py.
- **No live device count in the archive or energy reading.** Use LIVE.cmd for current activity. Electrical energy requires a separate meter.
- **Different results.** Keep the two boards in the same positions. Record power source, firmware build, channel, interference and trial order. Keep failures and repeat using new directories.
