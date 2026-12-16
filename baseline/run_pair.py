"""Run paired 76-byte trials on the two USB-connected lab boards."""
import argparse
import pathlib
import secrets
import time
from concurrent.futures import ThreadPoolExecutor
import serial


def read_until(port, marker, timeout, log):
    end = time.monotonic() + timeout
    lines = []
    while time.monotonic() < end:
        raw = port.readline()
        if not raw:
            continue
        line = raw.decode(errors="replace").strip()
        lines.append(line)
        print(line, file=log, flush=True)
        if line.startswith(("SENSOR,", "READY,", "ESP-NOW MAC", "LINK_DOWN", "BASELINE_SELFTEST")):
            print(port.port, line, flush=True)
        if marker and line.startswith(marker):
            return lines
    if marker:
        raise RuntimeError((port.port, marker, lines[-12:]))
    return lines


def reset(port, log):
    port.dtr = False
    port.rts = True
    time.sleep(.12)
    port.reset_input_buffer()
    port.rts = False
    lines = read_until(port, "Enter master", 6, log)
    if "BASELINE_SELFTEST_PASS" not in lines:
        raise RuntimeError("Self-test missing")
    return next(x.split()[-1] for x in lines if x.startswith("ESP-NOW MAC "))


def check_control(row, snapshots, rx, log, negative, boundary):
    mode = row[1]

    def stats(lines):
        records = [x.split(",") for x in lines if x.startswith(f"AUTH,{mode},")]
        if not records or len(records[-1]) != 10 or any(map(int, records[-1][7:])):
            raise RuntimeError("Missing AUTH telemetry or receive errors")
        return list(map(int, records[-1][2:6]))

    checked, rejected, _, rotations = stats(rx)
    replies, bad, _, sensor_rotations = stats(log)
    planned, sent, echoes = int(row[5]), int(row[6]), int(row[9])
    if negative:
        if (snapshots or echoes or sent != planned or any(map(int, row[10:14])) or
                (mode == "otp" and not checked == rejected == planned)):
            raise RuntimeError("Inconclusive or failed negative control")
    elif (rejected or bad or not snapshots or not echoes or
          (mode == "otp" and (checked < int(snapshots[-1].split(",")[4]) or replies < echoes))):
        raise RuntimeError("Positive control failed")
    if boundary and (not rotations or (not negative and not sensor_rotations)):
        raise RuntimeError("No rollover observed")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=pathlib.Path)
    parser.add_argument("--master", default="COM5")
    parser.add_argument("--sensor", default="COM6")
    parser.add_argument("--modes", choices=["udp", "now", "ccmp", "otp"], nargs="+", default=["now", "udp"])
    parser.add_argument("--rates", type=int, nargs="+", default=[10, 50, 100])
    parser.add_argument("--count", type=int, default=100)
    parser.add_argument("--negative", action="store_true", help="mismatch the LMK or OTP seed")
    parser.add_argument("--boundary", action="store_true", help="start OTP two seconds before rollover")
    parser.add_argument("--otp-period", type=int, default=10, help="OTP interval in seconds, 5 to 3600")
    parser.add_argument("--sensor-skew-ms", type=int, default=0, help="inject a sensor clock offset in an OTP trial")
    args = parser.parse_args()
    if not 5 <= args.otp_period <= 3600 or (args.otp_period != 10 and "otp" not in args.modes):
        parser.error("Use --otp-period 5..3600 with --modes otp")
    interval_ms = args.otp_period * 1000
    if args.sensor_skew_ms and (args.modes != ["otp"] or abs(args.sensor_skew_ms) > 60000):
        parser.error("Use --sensor-skew-ms with otp only and within +/-60000 ms")
    if args.negative and set(args.modes) - {"otp", "ccmp"}:
        parser.error("Negative controls require ccmp or otp")
    if args.boundary and (args.modes != ["otp"] or args.count / max(args.rates) < 4):
        parser.error("Use --boundary with otp only and at least four seconds per trial")
    if not 1 <= args.count <= 1000 or not all(1 <= hz <= 100 for hz in args.rates):
        parser.error("Invalid count or rate")
    args.output.mkdir(parents=True, exist_ok=False)
    with (serial.Serial(args.master,115200,timeout=.1) as m,
          serial.Serial(args.sensor,115200,timeout=.1) as s,
          (args.output/"master.log").open("w", encoding="utf8") as ml,
          (args.output/"sensor.log").open("w", encoding="utf8") as sl):
        try:
            for mode in args.modes:
                for hz in args.rates:
                    mac = reset(m, ml)
                    remote = reset(s, sl)
                    master, sensor = "master now", f"sensor now {mac}"
                    shift = 0
                    if mode == "udp":
                        password = secrets.token_hex(12)
                        master, sensor = f"master udp {password}", f"sensor udp {password}"
                    elif mode in ("ccmp", "otp"):
                        key = secrets.token_hex(32)
                        master = f"master {mode} {remote} 0 0 0 {key}"
                        sensor = f"sensor {mode} {mac}"
                        if args.negative:
                            key = key[:32] + secrets.token_hex(16)
                        if args.boundary:
                            shift = interval_ms - 2000 - (time.time_ns() // 1000000) % interval_ms
                    sensor += f" {hz} {args.count} 76"
                    if mode in ("ccmp", "otp"):
                        sensor += " " + key
                    def send(port, command):
                        if mode == "otp":
                            skew = args.sensor_skew_ms if port is s else 0
                            command += f" {time.time_ns() // 1000000 + shift + skew} {args.otp_period}"
                        port.write((command + "\n").encode())
                    send(m, master)
                    start = read_until(m, "READY,"+mode+",master", 8, ml)
                    if mode == "otp" and f"OTP_PERIOD,{args.otp_period}" not in start:
                        raise RuntimeError("Master did not confirm OTP period. Rebuild and flash both boards.")
                    send(s, sensor)
                    rx = []
                    with ThreadPoolExecutor(max_workers=1) as pool:
                        pending = pool.submit(read_until, s, "DONE,", 38+args.count/hz, sl)
                        while not pending.done():
                            rx.extend(read_until(m, None, .25, ml))
                        log = pending.result()
                    if mode == "otp" and f"OTP_PERIOD,{args.otp_period}" not in log:
                        raise RuntimeError("Sensor did not confirm OTP period. Rebuild and flash both boards.")
                    rx.extend(read_until(m, None, 1.3, ml))
                    if any("LINK_DOWN" in x for x in log):
                        raise RuntimeError("Interrupted sensor trial")
                    row = next(x.split(",") for x in log if x.startswith("SENSOR,"))
                    snapshots = [x for x in rx if x.startswith(f"MASTER,{mode},{row[2]},")]
                    print(snapshots[-1] if snapshots else "No matching master row", flush=True)
                    if mode in ("ccmp", "otp"):
                        check_control(row, snapshots, rx, log, args.negative, args.boundary)
        finally:
            reset(s, sl)
            reset(m, ml)


if __name__ == "__main__":
    main()
