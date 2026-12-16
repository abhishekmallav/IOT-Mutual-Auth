import unittest

from run_pair import check_control


class Controls(unittest.TestCase):
    def test_wrong_key_needs_evidence(self):
        for mode in ("ccmp", "otp"):
            sensor = f"SENSOR,{mode},1,10,76,10,10,0,0,0,0,0,0,0".split(",")
            idle = [f"AUTH,{mode},0,0,0,0,0,0,0,0"]
            master = ["AUTH,otp,10,10,0,0,5300,0,0,0"] if mode == "otp" else idle
            check_control(sensor, [], master, idle, True, False)
            for missing in ([], [f"AUTH,{mode},0,0,0,0,0,0,0,1"]):
                with self.assertRaises(RuntimeError):
                    check_control(sensor, [], missing, idle, True, False)
            if mode == "otp":
                with self.assertRaises(RuntimeError):
                    check_control(sensor, [], idle, idle, True, False)
            sensor[13] = "10"
            with self.assertRaises(RuntimeError):
                check_control(sensor, [], master, idle, True, False)

    def test_rollover_requires_both_directions(self):
        sensor = "SENSOR,otp,1,10,76,10,10,0,0,10,0,0,0,0".split(",")
        snapshots = ["MASTER,otp,1,10,10"]
        ok = ["AUTH,otp,10,0,2,1,8100,0,0,0"]
        check_control(sensor, snapshots, ok, ok, False, True)
        for invalid in ("10,0,0,0", "10,1,0,1", "0,0,0,1"):
            bad = [f"AUTH,otp,{invalid},8000,0,0,0"]
            with self.assertRaises(RuntimeError):
                check_control(sensor, snapshots, ok, bad, False, True)
