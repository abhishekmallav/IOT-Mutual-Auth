"""Paired ESP-IDF v1.1 bench. USB is the trusted provisioning channel."""
import argparse
import csv
from concurrent.futures import ThreadPoolExecutor
import pathlib
import re
import secrets
import time
import serial

FIELDS = ("ok authenticated admitted released late uncertain denied stale bad_tag replay "
          "malformed renewals retries misses submitted answers failed_tx verify_us "
          "max_age_us mean_us p95_us").split()


def read(port, marker, log, timeout=8, expect_reject=False):
    end = time.monotonic() + timeout
    lines = []
    pending = bytearray()
    while time.monotonic() < end:
        pending.extend(port.readline())
        if len(pending) > 4096:
            raise ValueError("Oversized UART line")
        if not pending.endswith(b"\n"):
            continue
        line = pending.decode(errors="replace").strip()
        pending.clear()
        if not line:
            continue
        if line.startswith("LAB,"):
            if ("REJECT_SENSOR_BUILD" in lines) != expect_reject:
                raise ValueError(f"{port.port}: expected " +
                                 ("the rejection sensor image" if expect_reject else "normal v1.1 firmware"))
            return line.split(",")[1:]
        if line.startswith(("BENCH,", "REJECT_SENSOR_BUILD", "SESSION,", "STATS,", "RADIO,", "ACTIVE,", "PROOF_FAIL,",
                            "COMPOSE_FAIL,", "HANDSHAKE_FAILED", "FAIL,", "DONE", "ARMED",
                            "Guru Meditation", "assert failed", "E (", "abort()")):
            print(line, file=log, flush=True)
            lines.append(line)
        if line.startswith(marker):
            return lines
    raise RuntimeError((port.port, marker, lines[-5:]))


def reset(port, log, expect_reject=False):
    for attempt in range(3):
        port.dtr = False
        port.rts = True
        time.sleep(.2)
        port.reset_input_buffer()
        port.rts = False
        try:
            mac, pk = read(port, "LAB,", log, expect_reject=expect_reject)
            break
        except RuntimeError:
            if attempt == 2:
                raise
            print("Retrying USB reset", file=log, flush=True)
    if not re.fullmatch("[0-9a-f]{12}", mac) or not re.fullmatch("[0-9a-f]{64}", pk):
        raise ValueError("Invalid device announcement")
    return mac, pk


def arm(port, role, peer, key, hz, count, test, log, window=1, sensor_id=1, peers=1, last=True):
    mac, pin = peer
    if test == ("bad_sensor" if role == "M" else "bad_master"):
        pin = secrets.token_hex(32)
    mode = {"tamper": 1, "loss": 2, "outage": 3, "early": 4, "streams": 5,
            "slow1": 6, "fast1": 7, "slow50": 8, "fast50": 9}.get(test, 0)
    port.write(f"{role} {mac} {pin} {hz} {count} {mode} {window} {sensor_id} {peers}\n".encode())
    read(port, "LINK_KEY", log)
    port.write((key + "\n").encode())
    read(port, "ARMED" if last else "NEXT", log)


def stats(lines):
    def values(prefix):
        for line in lines:
            if line.startswith(prefix + ","):
                return line.split(",")[1:]
        raise ValueError(f"Incomplete UART capture, missing {prefix}")
    row = dict(zip(FIELDS, map(int, values("STATS")), strict=True))
    row.update(zip(["overflow", "unknown", "mac_fail", "min_heap"], map(int, values("RADIO")), strict=True))
    row["session_us"] = row["active_us"] = 0
    if any(line.startswith("SESSION,") for line in lines):
        row["session_us"] = int(values("SESSION")[0])
    if any(line.startswith("ACTIVE,") for line in lines):
        row["active_us"] = int(values("ACTIVE")[0])
    return row


def trial(m, s, path, hz, count, test, writer, window):
    with (path.with_suffix(".master.log").open("x") as ml,
          path.with_suffix(".sensor.log").open("x") as sl,
          ThreadPoolExecutor(2) as pool):
        a = pool.submit(reset, m, ml)
        b = pool.submit(reset, s, sl, test == "reject_image")
        master, sensor = a.result(), b.result()
        if master[0] == sensor[0] or master[1] == sensor[1]:
            raise ValueError("Duplicate identity")
        key = secrets.token_hex(32)
        arm(m, "M", sensor, key, hz, count, test, ml, window)
        arm(s, "S", master, key, hz, count, test, sl, window)
        t = 32 + count/hz
        a = pool.submit(read, m, "DONE", ml, t)
        b = pool.submit(read, s, "DONE", sl, t)
        left, right = a.result(), b.result()
        x, y = stats(left), stats(right)
        for role, row in (("master", x), ("sensor", y)):
            writer.writerow([test, hz, count, role, *row.values(), window])
        print(test, hz, x["released"], y["answers"], y["mean_us"], x["renewals"], flush=True)
        if test.startswith("bad_") or test == "reject_image":
            target, number = (right, 2) if test == "bad_master" else (left, 3)
            if (x["ok"] or y["ok"] or x["admitted"] or x["released"] or y["submitted"] or
                    x["active_us"] or y["active_us"] or
                    not any(z.startswith(f"PROOF_FAIL,{number},") for z in target)):
                raise RuntimeError("Wrong-pin control failed")
            print(f"PASS: proof rejected at flight {number}, no telemetry", flush=True)
        elif test == "normal" and x["active_us"] and y["active_us"] and (not x["ok"] or not y["ok"]):
            print("Incomplete trial, retained in CSV", flush=True)
            return False
        elif not x["ok"] or not y["ok"] or not x["released"] or not y["answers"]:
            raise RuntimeError((left, right))
        elif test == "tamper" and (x["bad_tag"], x["replay"], x["released"]) != (1, 1, count):
            raise RuntimeError("Record controls failed")
        elif test == "loss" and (not x["retries"] + y["retries"] or x["released"] != count):
            raise RuntimeError("No confirmation retry")
        return True


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("output", type=pathlib.Path)
    p.add_argument("--master", default="COM5")
    p.add_argument("--sensor", default="COM6")
    p.add_argument("--rates", type=int, nargs="+", default=[10, 50, 100])
    p.add_argument("--count", type=int, default=100)
    tests = p.add_mutually_exclusive_group()
    tests.add_argument("--controls", action="store_true")
    tests.add_argument("--reject-image", action="store_true",
                       help="Expect the deliberately mismatched sensor build to fail flight 3")
    p.add_argument("--window", type=int, choices=[1,2,4], default=4,
                   help="Number of pending authenticated receipts allowed")
    args = p.parse_args()
    if not 1 <= args.count <= 1000 or not all(1 <= r <= 100 for r in args.rates):
        p.error("Invalid count or rate")
    args.output.mkdir(parents=True)
    with (serial.Serial(args.master, 115200, timeout=.1) as m,
          serial.Serial(args.sensor, 115200, timeout=.1) as s,
          (args.output/"runs.csv").open("x", newline="") as f):
        writer = csv.writer(f)
        writer.writerow(["test", "hz", "count", "role", *FIELDS,
                         "overflow", "unknown", "mac_fail", "min_heap", "session_us", "active_us", "window"])
        if args.reject_image:
            trial(m, s, args.output/"reject_image", 10, 10, "reject_image", writer, args.window)
            return
        complete = True
        for i, hz in enumerate(args.rates):
            complete &= trial(m, s, args.output/f"rate{i}", hz, args.count, "normal", writer, args.window)
            f.flush()
        if args.controls:
            for test in ["tamper", "loss", "bad_sensor", "bad_master"]:
                trial(m, s, args.output/test, 10, 10, test, writer, args.window)
                f.flush()
        if not complete:
            raise SystemExit(2)


if __name__ == "__main__":
    main()
