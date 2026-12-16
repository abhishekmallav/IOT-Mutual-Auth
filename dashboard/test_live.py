"""Host checks for isolation, stale status, USB enrollment and recovery reporting."""
import io
import unittest
from unittest.mock import patch

from live import Monitor, FIELDS, enroll


def record(peer, value, **extra):
    values = dict(id=peer, epoch=1, state=5, authenticated=value+3, released=value,
                  value=value, **extra)
    return "LIVE," + ",".join(str(values.get(key,0)) for key in FIELDS)


class LiveTests(unittest.TestCase):
    def test_peers_and_expiry(self):
        m=Monitor(["COM5","COM6","COM7"],10,4,"normal")
        m.update("master",0,record(1,12))
        m.update("master",0,record(3,7,idle_ms=1500))
        m.update("sensor",1,record(3,90))
        a,b=m.snapshot()["nodes"]
        self.assertTrue(a["recent"])
        self.assertFalse(b["recent"])
        self.assertEqual((a["master"]["value"],b["master"]["value"]),(12,7))
        self.assertNotIn("value",b["sensor"])
        m.update("master",0,"RECOVER,1,1,510")
        self.assertFalse(m.snapshot()["nodes"][0]["recent"])
        m.update("master",0,record(1,2).replace("LIVE,1,1,", "LIVE,1,2,"))
        a,b=m.snapshot()["nodes"]
        self.assertEqual(len(a["history"]),1)
        self.assertEqual(b["master"]["value"],7)

    def test_two_sensor_enrollment(self):
        ports=[io.StringIO() for _ in range(3)]
        keys=[(str(i)*12,str(i)*64) for i in range(3)]
        with patch("live.reset",side_effect=lambda p,log: keys[ports.index(p)]), \
             patch("live.arm") as arm,patch("live.time.sleep"):
            enroll(ports,10,4,"normal")
        calls=[c.args for c in arm.call_args_list]
        self.assertEqual([c[1] for c in calls],["M","M","S","S"])
        self.assertEqual([c[9] for c in calls],[1,3,1,3])
        self.assertEqual(calls[0][3],calls[2][3])
        self.assertEqual(calls[1][3],calls[3][3])
        self.assertNotEqual(calls[0][3][32:],calls[1][3][32:])
        self.assertEqual(calls[0][3][:32],calls[1][3][:32])
        self.assertEqual(calls[0][2],keys[1])
        self.assertEqual(calls[1][2],keys[2])


if __name__=="__main__":
    unittest.main()

