"""Finite, two-board bench. Run with the separate runtime-stats image."""
import argparse
import csv
import hashlib
import pathlib
import secrets
import time
from concurrent.futures import ThreadPoolExecutor

import serial
from run import FIELDS, arm, read, reset, trial

EXTRA = ("span_us received tx_frames tx_bytes free_heap stack_min duration_us idle0 idle1 "
         "stream0 stream1 stream2 stream3").split()


def metrics(folder):
    with (folder/"runs.csv").open() as f:
        rows = list(csv.DictReader(f))
    result = []
    for i, row in enumerate(rows):
        test = row["test"]
        name = f"rate{i//2}" if test == "normal" else test
        role = row["role"]
        lines = (folder/f"{name}.{role}.log").read_text().splitlines()
        values = next((line.split(",")[1:] for line in lines if line.startswith("BENCH,")), None)
        if not values:
            raise ValueError(f"Missing BENCH on {role}, check instrumented image")
        data = dict(zip(EXTRA, map(int, values), strict=True))
        duration = data["duration_us"]
        busy = []
        for key in ("idle0","idle1"):
            idle = data[key]
            busy.append(round(100*(1-idle/duration),3) if duration and idle<=duration else None)
        count = int(row["released" if role=="master" else "submitted"])
        rate = round((count-1)*1e6/data["span_us"],4) if count>1 and data["span_us"] else None
        result.append(dict(run=name,**row,**data,hz_observed=rate,cpu0=busy[0],cpu1=busy[1],
                           cpu_avg=round(sum(busy)/2,3) if None not in busy else None))
    with (folder/"metrics.csv").open("w", newline="") as f:
        out = csv.DictWriter(f,fieldnames=result[0])
        out.writeheader()
        out.writerows(result)


def interrupt_pair(m,s,folder):
    # Observe both active, then interrupt an unfinished session. The next
    # trial performs a paired USB reset and fresh trusted provisioning.
    with (folder/"interruption.log").open("x") as log, ThreadPoolExecutor(2) as pool:
        a,b = [pool.submit(reset,p,log) for p in (m,s)]
        master,sensor = a.result(),b.result()
        key = secrets.token_hex(32)
        arm(m,"M",sensor,key,50,1000,"normal",log,4)
        arm(s,"S",master,key,50,1000,"normal",log,4)
        for port in (m,s):
            read(port,"ACTIVE,",log,timeout=18)
        time.sleep(1)
        print("Host requested paired USB reset one second after activation",file=log)
        return time.monotonic()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder",type=pathlib.Path)
    p.add_argument("--master",default="COM5")
    p.add_argument("--sensor",default="COM6")
    p.add_argument("--summarize",action="store_true")
    modes=p.add_mutually_exclusive_group()
    modes.add_argument("--smoke",action="store_true")
    modes.add_argument("--controls",action="store_true",help="Repeat tag and replay controls in ten sessions")
    modes.add_argument("--reverse",action="store_true",help="Early renewal then normal, 500 each")
    args=p.parse_args()
    folder=args.folder
    if args.summarize:
        metrics(folder)
        return
    if args.controls:
        for i in range(10):
            run_pair(folder/f"control{i}",args,[("tamper",50)])
        return
    if args.reverse:
        run_pair(folder/"early",args,[("early",500)])
        run_pair(folder/"normal",args,[("normal",500)])
        return
    run_pair(folder,args)


def run_pair(folder,args,cases=None):
    folder.mkdir(parents=True)
    image=pathlib.Path(__file__).parent/"build-bench/iot_v11.bin"
    (folder/"image.log").write_text(f"{image.stat().st_size} bytes {hashlib.sha256(image.read_bytes()).hexdigest()}\n")
    cases=cases or ([("normal",100)] if args.smoke else [
        ("normal",500),("normal",500),("early",500),("streams",400),
        ("slow1",200),("fast1",200),("slow50",200),("fast50",200),
        ("tamper",50),("restart",100)])
    with (serial.Serial(args.master,115200,timeout=.1) as m,
          serial.Serial(args.sensor,115200,timeout=.1) as s,
          (folder/"runs.csv").open("x",newline="") as f):
        writer=csv.writer(f)
        writer.writerow(["test","hz","count","role",*FIELDS,"overflow","unknown",
                         "mac_fail","min_heap","session_us","active_us","window"])
        for i,(test,count) in enumerate(cases):
            if test=="restart":
                start=interrupt_pair(m,s,folder)
            name=f"rate{i}" if test=="normal" else test
            trial(m,s,folder/name,50,count,test,writer,4)
            f.flush()
            if test=="restart":
                with (folder/"interruption.log").open("a") as log:
                    print(f"Reset request through full trial completion {time.monotonic()-start:.3f} s",file=log)
            metrics(folder)


if __name__=="__main__":
    main()
