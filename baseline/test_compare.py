import unittest
from compare import rows


class Summary(unittest.TestCase):
    sensor = "SENSOR,now,53,10,76,100,99,1,0,90,0,0,0,2,1200,1100,1900,2100,2300,10000000,89000"

    def test_last_snapshot_and_separate_delivery(self):
        first = "MASTER,now,53,100,10,0,0,760,900000,80,0,0,0,0,75000"
        last = "MASTER,now,53,100,95,0,0,7220,9900000,80,0,0,0,0,75000"
        report, = rows([first, self.sensor, last])
        self.assertEqual(report[8:13], [95, 90, 95.96, 90.909, 5776.0])
        with self.assertRaises(ValueError):
            list(rows([first, self.sensor]))

    def test_unknown_delivery_is_blank(self):
        report, = rows([self.sensor])
        self.assertEqual(report[10], "")
        self.assertEqual(report[12], "")

    def test_period_is_per_trial(self):
        otp = self.sensor.replace("now", "otp")
        results = list(rows(["OTP_PERIOD,15", otp, otp.replace(",53,", ",54,"), self.sensor]))
        self.assertEqual([r[-1] for r in results], ["15", "", ""])
