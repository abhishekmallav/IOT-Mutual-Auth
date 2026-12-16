"""Local, read-only live view of ESP32 hardware counters over trusted USB."""
import argparse
import csv
import io
import json
import secrets
import sys
import threading
import time
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import serial
from build import page

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "v11"))
from run import arm, reset

FIELDS = ("id epoch state authenticated admitted released value age_us bad_tag replay "
          "late uncertain renewals sent answers misses mean_us overflow malformed idle_ms failed_tx").split()
STATES = ["Waiting for keys", "Waiting for anchor", "Confirming", "Confirming", "Activating", "Active"]


class Monitor:
    def __init__(self, ports, hz, window, mode):
        self.lock = threading.Lock()
        self.start = time.monotonic()
        self.events = deque(maxlen=30)
        self.nodes = {i: {"id": i, "port": port, "history": deque(maxlen=120)}
                      for i, port in zip((1, 3), ports[1:])}
        self.info = dict(master=ports[0], hz=hz, window=window, mode=mode)
        self.errors = set()

    def update(self, role, expected, line):
        parts = line.split(",")
        if parts[0] not in ("LIVE", "JOIN", "RECOVER"):
            return
        try:
            values = list(map(int, parts[1:]))
            peer, epoch = values[:2]
        except ValueError:
            return
        if peer not in self.nodes or (expected and peer != expected):
            return
        t = time.monotonic()
        with self.lock:
            node = self.nodes[peer]
            if parts[0] != "LIVE":
                action = "Starting handshake" if parts[0] == "JOIN" else "Recovering"
                self.events.appendleft(f"{t-self.start:.1f} s · Sensor {peer} / {role} · {action} · attempt {epoch}")
                node[role] = {"phase": action, "epoch": epoch, "at": t}
                return
            if len(values) != len(FIELDS) or min(values)<0 or not 0 <= values[2] < len(STATES):
                return
            row = dict(zip(FIELDS, values))
            prev = node.get(role, {})
            if prev.get("epoch") == epoch and prev.get("released", 0) > row["released"]:
                return
            row.update(at=t, phase=STATES[row["state"]])
            node[role] = row
            if role == "master":
                if not node["history"] or node["history"][-1][3] != epoch:
                    node["history"].clear()
                node["history"].append([round(t-self.start, 2), row["released"], row["age_us"], epoch])
                if row["released"] and not prev.get("released"):
                    self.events.appendleft(f"{t-self.start:.1f} s · Sensor {peer} · first release in session {epoch}")

    def snapshot(self):
        with self.lock:
            t = time.monotonic()
            result = []
            for n in self.nodes.values():
                item = dict(n, history=list(n["history"]))
                for role in ("master", "sensor"):
                    record = dict(n.get(role, {}))
                    record["lag"] = round(t-record.pop("at", self.start), 2)
                    item[role] = record
                master = item["master"]
                last = master.get("idle_ms", 999999)/1000 + master["lag"]
                item["recent"] = bool(master.get("authenticated") and master.get("released")
                                      and item["sensor"].get("phase") != "Recovering"
                                      and last <= .5+3/self.info["hz"] and master["lag"] < 1
                                      and not self.errors.intersection({n["port"],self.info["master"]}))
                result.append(item)
            return dict(self.info, nodes=result, seconds=round(t-self.start, 2),
                        events=list(self.events), errors=sorted(self.errors))


def reader(port, monitor, expected, stop, writer, file, lock):
    role = "sensor" if expected else "master"
    pending = bytearray()
    try:
        while not stop.is_set():
            pending.extend(port.readline())
            if len(pending) > 4096:
                pending.clear()
            if not pending.endswith(b"\n"):
                continue
            line = pending.decode("ascii", errors="replace").strip()
            pending.clear()
            if line.startswith("LAB,"):
                raise OSError("Device reset requires trusted enrollment")
            if line.startswith(("LIVE,", "RECOVER,", "JOIN,")):
                monitor.update(role, expected, line)
                values = line.split(",")
                if all(x.isdecimal() for x in values[1:]):
                    if writer is None:
                        continue
                    with lock:
                        writer.writerow([round(time.monotonic()-monitor.start,3),role,*values])
                        file.flush()
    except (OSError, serial.SerialException):
        with monitor.lock:
            monitor.errors.add(port.port)


def service(monitor, port):
    html = (HERE/"live.html").read_bytes()
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_GET(self):
            if self.headers.get("Host") not in (f"localhost:{port}", f"127.0.0.1:{port}"):
                return self.send_error(403)
            if self.path == "/":
                content, kind = html, "text/html"
            elif self.path == "/archive":
                content, kind = page().encode(), "text/html"
            elif self.path == "/data":
                content, kind = json.dumps(monitor.snapshot()).encode(), "application/json"
            else:
                return self.send_error(404)
            self.send_response(200)
            self.send_header("Content-Type", kind+"; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options","nosniff")
            self.send_header("Content-Length", str(len(content)))
            self.end_headers()
            self.wfile.write(content)
    return ThreadingHTTPServer(("127.0.0.1", port), Handler)


def enroll(ports, hz, window, mode):
    log = io.StringIO()
    with ThreadPoolExecutor(len(ports)) as pool:
        ids = list(pool.map(lambda port: reset(port, log), ports))
    if any(len(set(col)) != len(ids) for col in zip(*ids)):
        raise ValueError("Duplicate board address or public key")
    pmk = secrets.token_hex(16)
    keys = [pmk+secrets.token_hex(16) for _ in ports[1:]]
    for i, key in enumerate(keys):
        arm(ports[0], "M", ids[i+1], key, hz, 0, mode, log, window, 1+2*i,
            len(keys), i==len(keys)-1)
    for i,key in enumerate(keys):
        if i:
            time.sleep(4)  # Stagger the initial signature work on the shared master.
        arm(ports[i+1], "S", ids[0], key, hz, 0, mode, log, window, 1+2*i)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--master", default="COM5")
    p.add_argument("--sensors", nargs="+", default=["COM6"])
    p.add_argument("--hz", type=int, default=10)
    p.add_argument("--window", type=int, choices=[1,2,4], default=4)
    p.add_argument("--port", type=int, default=8765)
    p.add_argument("--mode", choices=["normal","outage","tamper"], default="normal")
    p.add_argument("--duration", type=int, default=0, help="Stop after this many seconds, 0 for continuous")
    p.add_argument("--open", action="store_true", help="Open the local dashboard in the default browser")
    p.add_argument("--no-log", action="store_true", help="Keep live snapshots in memory only")
    args = p.parse_args()
    names = [args.master, *args.sensors]
    if (len(names)>3 or len(set(x.upper() for x in names))!=len(names)
            or not 1<=args.hz<=100 or args.duration<0):
        p.error("Use distinct ports for one master and one or two sensors, 1–100 Hz")
    monitor = Monitor(names,args.hz,args.window,args.mode)
    server = service(monitor,args.port)
    ports,threads = [],[]
    stop = threading.Event()
    lock = threading.Lock()
    dest = HERE/"captures"
    dest.mkdir(exist_ok=True)
    path = dest/time.strftime(f"%Y%m%d-%H%M%S-{args.mode}-{args.hz}Hz-w{args.window}.csv")
    signal = HERE / "stop.request"
    def stamp():
        return signal.stat().st_mtime_ns if signal.exists() else 0
    initial = stamp()
    with (io.StringIO() if args.no_log else path.open("x",newline="")) as file:
        try:
            for name in names:
                ports.append(serial.Serial(name,115200,timeout=.1))
            enroll(ports,args.hz,args.window,args.mode)
            writer = None if args.no_log else csv.writer(file)
            if writer:
                writer.writerow(["seconds","role","event",*FIELDS])
            for idx,port in enumerate(ports):
                thread = threading.Thread(target=reader,args=(port,monitor,[0,1,3][idx],stop,writer,file,lock),daemon=True)
                thread.start()
                threads.append(thread)
            print(f"Live dashboard http://127.0.0.1:{args.port}/  |  {path.name if writer else 'memory only'}",flush=True)
            if args.open:
                import webbrowser
                webbrowser.open(f"http://127.0.0.1:{args.port}/")
            server.timeout=.25
            end=time.monotonic()+args.duration
            while stamp()==initial and (not args.duration or time.monotonic()<end):
                server.handle_request()
        except KeyboardInterrupt:
            pass
        finally:
            stop.set()
            for t in threads:
                t.join(1)
            server.server_close()
            for port in ports:
                try:
                    port.dtr=False
                    port.rts=True
                    time.sleep(.15)
                    port.rts=False
                except OSError:
                    pass
                port.close()


if __name__=="__main__":
    main()
