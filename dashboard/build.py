"""Read only completed lab records. Serve one HTML page or save an offline copy."""
import argparse
import csv
import json
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
LABELS = {"now": "ESP-NOW", "udp": "Wi-Fi UDP", "otp": "Rotating code", "ccmp": "CCMP"}


def rows(path):
    with path.open(encoding="utf-8-sig", newline="") as src:
        return list(csv.DictReader(src))


def data():
    runs, notes = [], []
    for path in sorted((ROOT/"v11/results").glob("**/runs.csv")):
        folder = path.parent
        name = folder.relative_to(ROOT/"v11/results").as_posix()
        records = rows(path)
        extra = folder/"metrics.csv"
        if extra.exists():
            metrics = rows(extra)
            if len(metrics)==len(records) and all(
                all(new.get(k)==v for k,v in old.items()) for old,new in zip(records,metrics)
            ):
                records = metrics
            else:
                notes.append(f"{name} metrics do not match runs.csv. Showing original counters.")
        files = set()
        normal = 0
        for i in range(0, len(records)-1, 2):
            m, s = records[i:i+2]
            if not (m.get("role") == "master" and s.get("role") == "sensor"
                    and all(m[k] == s[k] for k in ("test", "hz", "count"))):
                notes.append(f"{name} has an unmatched pair at row {i+2}.")
                continue
            test = m["test"]
            if test == "normal":
                files.add(f"rate{normal}")
                normal += 1
            else:
                files.add(test)
            try:
                done = int(m["ok"]) and int(s["ok"])
                pin = test in ("bad_sensor", "bad_master", "reject_image")
                status = "Finished" if done else "Incomplete"
                if pin:
                    status = ("No session" if m["active_us"] == s["active_us"] == "0"
                              and m["released"] == s["submitted"] == "0" else "Review")
                runs.append(dict(group="Rate trials" if test == "normal" else "Controls",
                    name=name, test=test, hz=int(s["hz"]), planned=int(s["count"]),
                    sent=int(s["submitted"]), received=int(m["released"]), replies=int(s["answers"]),
                    status=status, m=m, s=s, source=path.relative_to(ROOT).as_posix()))
            except (ValueError, KeyError, TypeError):
                notes.append(f"{name} has an incomplete summary at row {i+2}.")
        if len(records) % 2:
            notes.append(f"{name} has an unpaired row.")
        for log in sorted(folder.glob("*.sensor.log")):
            stem = log.name.removesuffix(".sensor.log")
            if stem not in files:
                notes.append(f"{name}/{stem} has no paired summary. Excluded from comparisons.")
    base = ROOT/"baseline/results"
    for path in sorted(base.glob("*.csv")):
        for s in rows(path):
            if "transport" not in s:
                continue
            try:
                paired = bool(s["unique"])
                runs.append(dict(group="Baselines", name=path.stem,
                    test=LABELS.get(s["transport"], s["transport"]), hz=int(s["hz"]),
                    planned=int(s["planned"]), sent=int(s["submitted"]),
                    received=int(s["unique"]) if paired else None, replies=int(s["echoes"]),
                    status="Paired" if paired else "Missing master", m={}, s=s,
                    source=path.relative_to(ROOT).as_posix()))
            except (KeyError, TypeError, ValueError):
                notes.append(f"{path.name} has an incomplete row.")
    # Keep control runs separate from performance comparisons.
    for folder in sorted(base.iterdir()):
        if not (folder.name.startswith("control-") or
                folder.name in ("negative01", "rollover02", "ahead01", "behind01", "udpcheck")):
            continue
        if not all((folder/f"{role}.log").is_file() for role in ("master", "sensor")):
            continue
        def readlog(role):
            return [line.split(",") for line in (folder/f"{role}.log").read_text(
                encoding="utf-8", errors="replace").splitlines()]
        log = readlog("master")
        period = ""
        for line in readlog("sensor"):
            if line[0] == "OTP_PERIOD" and len(line)==2 and line[1].isdigit():
                period = line[1]
            if line[0] != "SENSOR" or len(line) != 21:
                continue
            mode = line[1]
            auth = [r for r in log if r[:2] == ["AUTH", mode] and len(r)==10]
            matches = [r for r in log if r[:3] == ["MASTER", mode, line[2]]]
            m = dict(zip("checks rejects adjacent rotations verify_us filtered malformed overflow".split(),
                         auth[-1][2:])) if auth else {}
            s = dict(zip("transport run hz bytes planned submitted missed send_errors echoes duplicates invalid queue_drops mac_fail mean_us p50_us p95_us p99_us max_us window_us min_heap".split(), line[1:]))
            if mode=="otp":
                s["otp_period_s"] = period
            period = ""
            runs.append(dict(group="Controls", name=folder.name, test=LABELS[mode], hz=int(line[3]),
                planned=int(line[5]), sent=int(line[6]), received=int(matches[-1][4]) if matches else None,
                replies=int(line[9]), m=m, s=s, status="No echo" if line[9]=="0" else "Paired",
                source=folder.relative_to(ROOT).as_posix()))
    if (base/"rollover01").exists():
        notes.append("rollover01 stopped at the original startup check before any transmission.")
    return runs, notes


def page():
    runs, notes = data()
    payload = json.dumps([runs, notes], ensure_ascii=True).replace("<", "\\u003c")
    return (HERE/"template.html").read_text(encoding="utf8").replace("__RESULTS__", payload)


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path != "/":
            return self.send_error(404)
        output = page().encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(output)))
        self.end_headers()
        self.wfile.write(output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--serve", action="store_true")
    args = parser.parse_args()
    (HERE/"index.html").write_text(page(), encoding="utf8")
    print("Saved dashboard/index.html")
    if args.serve:
        print("Open http://127.0.0.1:8765/ and refresh after each trial. Ctrl+C stops the server.")
        with ThreadingHTTPServer(("127.0.0.1", 8765), Handler) as server:
            try:
                server.serve_forever()
            except KeyboardInterrupt:
                pass
