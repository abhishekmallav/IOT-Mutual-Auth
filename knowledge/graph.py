"""Offline ESP32 knowledge map. Python 3.10+, no third-party packages."""
import argparse
import ast
import hashlib
import json
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
NODES = {}
EDGES = []
HASHES = {}


def node(key, title, kind, note, sources=""):
    assert key not in NODES
    refs = []
    for source in sources.split():
        name, _, symbol = source.partition("#")
        blob = (ROOT / name).read_bytes()
        HASHES[name] = hashlib.sha256(blob).hexdigest()
        ref = {"path": name}
        if symbol:
            text = blob.decode("utf-8-sig")
            if name.endswith(".py"):
                line = next(n.lineno for n in ast.parse(text).body
                            if isinstance(n, (ast.FunctionDef, ast.ClassDef)) and n.name == symbol)
            else:
                line = next(i for i, s in enumerate(text.splitlines(), 1)
                            if re.match(r"^[\w *]+\b" + re.escape(symbol) + r"\(", s)
                            and not s.startswith(" "))
            ref.update(symbol=symbol, line=line)
        refs.append(ref)
    NODES[key] = dict(id=key, title=title, kind=kind, note=note, sources=refs)


def links(key, **relations):
    for relation, targets in relations.items():
        for target in targets.split():
            assert key in NODES and target in NODES
            EDGES.append(dict(source=key, relation=relation, target=target))


def build():
    node("start", "ESP32 telemetry", "Overview",
         "Can the master authenticate a sensor and release a reading before it gets too old? Start with the design, then follow the firmware to the measurements.",
         "REPORT.md TESTING.md AGENTS.md")
    node("survey", "Literature survey", "Research",
         "Six direct ESP-NOW studies and nine adjacent studies. The bounded search supports a research question, not a priority claim.",
         "research/review.md research/evidence.md research/search-log.md")
    node("design", "Protocol v1.1", "Research",
         "The design specifies mutual authentication, protected datagrams and time evidence. The lab implements a subset. Older v1 documents are historical.",
         "research/v1.1/protocol.md research/v1.1/operations.md research/v1.1/conformance.md")
    node("model", "Formal checks", "Research",
         "Eight abstract models. The saved verification record reports 29 expected query results. Scope excludes a full proof of concurrent firmware.",
         "research/v1.1/verification/README.md " + " ".join(
             p.relative_to(ROOT).as_posix() for p in sorted((ROOT/"research/v1.1/verification").glob("*.smt2"))))
    node("theory", "Freshness proof", "Research",
         "Relate sensor elapsed time to the master's challenge interval using conservative clock bounds. Check assumptions before interpreting a release.",
         "research/foundation.md research/validation.md REPORT.md")
    node("crypto", "Suite 4 probe", "Evidence",
         "The compatibility probe used both peers in QEMU. Its trace is emulator evidence.",
         "compatibility/README.md compatibility/main/probe.c compatibility/results.md")
    node("baseline", "Transport controls", "Firmware",
         "Compare Wi-Fi UDP and ESP-NOW. The rotating-code experiment uses a common trial seed and defaults to ten seconds. It cannot authenticate individual payloads.",
         "baseline/main/baseline.c baseline/run_pair.py#main baseline/results/comparison.csv baseline/results/security.csv")
    node("flash", "Flash and enroll", "Tools",
         "The normal image accepts either role. Trusted USB enrollment assigns identities after boot. Verify ports before running hardware commands.",
         "FLASHING.md v11/README.md v11/run.py#reset v11/run.py#arm")
    node("radio", "ESP-NOW radio", "Firmware",
         "Initialize the channel, enroll peer keys, route frames to queues and start the protocol. Authentication decisions happen after driver delivery.",
         "v11/main/radio.c#app_main v11/main/lab.h v11/main/CMakeLists.txt")
    profile = "v11/main/profile.c#"
    def fw(key, title, text, names):
        node(key, title, "Firmware", text, " ".join(profile+x for x in names.split()))
    fw("session", "Mutual handshake", "EDHOC verifies peer credentials and derives session keys. Each sensor has its own identity.", "profile attempt_session credentials handshake derive")
    fw("sensor", "Sensor loop", "Send signed-session telemetry and track up to four pending authenticated receipts. A matched receipt can carry a refusal.", "sensor_loop seal send_frame")
    fw("master", "Master loop", "Authenticate the incoming record and evaluate the sample before releasing it. Count releases separately from replies.", "master_loop process_sample")
    fw("replay", "Record verification", "Check framing, session and ChaCha20-Poly1305 tag before the replay window check. A damaged tag cannot advance the window.", "open_record fresh commit")
    fw("age", "34 ms release gate", "Check the timing token and sample sequence, then compute the upper age bound again at release. The receipt deadline is separate.", "process_sample age")
    fw("renew", "Anchor renewal", "Plan the challenge horizon. The default lab horizon is 834.749 ms. The bench also supports 400 ms for comparison.", "plan challenge")
    node("runner", "Hardware runner", "Tools",
         "Finite trials reset and provision both boards. The bench variant records additional timing and resource counters.",
         "v11/run.py#trial v11/bench.py#run_pair v11/bench.py#metrics v11/bench.defaults "+profile+"snapshot")
    node("live", "Live dashboard", "Tools",
         "LIVE.cmd starts USB collection and a local browser service. Ports must be free. The live page shows recent activity. Bench CPU results require completed runs.",
         "LIVE.cmd STOP-LIVE.cmd dashboard/live.py#enroll dashboard/live.py#reader dashboard/live.py#Monitor dashboard/live.html")
    node("archive", "Recorded dashboard", "Tools",
         "Build an offline view of archived trials. Choose bench50 to inspect the instrumented measurements.",
         "dashboard/index.html dashboard/build.py#data dashboard/template.html dashboard/check.py")
    node("tests", "Host checks", "Tools",
         "Verify paired UART summaries, dashboard consistency, enrollment behavior and comparison logic without flashing hardware.",
         "v11/test_results.py dashboard/test_live.py dashboard/check.py baseline/test_run_pair.py baseline/test_udp_sensor.py baseline/test_compare.py")
    node("bench", "50 Hz results", "Evidence",
         "Three short normal runs released and matched 1,500/1,500. Mean scheduled CPU was 8.47% master and 9.24% sensor. Minimum free heap was 174,404 and 174,460 bytes.",
         "BENCH.md v11/results/bench50/metrics.csv v11/results/repeats/normal/metrics.csv v11/results/bench50/image.log")
    node("clock", "Clock drift trials", "Evidence",
         "Signed elapsed-time scaling at ±1,000 ppm passed 200/200 per direction. At -50,000 ppm 117/200 released, at +50,000 ppm 183/200. Oscillators were not calibrated.",
         "BENCH.md v11/results/bench50/metrics.csv")
    node("negative", "Rejection controls", "Evidence",
         "Eleven altered tags and eleven duplicates were rejected. No rejections in 1,500 normal readings. Small controlled samples cannot establish field error rates.",
         "BENCH.md v11/results/bench50/tamper.master.log "+" ".join(f"v11/results/repeats/control{i}/runs.csv" for i in range(10)))
    node("window", "100 Hz window", "Evidence",
         "Two and four outstanding replies completed short trials. The longer capture recorded six sensor misses. The lab default is four.",
         "REPORT.md v11/results/final-w4/runs.csv dashboard/captures/20261216-044723-normal-100Hz-w4.csv")
    node("reset", "Session recovery", "Evidence",
         "Live mode can recover from withheld replies in the same boot. Paired RTS reset required host reenrollment and delivered 100/100. Supply removal remains open.",
         "BENCH.md v11/bench.py#interrupt_pair v11/results/bench50/interruption.log v11/results/bench50/restart.master.log dashboard/captures/20261216-044638-outage-10Hz-w4.csv")
    node("energy", "Renewal costs", "Evidence",
         "The calculated schedule used 12 renewals versus 29 early renewals per 500 readings. Application bytes fell 4.58%. Electrical energy was not measured.",
         "research/scheduling.md BENCH.md v11/results/bench50/metrics.csv v11/results/repeats/early/metrics.csv")
    node("scale", "Four source labels", "Evidence",
         "100 releases per label on one radio and session. This tests multiplexed values, without independent sensor contention.",
         "BENCH.md v11/results/bench50/streams.master.log")
    node("open", "Open experiments", "Next steps",
         "Priorities include long-duration tests, actual power loss, metered energy, external time calibration and independent physical sensors. Keep synthetic and hardware results distinct.",
         "BENCH.md research/v1.1/conformance.md")
    links("start", explains="design", runs_on="radio", operated_by="live", measured_in="bench", next="open", compared_with="baseline")
    links("survey", motivates="design theory energy")
    links("design", modeled_by="model", uses="theory", implemented_by="session master sensor", probed_by="crypto")
    links("theory", implemented_by="age", checked_by="model")
    links("flash", provisions="radio", documents="baseline")
    links("radio", starts="session")
    links("session", activates="sensor master", derives_keys_for="replay", recovery_evidence="reset")
    links("sensor", sends_to="master", evaluated_by="window scale")
    links("master", verifies_with="replay", gates_with="age", schedules="renew")
    links("age", tested_by="clock", depends_on="renew")
    links("replay", tested_by="negative")
    links("renew", evaluated_by="energy")
    links("runner", provisions="radio", records="bench negative reset", checked_by="tests")
    links("live", enrolls="radio", captures="window reset", checked_by="tests")
    links("archive", displays="bench baseline", checked_by="tests")
    links("bench", includes="clock scale energy negative", reproduced_by="runner")
    links("open", limited_by="scale reset energy clock")
    # Any unreachable concept would be invisible when browsing from the home node.
    reached = {"start"}
    for _ in NODES:
        for edge in EDGES:
            ends = {edge["source"],edge["target"]}
            if reached & ends:
                reached.update(ends)
    assert reached == set(NODES)
    return dict(version=1, origin="Local curated ESP32 map", nodes=list(NODES.values()),
                edges=EDGES, sha256=HASHES)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("query", nargs="?")
    parser.add_argument("--check",action="store_true")
    args = parser.parse_args()
    graph = build()
    if args.query:
        q = args.query.casefold()
        selected = [NODES[q]] if q in NODES else [
            n for n in NODES.values() if q in json.dumps(n,ensure_ascii=False).casefold()]
        if not selected:
            raise SystemExit("No matches. Try bench, age, session or open.")
        for n in selected:
            print(n["id"], "-", n["title"], "\n", n["note"])
            for ref in n["sources"]:
                print(" ",ref["path"],ref.get("symbol",""),ref.get("line",""))
            for edge in EDGES:
                if n["id"] in (edge["source"],edge["target"]):
                    print(" ",edge["source"],"->",edge["relation"],"->",edge["target"])
        return
    encoded = json.dumps(graph,ensure_ascii=False,indent=2)
    page = (HERE/"viewer.html").read_text(encoding="utf8").replace(
        "/*GRAPH*/null",encoded.replace("<",r"\u003c"))
    for name, data in [("graph.json",encoded+"\n"),("index.html",page)]:
        path = HERE/name
        if args.check:
            if not path.exists() or path.read_text(encoding="utf8") != data:
                raise SystemExit("Stale map. Review summaries and run python knowledge/graph.py")
        else:
            path.write_text(data, encoding="utf8",newline="\n")
    print(len(NODES),"topics,",len(EDGES),"relationships,",len(HASHES),"sources")


if __name__=="__main__":
    main()
