"""Join completed baseline runs by transport and run ID."""
import argparse
import csv
import sys


def rows(lines):
    masters, sensors = {}, {}
    period = ""
    for line in lines:
        row = line.strip().split(",")
        if row[0] in ("BASELINE_SELFTEST_PASS", "FILE_BOUNDARY"):
            period = ""
        if row[0] == "OTP_PERIOD" and len(row) == 2 and row[1].isdigit():
            period = row[1]
        if row[0] == "MASTER" and len(row) == 15:
            masters[row[1], row[2]] = row
        if row[0] == "SENSOR" and len(row) == 21:
            sensors[row[1], row[2]] = row, period if row[1]=="otp" else ""
            period = ""
    for (mode, run), (s, interval) in sensors.items():
        m = masters.get(("udp" if mode == "pc_udp" else mode, run))
        planned, sent, echoes, window = map(int, (s[5], s[6], s[9], s[19]))
        unique = int(m[4]) if m else None
        if m and (int(m[3]) != planned or not echoes <= unique <= sent):
            raise ValueError(f"Run {run} has inconsistent logs. Check the final master snapshot.")
        yield [mode, run, s[3], s[4], planned, sent, s[7], s[8],
               unique if m else "", echoes,
               round(100 * unique / sent, 3) if m and sent else "",
               round(100 * echoes / sent, 3) if sent else "",
               round(int(m[7]) * 8_000_000 / window, 2) if m else "",
               *(s[14:19] if echoes else [""] * 5), s[12], s[13], s[20], interval]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("logs", nargs="+")
    args = parser.parse_args()
    def lines():
        for name in args.logs:
            yield "FILE_BOUNDARY"
            with open(name, encoding="utf-8-sig", errors="replace") as f:
                yield from f
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow("transport,run,hz,bytes,planned,submitted,missed,send_errors,unique,echoes,pdr_pct,echo_pct,request_bps,mean_us,p50_us,p95_us,p99_us,max_us,queue_drops,mac_fail,min_heap,otp_period_s".split(","))
    writer.writerows(rows(lines()))
