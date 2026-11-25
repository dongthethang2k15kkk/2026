"""Gui / nhan goi tin giua cac module tren Pi (hop dong: docs/giao_tiep/).

Moi goi la mot dong JSON qua UDP 127.0.0.1. Do tren Pi: ~0,1 ms cho goi 15 xe.
Module Python chi can:

    from common.bus import Publisher, Subscriber, CONG

    pub = Publisher(CONG["gps"], src="gps")
    pub.send({"valid": True, "speed_kmh": 32.5})      # tu them v, src, seq, t

    sub = Subscriber(CONG["vision"])
    msg = sub.recv(timeout=0.5)                      # dict, hoac None neu het gio
    if msg is None or sub.tuoi(msg) > 0.5 or not msg["cam_ok"]:
        ...  # KHONG biet tinh hinh: bao loi, khong duoc coi la an toan

Xem goi dang gui tren mot cong (chay o thu muc MAIN):
    python3 -m common.bus nghe 5601
"""
import json
import socket
import sys
import time

# Bang cong: phai khop docs/giao_tiep/tong_quan.md. Moi cong chi MOT tien trinh nghe.
CONG = {
    "vision": 5601,   # vision -> output (muc canh bao, trang thai camera)
    "gps": 5602,      # gps -> vision
    "helmet": 5603,   # mu bao hiem -> output
    "imu": 5604,      # IMU -> output
}

HOST = "127.0.0.1"


class Publisher:
    """Gui goi JSON, khong bao gio chan. Chua ai nghe thi goi bi bo."""

    def __init__(self, port, src, version=1):
        self.addr = (HOST, port)
        self.src = src
        self.version = version
        self.seq = 0
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.setblocking(False)

    def send(self, fields):
        msg = {"v": self.version, "src": self.src, "seq": self.seq, "t": round(time.monotonic(), 3)}
        msg.update(fields)
        self.seq += 1
        try:
            self.sock.sendto(json.dumps(msg, separators=(",", ":")).encode(), self.addr)
        except OSError:
            pass  # chua ai nghe / bo dem day: bo goi nay

    def close(self):
        self.sock.close()


class Subscriber:
    """Nghe mot cong. recv() tra goi moi nhat dang cho, bo qua goi cu hon."""

    def __init__(self, port):
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.bind((HOST, port))

    def recv(self, timeout=None):
        """Cho toi da timeout giay. Tra dict hoac None. Goi hong (khong phai JSON) bi bo qua."""
        self.sock.settimeout(timeout)
        try:
            data = self.sock.recv(65536)
        except socket.timeout:
            return None
        # Lay goi moi nhat neu dang don nhieu goi
        self.sock.setblocking(False)
        try:
            while True:
                data = self.sock.recv(65536)
        except (BlockingIOError, OSError):
            pass
        try:
            return json.loads(data)
        except ValueError:
            return None

    @staticmethod
    def tuoi(msg):
        """Goi da cu bao nhieu giay (cung dong ho monotonic voi ben gui tren cung Pi)."""
        return time.monotonic() - msg["t"]

    def close(self):
        self.sock.close()


def _nghe(port):
    sub = Subscriber(port)
    print(f"Dang nghe UDP {HOST}:{port} (Ctrl+C de thoat)")
    try:
        while True:
            msg = sub.recv(timeout=2.0)
            if msg is None:
                print("... 2 s khong co goi nao")
                continue
            print(f"[tre {sub.tuoi(msg) * 1000:.1f} ms] {json.dumps(msg, ensure_ascii=False)}")
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "nghe":
        _nghe(int(sys.argv[2]))
    else:
        print("Cach dung: python3 -m common.bus nghe <cong>")
        sys.exit(1)
