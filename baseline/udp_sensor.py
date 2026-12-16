"""Laptop smoke test for the ESP32 UDP master. Uses only Python's standard library."""
import argparse
import csv
import secrets
import select
import socket
import struct
import sys
import time


def now():
    return time.monotonic_ns() // 1000


def measure(address, hz, count, size):
    run = secrets.randbits(32) | 1
    sent, received = {}, {}
    missed = errors = duplicates = invalid = 0
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.connect(address)
        start = now() + 100_000
        window = count * 1_000_000 // hz
        finish = start + window + 1_000_000
        seq = 0
        while now() < finish:
            stamp = now()
            due = start + seq * 1_000_000 // hz if seq < count else finish
            if seq < count and stamp >= due:
                if stamp >= start + (seq + 1) * 1_000_000 // hz:
                    missed += 1
                else:
                    body = struct.pack("!4sIIIQ", b"IB1Q", run, seq, count, stamp)
                    body += bytes([seq & 255]) * (size - 24)
                    try:
                        sock.send(body)
                    except OSError:
                        errors += 1
                    else:
                        sent[seq] = (stamp, b"IB1E" + body[4:])
                seq += 1
                continue
            if seq == count and len(received) == len(sent):
                break
            if not select.select([sock], [], [], max(0, due - stamp) / 1_000_000)[0]:
                continue
            echo = sock.recv(251)
            arrival = now()
            index = int.from_bytes(echo[8:12], "big")
            if index not in sent or echo != sent[index][1] or arrival - sent[index][0] > 1_000_000:
                invalid += 1
            elif index in received:
                duplicates += 1
            else:
                received[index] = arrival - sent[index][0]
    samples = sorted(received.values())
    def percentile(p):
        return samples[(len(samples) * p + 99) // 100 - 1] if samples else 0
    return ["SENSOR", "pc_udp", run, hz, size, count, len(sent), missed, errors,
            len(samples), duplicates, invalid, "", "",
            sum(samples) // len(samples) if samples else 0,
            *[percentile(p) for p in (50, 95, 99, 100)], window, ""]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--hz", type=int, default=10)
    parser.add_argument("--count", type=int, default=100)
    parser.add_argument("--size", type=int, default=76)
    args = parser.parse_args()
    if not (1 <= args.hz <= 100 and 1 <= args.count <= 1000 and 24 <= args.size <= 250):
        parser.error("Expected 1–100 Hz, 1–1000 packets and 24–250 bytes")
    result = measure(("192.168.4.1", 49160), args.hz, args.count, args.size)
    print("kind,transport,run,hz,bytes,planned,submitted,missed,send_errors,echoes,duplicates,invalid,queue_drops,mac_fail,mean_us,p50_us,p95_us,p99_us,max_us,window_us,min_heap")
    csv.writer(sys.stdout, lineterminator="\n").writerow(result)
    sys.exit(0 if result[9] else 1)
