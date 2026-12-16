import socket
import struct
import threading
import unittest
from udp_sensor import measure


class Loopback(unittest.TestCase):
    def test_echo(self):
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as server:
            server.bind(("127.0.0.1", 0))
            server.settimeout(3)
            frames = []

            def respond():
                for _ in range(5):
                    packet, src = server.recvfrom(251)
                    frames.append(packet)
                    reply = b"IB1E" + packet[4:]
                    if len(frames) == 1:
                        server.sendto(reply[:-1], src)
                        server.sendto(reply, src)
                    if len(frames) != 3:
                        server.sendto(reply, src)

            worker = threading.Thread(target=respond)
            worker.start()
            row = measure(server.getsockname(), 10, 5, 76)
            worker.join()
            self.assertEqual(row[6:12], [5, 0, 0, 4, 1, 1])
            self.assertEqual(row[18], max(row[15:19]))
            for index, packet in enumerate(frames):
                self.assertEqual(struct.unpack("!4sIII", packet[:16]), (b"IB1Q", row[2], index, 5))
                self.assertEqual(packet[24:], bytes([index]) * 52)


if __name__ == "__main__":
    unittest.main()
