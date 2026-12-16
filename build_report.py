"""Build the offline project dossier with Python 3.12 and markdown-it-py."""
import base64, hashlib, io, posixpath, re, zipfile
from html import escape as e, unescape
from pathlib import Path
from urllib.parse import unquote
from markdown_it import MarkdownIt

root = Path(__file__).resolve().parent
md = MarkdownIt("commonmark", {"html": False}).enable("table")
files = {}
for pattern in ("*.md", "*.cmd", "*.py", "*/main/*", "*/CMakeLists.txt",
                "knowledge/*.py", "knowledge/*.html", "knowledge/graph.json",
                "*/sdkconfig.defaults", "*/activate.cmd", "*/results/**/*.md",
                "*/results/**/*.csv", "*/results/**/*.log", "*/README.md",
                "research/**/*.md", "research/**/*.smt2", "dashboard/*.html",
                "dashboard/*.py", "dashboard/captures/*.csv", "compatibility/results.md",
                "baseline/*.py", "v11/*.py","v11/bench.defaults"):
    for p in root.glob(pattern):
        if p.is_file() and not p.is_symlink():
            name = p.relative_to(root).as_posix()
            data = p.read_bytes()
            if name.endswith(".log"):
                data = re.sub(rb"(?i)(?:[a-f0-9]{2}:){5}[a-f0-9]{2}", b"[address]", data)
            files[name] = data
images = []
for folder, app in (("v11/build","iot_v11"), ("v11/build-bench","iot_v11"), ("v11/build-reject","iot_v11"),
                    ("baseline/build","iot_baseline"), ("compatibility/build","suite4_probe")):
    for filename in (app+".bin","bootloader/bootloader.bin","partition_table/partition-table.bin","flash_args"):
        name = folder + "/" + filename
        p = root/name
        if not p.is_file():
            p = root/"images"/name
        data = p.read_bytes()
        files["images/"+name] = data
        if filename == app+".bin":
            images.append((name,len(data),hashlib.sha256(data).hexdigest()))
files["START.txt"] = b"""Read FLASHING.md and TESTING.md. Adapt local paths and ports.
ESP-IDF and external dependencies are separate. See compatibility/README.md.
images/ contains build snapshots, not proof of testing these exact binaries.
Build from source before using idf.py. Serial log MAC addresses are masked.
Lab files may contain device identifiers. Review before sharing.
Regenerate with Python 3.12, markdown-it-py 4.3.0 and python build_report.py.
"""
files["SHA256SUMS"] = "".join(hashlib.sha256(b).hexdigest()+"  "+n+"\n"
                              for n,b in sorted(files.items())).encode()
buf = io.BytesIO()
with zipfile.ZipFile(buf,"w",zipfile.ZIP_DEFLATED) as z:
    for n,b in sorted(files.items()):
        z.writestr(n,b)
payload = base64.b64encode(buf.getvalue()).decode()
ids = {n:"file"+str(i) for i,n in enumerate(sorted(files))
       if not n.startswith("images/") and n != "dashboard/index.html"}
def read(n):
    return files[n].decode("utf-8-sig",errors="replace").replace("\r","")
def render(s, origin="REPORT.md"):
    def link(m):
        href = unescape(m[1])
        if href.startswith(("https://","http://","mailto:")):
            return m[0]
        path = posixpath.normpath(posixpath.join(posixpath.dirname(origin),unquote(href.split("#")[0])))
        return 'href="#'+ids.get(path,"archive")+'"'
    out = re.sub('href="([^"]*)"', link, md.render(s))
    return out.replace("<table>",'<div class="scroll"><table>').replace("</table>","</table></div>")
nav, body = [], []
def chapter(key,title,content):
    num = f"{len(nav)+1:02}"
    nav.append(f'<a href="#{key}"><small>{num}</small>{title}</a>')
    body.append(f'<section id="{key}"><h2><small>{num}</small>{title}</h2>{content}</section>')
def doc(name):
    return render(read(name).partition("\n")[2],name)
r = read("REPORT.md")
def cut(a,b):
    return r[r.index(a):r.index(b,r.index(a)+len(a))]
chapter("status","What has been tested",render("""
**Testing is incomplete.** One ESP32 master and one sensor exchanged synthetic readings over the radio. The master can check who sent a reading, whether the bytes changed, whether it has seen the sequence before and whether the calculated age permits release. A compromised sensor could still sign a false value. An actual industrial instrument and actuator remain outside this experiment.

The most useful improvement was allowing several receipts to be outstanding. At 100 readings per second a new sample is due every 10 ms. In the final short run, 5% of matched round trips were roughly 12.6 ms or longer. A sensor waiting only one interval can abandon a response even after the master accepted the reading. Keeping four receipts pending gives replies more time while preserving the master's 34 ms release check.

### Matched replies out of 100 planned slots per pass
""")+"""<figure>"""+ "".join(f'<div class="bar"><b>W{w} · {p}</b><meter min="0" max="100" value="{v}">{v}</meter><strong>{v}</strong></div>' for w,x,y in [(1,33,9),(2,100,100),(4,100,100)] for p,v in enumerate((x,y),1))+"""<figcaption>W is the pending receipt limit. W1 stopped early. Empty space includes unsent slots. Each bar is one short trial.</figcaption></figure>"""+render("""
| Original question | Evidence | What is still unknown |
|---|---|---|
| Authentication latency | Session setup, verification counters and matched reply times | Isolated incremental cost with identical workloads and confidence intervals |
| Scalability | Four source labels on one ESP32 plus two host identities | Simultaneous physical sensors and capacity under contention |
| Power and energy | Hardware renewal comparison, bytes and scheduled CPU | Current trace, joules per release and idle power |
| Packet overhead | Encoded lengths and budget calculations | Total airtime including link retries |
| Throughput | Rate trials through 100 Hz, six sensor misses in a longer capture | Sustainable ceiling and tail behavior |
| Memory | Build sizes, minimum heap and main task stack | Other task stacks and scaling |
| CPU utilization | Scheduled busy fraction per core at 50 Hz | Interrupt attribution |
| False rejection | Known-good traffic and negative controls | External acquisition ground truth |
| Replay resistance | Deliberate duplicate, boundary checks and formal model | Full reordered and restart campaign |
| Clock drift | Interval scaling and offset tests | Hardware oscillator envelope under temperature and sleep |
| Delivery ratio | Per-run master releases and matched receipts | Long synchronized multi-node trials |
| Session recovery | Two reply outages and paired USB reset with host reenrollment | Power loss and concurrent recovery |
| Receipt scheduling | One, two and four outstanding, two passes each | Energy trade-off and best window at each load |
| Firmware changes | Dedicated rejection image and adjustable code period built | New binaries still need physical regression tests |

The dashboard includes controls and different firmware generations. Individual entries do not represent independent replications. The new 50 Hz study follows. The formal results below come from the saved verification record.
"""))
chapter("bench","50 Hz hardware study",doc("BENCH.md"))
ev = "research/evidence.md"
chapter("survey","Literature and research gap",render(cut("## 9. What","### Formal").partition("\n")[2]+"""
The historical search used queries A–AD, keeping up to nine identifiable results per query. Follow-ups AE and AF sit outside those totals. The record includes a Spanish-language follow-up. Treat this as a scoped survey with explicit access limits. It cannot establish priority or exhaustive coverage.

**Research hypothesis.** Under the same release-age threshold, radio conditions and required delivery rate, scheduling renewals across sleeping sensors can reduce joules per timely authenticated release compared with fixed or independent renewal. Compare against an explicit challenge per sample as well. Count violations and unmet demand separately so a policy cannot appear efficient by dropping work. The current radio trials change receipt timing. They do not test this energy hypothesis.
""")+render(read(ev).split("## Supplementary searches")[0].split("\n",4)[4],ev))
chapter("design","System and threat model",render("""
**Sensor → encrypted ESP-NOW → master → release decision → USB collector → browser.** Wi-Fi UDP provides a transport comparison. ESP-NOW was selected for direct peer communication and encrypted unicast. The application checks records after the driver delivers them. The prototype does not insert custom authentication into the Wi-Fi driver or count every frame rejected by the radio.

Trust the enrollment PC, the master, enrolled signing keys and the timing assumptions detailed below. Allow an outsider to observe, modify, delay, duplicate, inject or suppress traffic. Verify both peers before activation. A failed check must prevent release. Dropping packets can still deny service. Provisioning compromise, physical extraction, dishonest measurements and unbounded clock error defeat assumptions. Dashboard errors alone cannot identify malicious intent.

"""+cut("## 2. What","## 3. Measurements").partition("\n")[2].replace("If a session fails, the lab run ends.","Terminal failure ends a finite trial. Live mode can negotiate a new session in the same boot.").replace("covers the minute","covers the time-slot")))
chapter("method","Experimental method",render("""
1. Connect two boards by USB. The PC configures the radio peers and records separate serial streams. Record the board roles, binary hash, channel, workload and security setting for each future run.
2. Compare plaintext ESP-NOW, encrypted ESP-NOW, Wi-Fi UDP and the shared code control. Keep the payload size and offered rate fixed for comparisons. These controls have different security properties.
3. Run the signed protocol and track each step separately. **Submitted** means the sensor attempted transmission. **Released** means the master allowed use. **Matched** means the sensor received the authenticated reply in time. A delayed receipt may change only the last count.
4. Run rejection and recovery controls separately from normal traffic. Change one condition per control. Use finite runs for per-trial summaries and live CSV snapshots for trends. Never sum cumulative snapshots.
5. Compare window sizes in forward and reverse order. Keep failed and incomplete trials. Report the fraction of scheduled work completed alongside matched-only latency. The historical trials below predate the window change.
"""))
chapter("current","Window and recovery trials",render(cut("## Live dashboard","## 1. The").partition("\n")[2].replace("The numbered sections below","The historical pilot tables and original report")))
chapter("pilot","Historical pilot results",render(cut("## 3. Measurements","## 4. How").partition("\n")[2]))
chapter("math","Metrics and protocol arithmetic",render(cut("## 4. How","## 6. How").replace("## 4. How to calculate the metrics","### Denominators and units").replace("t / 60","t / T").replace("Let t be the local Unix time in seconds.","Let t be local Unix time in seconds. T is 10 seconds by default and was 60 seconds in the original pilot.").replace("of the minute","of the interval")))
chapter("age","Freshness bound and proof",render(cut("## 6. How","## 7. When").partition("\n")[2]))
chapter("energy","Renewal and energy scheduling",render(cut("## 7. When","## 9. What").partition("\n")[2]))
chapter("protocol","Wire format and keys",render("The next two chapters reproduce the design specification. The conformance table distinguishes proposed behavior from tested behavior.")+doc("research/v1.1/protocol.md"))
chapter("ops","State machines and recovery",doc("research/v1.1/operations.md"))
chapter("formal","Formal and emulator checks",render(cut("### Formal verification","### Final recommendation"))+doc("research/v1.1/verification/README.md")+doc("compatibility/results.md"))
notes = [
"Independent implementation needed", "Wrong pins tested in both directions. Other combinations open",
"Full malformed-input matrix open", "Bad tag exercised. Mutation coverage incomplete",
"Duplicate control and boundary logic checked. Radio reorder sweep open",
"Confirmation loss exercised. Other flights open","Arithmetic checks only for physical timing assumptions",
"Concurrent revocation test open","Limit and entropy failure tests open","Short outages only",
"Sleep and unknown clock tests open","Abstract isolation model only",
"Renewal model. Physical ordering open","Model evidence. Specific loss test open",
"Model evidence. Physical reordering open","Model evidence. Delayed delivery test open",
"Budget reasoning. Physical reset testing open","Scheduling analysis. Wake experiment open",
"LAB configuration only","Legacy cross-version test open","Abstract handoff model. Real actuator open",
"Unobserved reset and in-flight hardware test open"]
conf = "research/v1.1/conformance.md"
rows = [line for line in read(conf).splitlines() if re.match(r"^\| C\d\d ",line)]
assert len(rows)==len(notes)
chapter("audit","Conformance and next tests",render("""Each row is an obligation. The last column summarizes available evidence. A model can check a rule while the corresponding hardware experiment remains open.

| ID | Test condition | Required behavior | Evidence or gap |
|---|---|---|---|
"""+ "\n".join(row.strip()+" "+note+" |" for row,note in zip(rows,notes))+"""

### Recommended order for completing the experiments

1. **Freeze firmware.** Save exact binary hashes, actual board variants, versions and settings with every trace. Recheck normal operation, the new rejection image and multiple runtime periods including boundaries. Restore both boards after controls.
2. **Resolve 100 Hz losses.** Log a common run, session and sequence identifier at scheduling, submission, release and receipt. Repeat windows 1, 2 and 4 in randomized order at 10, 50 and 100 Hz. Separate missed deadlines from radio loss. Include long runs and report between-run intervals, P95 and P99.
3. **Exercise two sensors.** Compare equal rates per node and equal total offered load. Track fairness, free heap, stack headroom and queue overflows. Repeat controlled outages, independent resets and joint power loss. Record USB reenrollment separately.
4. **Calibrate time and energy.** Use an external timing reference and known-good samples. Sweep skew, temperature and sleep. Count false rejections only against independently eligible readings. Integrate synchronized voltage and current on each board. Measure idle and handshake energy, per-core runtime and full radio airtime.
5. **Test the research hypothesis.** Replay matched workloads under fixed, independent and coordinated renewal. Keep the same security checks, delivery target and release deadline throughout. Report energy, unmet demand and any unsafe release together. Repeat the protected profile over UDP before attributing differences to transport.
""",conf))
chapter("flash","Build, flash and enroll",doc("FLASHING.md"))
chapter("run","Tests and dashboard",doc("TESTING.md"))
chapter("archive","Firmware and source library",render("""
Open knowledge/index.html in the extracted project to explore the topic graph. AGENTS.md explains search, source references and how to share context with an AI assistant.

Use the archive to inspect the original results offline. Extract it to a new folder and open **dashboard/index.html** for the recorded dashboard. LIVE.cmd requires local dependencies and attached boards. Adjust the Windows paths in the activation scripts as needed.

| Location | Purpose |
|---|---|
| baseline/main/baseline.c and run_pair.py | Radio and rotating-code controls |
| v11/main/lab.h, profile.c and radio.c | Shared definitions, protocol logic and ESP-NOW transport |
| v11/run.py | USB configuration and finite trials |
| compatibility/ | Cryptographic probe and toolchain instructions |
| dashboard/ | Live collector, archived dashboard, captures and checks |
| research/ | Review, earlier designs, v1.1 specification and SMT models |
| images/ | Snapshot binaries, bootloaders, partition tables and flash arguments |

The build-bench application matches the recorded 50 Hz study hash. Other application files may differ from earlier trials. The archive excludes SDK installations, vendor libraries, eFuse images and build caches. Device addresses in serial logs are masked. Review lab data before redistribution. SHA256SUMS covers the bundled files except itself.
""")+f'<a class="button" download="ESP32-lab.zip" href="data:application/zip;base64,{payload}">Save project ZIP · {len(files)} files</a>'+
'<div class="scroll"><table><tr><th>Application under images/</th><th>Bytes</th><th>SHA-256</th></tr>'+
''.join(f'<tr><td>{n}</td><td>{size:,}</td><td class="hash">{digest}</td></tr>' for n,size,digest in images)+'</table></div>'+
"""<div class="library"><h3>Browse files inside this report</h3>
<input type="search" id="find" placeholder="Filter by path, e.g. profile.c or final-w4" aria-label="Filter by file path">
<p id="count"></p>"""+ "".join(f'<details id="{i}"><summary>{e(n)}</summary><pre>{e(read(n))}</pre></details>' for n,i in ids.items())+'</div>')
page = """<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>ESP32 • Authenticated telemetry</title>
<style>
*{box-sizing:border-box}body{margin:0;color:#193349;background:#f6f7f4;font:16px/1.6 'Segoe UI',sans-serif}
main{margin-left:270px;max-width:1150px;padding:40px 5vw 100px}nav{position:fixed;left:0;top:0;width:270px;height:100vh;overflow:auto;background:#112f3f;padding:30px 18px;color:#91e0cf}
nav a{display:block;color:#ebf4f6;padding:8px;font-size:14px;text-decoration:none}nav a:hover,nav a.active{background:#255065}
nav b,header label{display:block;letter-spacing:2px;font-size:12px;padding:8px 0 18px}small{color:#007569;margin-right:12px;font:14px monospace}nav small{color:#80cbbd}
header{border-top:5px solid #0a8172}h1{font:normal clamp(38px,5vw,68px)/1.06 Georgia;margin:14px 0 26px;letter-spacing:-1px}
h2{line-height:1.22;margin:18px 0;font-size:25px}section>h2:first-child{font:normal 34px/1.2 Georgia}h3{margin:30px 0 8px}section{border-top:1px solid #adc2c6;margin-top:40px;padding-top:10px}
a{color:#006d66;overflow-wrap:anywhere}p,li,td{overflow-wrap:anywhere}li{margin-bottom:8px}
.scroll,pre{overflow:auto;margin:18px 0}table{border-collapse:collapse;background:white;width:100%;font-size:14px}
td,th{vertical-align:top;text-align:left;padding:10px;border-bottom:1px solid #dce4e6;min-width:105px}th{background:#dcece9}tr:nth-child(even){background:#f1f5f5}
td:first-child{font-weight:600}.hash{font:13px monospace;word-break:break-all}
pre{background:#132f40;color:#e1f4f0;padding:18px;font:14px/1.55 Consolas,monospace;white-space:pre-wrap;overflow-wrap:anywhere}
figure{margin:12px 0;background:white;padding:20px}figcaption{font-size:14px;margin-top:14px}
.bar{display:grid;grid-template-columns:78px 1fr 42px;gap:14px;align-items:center}.bar strong{text-align:right}meter{width:100%;height:24px}meter::-webkit-meter-optimum-value{background:#08786c}
.button{display:inline-block;background:#006d66;color:white;padding:12px 20px;text-decoration:none}
summary{cursor:pointer;padding:9px 0;border-bottom:1px solid #cad8de;font:14px Consolas,monospace;overflow-wrap:anywhere}
details pre{max-height:70vh;white-space:pre}input{width:100%;padding:14px;font:inherit}
@media(max-width:900px){nav{position:static;width:100%;height:auto;max-height:230px}main{margin:0;padding:24px 5vw}}
@media print{nav,.library,.button{display:none}main{margin:0;padding:0}body,table{background:white;font-size:10pt}td,th{min-width:0;padding:4px}table{table-layout:fixed}pre{color:black;background:white}section{break-before:page}tr,figure{break-inside:avoid}h2,h3{break-after:avoid}.scroll,pre{overflow:visible}}
</style><nav><b>ESP32 / RESEARCH LAB</b>"""+"".join(nav)+"""</nav><main><header><label>PROTOCOL v1.1 &nbsp; / &nbsp; 16 DECEMBER 2026</label>
<h1>Can the master trust a sensor reading?</h1>
<p>Mutual authentication and measurement age on ESP32 · ESP-NOW and Wi-Fi UDP</p>
<a href="#status">Testing status</a> &nbsp; · &nbsp; <a href="#current">100 Hz results</a> &nbsp; · &nbsp; <a href="#archive">Source and firmware</a></header>"""+ "".join(body)+"""</main>
<script>
const find=document.querySelector('#find'),items=[...document.querySelectorAll('details')];
function filter(){let n=0;for(const d of items){d.hidden=!d.querySelector('summary').textContent.toLowerCase().includes(find.value.toLowerCase());if(!d.hidden)n++}
document.querySelector('#count').textContent=n+' files shown'}
find.oninput=filter;filter();
function jump(){const d=document.getElementById(location.hash.slice(1));if(d&&d.tagName==='DETAILS'){find.value='';filter();d.open=true;d.scrollIntoView()}}
window.addEventListener('hashchange',jump);jump();
const links=[...document.querySelectorAll('nav a')];function track(){const a=links.filter(l=>document.querySelector(l.hash).getBoundingClientRect().top<110).pop()||links[0];links.forEach(l=>l.classList.toggle('active',l===a))}
window.addEventListener('scroll',track);track();
</script></html>"""
assert all(f'id="{k}"' in page for k in re.findall('href="#([^"]+)"',page))
(root/"ESP32-Project-Report.html").write_text(page,encoding="utf-8")
print(len(files),"files,",len(page),"characters")
