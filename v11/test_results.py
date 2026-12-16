"""Cross-check recorded trial summaries against both UART streams."""
import csv
import io
import pathlib
import unittest
from unittest.mock import Mock

from run import read, stats


class Enrollment(unittest.TestCase):
    def test_rejection_marker_required_only_for_test_sensor(self):
        for actual in (False, True):
            for expected in (False, True):
                port = Mock(port="lab")
                port.readline.side_effect = ([b"REJECT_SENSOR_BUILD\n"] if actual else []) + [
                    b"LAB,station,public-key\n"]
                if actual == expected:
                    self.assertEqual(read(port, "LAB,", io.StringIO(), expect_reject=expected),
                                     ["station", "public-key"])
                else:
                    with self.assertRaises(ValueError):
                        read(port, "LAB,", io.StringIO(), expect_reject=expected)


class HardwareResults(unittest.TestCase):
    def test_instrumented_results(self):
        from bench import EXTRA
        reports = sorted(pathlib.Path("results").glob("**/metrics.csv"))
        self.assertTrue(reports)
        for report in reports:
            with report.open(newline="") as f:
                rows = list(csv.DictReader(f))
            with (report.parent/"runs.csv").open(newline="") as f:
                raw = list(csv.DictReader(f))
            for row, original in zip(rows, raw, strict=True):
                self.assertEqual(original, {k: row[k] for k in original})
                log = report.parent / f"{row['run']}.{row['role']}.log"
                line, = [x for x in log.read_text().splitlines() if x.startswith("BENCH,")]
                self.assertEqual(line.split(",")[1:], [row[k] for k in EXTRA])
                elapsed = int(row["duration_us"])
                if elapsed and row["cpu_avg"]:
                    busy = 100 - 50*(int(row["idle0"])+int(row["idle1"]))/elapsed
                    self.assertAlmostEqual(float(row["cpu_avg"]), busy, delta=.0011)
                if row["role"]=="master":
                    self.assertLessEqual(int(row["released"]),int(row["received"]))
                    if row["test"]=="streams":
                        self.assertEqual(sum(int(row[f"stream{i}"]) for i in range(4)),int(row["released"]))

    def test_log_consistency(self):
        reports = sorted(pathlib.Path("results").glob("**/runs.csv"))
        self.assertTrue(reports)
        for report in reports:
            with report.open(newline="") as f:
                rows = list(csv.DictReader(f))
            self.assertTrue(rows)
            self.assertEqual(len(rows) % 2, 0)
            for i in range(0, len(rows), 2):
                master, sensor = rows[i:i+2]
                test = master["test"]
                basename = f"rate{i//2}" if test == "normal" else test
                for role, row in (("master", master), ("sensor", sensor)):
                    with self.subTest(report=report, role=role, trial=basename):
                        self.assertEqual(row["role"], role)
                        path = report.parent / f"{basename}.{role}.log"
                        measured = stats(path.read_text().splitlines())
                        for field, value in measured.items():
                            self.assertEqual(int(row[field]), value, field)
                self.assertLessEqual(int(master["released"]), int(master["admitted"]))
                self.assertLessEqual(int(master["admitted"]), int(sensor["submitted"]))
                self.assertLessEqual(int(sensor["answers"]), int(sensor["submitted"]))
                self.assertLessEqual(int(master["max_age_us"]), 34000)
                if test == "tamper":
                    self.assertEqual((master["bad_tag"], master["replay"]), ("1", "1"))
                if test.startswith("bad_") or test=="reject_image":
                    self.assertEqual((master["released"], sensor["submitted"]), ("0", "0"))
                    self.assertEqual((master["ok"], sensor["ok"]), ("0", "0"))
                if test == "loss":
                    self.assertEqual(master["released"], master["count"])


if __name__ == "__main__":
    unittest.main()
