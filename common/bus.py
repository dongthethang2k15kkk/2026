"""Gui / nhan goi tin giua cac module tren Pi. Quy tac: MAIN/quytac.md.

Moi goi la mot dong JSON, gui MULTICAST noi bo (nhom 239.255.0.1, chi trong Pi, TTL 0) toi cong
cua luong. Cong va dinh dang lay tu <module>/hop_dong.py.
  - Bao nhieu tien trinh nghe cung mot luong cung duoc, ai can thi tu tao Subscriber, khong can hoi ai.
  - Do tren Pi: 3 ben nghe cung luc, moi ben du 2000/2000 goi, tre ~0,03 ms.

Ben gui (chay o thu muc MAIN):

    from common.bus import Publisher
    pub = Publisher("gps")                       # cong, phien ban lay tu gps/hop_dong.py
    pub.send({"ok": True, "lat": 21.0, ...})     # tu them v, src, seq, t; kiem dung hop dong

    Goi SAI hop dong thi KHONG duoc gui di (ben nhan se thay module im lang va bao loi),
    loi ghi vao logs/<module>.log va stderr (systemd: journalctl). Moi loi giong nhau ghi
    toi da 1 lan / 10 s kem so lan lap. Dat ATGT_STRICT=1 thi nem ValueError ngay (dung khi viet code).

Ben nhan:

    from common.bus import Subscriber
    sub = Subscriber("vision")
    msg = sub.recv(timeout=0.5)                  # dict moi nhat, hoac None neu het gio
    if sub.mat(msg) or not msg["ok"]:
        ...  # KHONG biet tinh hinh: bao loi, khong duoc coi la an toan

Lenh (chay o thu muc MAIN):
    python3 -m common.bus bang                   # bang moi luong (cong, tan so, truong) + cong con trong
    python3 -m common.bus nghe <luong>           # in goi dang gui
    python3 -m common.bus kiem_tra <luong> [giay]    # kiem dinh dang + tan so goi dang gui
  (nghe / kiem_tra chay song song voi chuong trinh that duoc, khong lam mat goi cua ai)
"""
import json
import logging
import logging.handlers
import os
import socket
import sys
import time

from common import hop_dong

import struct

NHOM = "239.255.0.1"     # nhom multicast cua du an (vision C++ dung cung so nay: udp_publisher.cpp)
LO = "127.0.0.1"         # chi gui/nhan qua loopback, goi khong ra Wi-Fi/LAN
LOG_DIR = os.path.join(hop_dong.MAIN, "logs")


def _socket_gui():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_IF, socket.inet_aton(LO))
    s.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, 0)
    s.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_LOOP, 1)
    s.setblocking(False)
    return s


def _socket_nghe(cong):
    """Nhieu tien trinh cung nghe mot cong duoc (SO_REUSEADDR + multicast): moi ben nhan du."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    s.bind((NHOM, cong))
    s.setsockopt(socket.IPPROTO_IP, socket.IP_ADD_MEMBERSHIP,
                 struct.pack("4s4s", socket.inet_aton(NHOM), socket.inet_aton(LO)))
    return s


def _logger(src):
    log = logging.getLogger(f"atgt.{src}")
    if not log.handlers:
        log.setLevel(logging.INFO)
        fmt = logging.Formatter("%(asctime)s %(levelname)s [%(name)s] %(message)s")
        try:
            os.makedirs(LOG_DIR, exist_ok=True)
            fh = logging.handlers.RotatingFileHandler(os.path.join(LOG_DIR, f"{src}.log"),
                                                      maxBytes=1_000_000, backupCount=3, encoding="utf-8")
            fh.setFormatter(fmt)
            log.addHandler(fh)
        except OSError:
            pass  # khong ghi duoc file thi van con stderr
        sh = logging.StreamHandler(sys.stderr)
        sh.setFormatter(fmt)
        log.addHandler(sh)
        log.propagate = False
    return log


class Publisher:
    """Gui goi theo hop dong cua src. Khong bao gio chan; chua ai nghe thi goi bi bo."""

    def __init__(self, src):
        self.hd = hop_dong.doc(src)
        self.src = src
        self.addr = (NHOM, self.hd["cong"])
        self.seq = 0
        self.so_goi_sai = 0
        self.strict = os.environ.get("ATGT_STRICT") == "1"
        self.log = _logger(src)
        self._da_bao = {}  # loi -> [lan ghi cuoi, so lan lap tu do]
        self.sock = _socket_gui()

    def send(self, fields):
        """Tra True neu goi dung hop dong (da gui), False neu sai (khong gui)."""
        msg = {"v": self.hd["v"], "src": self.src, "seq": self.seq, "t": round(time.monotonic(), 3)}
        msg.update(fields)
        loi = hop_dong.kiem(self.src, msg)
        if loi:
            self.so_goi_sai += 1
            self._bao_loi("; ".join(loi))
            if self.strict:
                raise ValueError(f"goi {self.src} sai hop dong: {'; '.join(loi)}")
            return False
        self.seq += 1
        try:
            self.sock.sendto(json.dumps(msg, separators=(",", ":"), ensure_ascii=False).encode(), self.addr)
        except OSError:
            pass  # chua ai nghe / bo dem day: bo goi nay
        return True

    def _bao_loi(self, text):
        now = time.monotonic()
        rec = self._da_bao.get(text)
        if rec is None or now - rec[0] >= 10:
            lap = f" (lap them {rec[1]} lan trong 10 s)" if rec and rec[1] else ""
            self.log.error(f"goi SAI hop dong, khong gui: {text}{lap}")
            self._da_bao[text] = [now, 0]
        else:
            rec[1] += 1

    def close(self):
        self.sock.close()


class Subscriber:
    """Nghe luong src. recv() tra goi moi nhat dang cho, bo qua goi cu hon.
    Ghi luong minh nghe vao muc "Dau vao" trong README cua module minh."""

    def __init__(self, src):
        self.hd = hop_dong.doc(src)
        self.src = src
        self.sock = _socket_nghe(self.hd["cong"])

    def recv(self, timeout=None):
        """Cho toi da timeout giay (0 = khong cho). Tra dict hoac None. Goi hong (khong phai JSON) bi bo qua."""
        self.sock.settimeout(timeout)
        try:
            data = self.sock.recv(65536)
        except (socket.timeout, BlockingIOError):
            return None
        # Lay goi moi nhat neu dang don nhieu goi (moi goi la trang thai day du)
        self.sock.setblocking(False)
        try:
            while True:
                data = self.sock.recv(65536)
        except OSError:
            pass
        try:
            return json.loads(data)
        except ValueError:
            return None

    @staticmethod
    def tuoi(msg):
        """Goi da cu bao nhieu giay (cung dong ho monotonic voi ben gui tren cung Pi)."""
        return time.monotonic() - msg["t"]

    def mat(self, msg):
        """True neu khong co goi hoac goi da qua het_han_s cua hop dong: coi nhu mat luong."""
        return msg is None or self.tuoi(msg) > self.hd["het_han_s"]

    def close(self):
        self.sock.close()


# ---------------------------------------------------------------- lenh dong lenh
def _bang():
    print(f"{'luong':16} {'cong':>5} {'v':>2} {'gui >= Hz':>9} {'het han s':>9}  truong")
    for src, hd in sorted(hop_dong.tat_ca().items(), key=lambda x: x[1]["cong"]):
        print(f"{src:16} {hd['cong']:>5} {hd['v']:>2} {hd['tan_so_hz']:>9} {hd['het_han_s']:>9}  "
              f"{', '.join(hd['truong'])}")
    print(f"\nCong con trong cho luong moi: {hop_dong.cong_trong()}")


def _nghe(src):
    sub = Subscriber(src)
    print(f"Dang nghe {src} (cong {sub.hd['cong']}) (Ctrl+C de thoat)")
    try:
        while True:
            msg = sub.recv(timeout=2.0)
            if msg is None:
                print("... 2 s khong co goi nao")
                continue
            print(f"[tre {sub.tuoi(msg) * 1000:.1f} ms] {json.dumps(msg, ensure_ascii=False)}")
    except KeyboardInterrupt:
        pass


def _kiem_tra(src, giay):
    """Nghe that, kiem tung goi: dinh dang, tan so, khoang trong lon nhat, mat goi (seq)."""
    hd = hop_dong.doc(src)
    sock = _socket_nghe(hd["cong"])
    print(f"Kiem tra {src}: cong {hd['cong']}, can >= {hd['tan_so_hz']} goi/s, "
          f"khong trong qua {hd['het_han_s']} s. Nghe {giay:.0f} s...")
    sock.settimeout(0.1)
    t0 = time.monotonic()
    t_cuoi = None
    trong_max = 0.0
    n = n_sai = n_mat = 0
    seq_cuoi = None
    loi_mau = {}
    while time.monotonic() - t0 < giay:
        try:
            data = sock.recv(65536)
        except socket.timeout:
            continue
        now = time.monotonic()
        if t_cuoi is not None:
            trong_max = max(trong_max, now - t_cuoi)
        t_cuoi = now
        n += 1
        try:
            msg = json.loads(data)
        except ValueError:
            n_sai += 1
            loi_mau.setdefault("khong phai JSON", 0)
            loi_mau["khong phai JSON"] += 1
            continue
        loi = hop_dong.kiem(src, msg)
        if loi:
            n_sai += 1
            for e in loi:
                loi_mau[e] = loi_mau.get(e, 0) + 1
        seq = msg.get("seq") if isinstance(msg, dict) else None
        if isinstance(seq, int) and seq_cuoi is not None and seq > seq_cuoi + 1:
            n_mat += seq - seq_cuoi - 1
        if isinstance(seq, int):
            seq_cuoi = seq
    if t_cuoi is not None:
        trong_max = max(trong_max, time.monotonic() - t_cuoi)
    tan_so = n / giay
    print(f"Nhan {n} goi ({tan_so:.1f}/s), sai dinh dang {n_sai}, mat {n_mat} goi (theo seq), "
          f"khoang trong lon nhat {trong_max:.2f} s")
    for e, c in sorted(loi_mau.items(), key=lambda x: -x[1])[:10]:
        print(f"  SAI x{c}: {e}")
    van_de = []
    if n == 0:
        van_de.append("khong nhan duoc goi nao (module co dang chay? dung cong?)")
    if n_sai:
        van_de.append("co goi sai hop dong")
    if n and tan_so < hd["tan_so_hz"] * 0.9:
        van_de.append(f"gui {tan_so:.1f}/s, it hon {hd['tan_so_hz']}/s trong hop dong")
    if trong_max > hd["het_han_s"]:
        van_de.append(f"co luc {trong_max:.2f} s khong gui, ben nhan se coi la mat module")
    if van_de:
        print("KHONG DAT: " + "; ".join(van_de))
        return 1
    print("DAT")
    return 0


if __name__ == "__main__":
    a = sys.argv[1:]
    if a == ["bang"]:
        _bang()
    elif len(a) == 2 and a[0] == "nghe":
        _nghe(a[1])
    elif len(a) in (2, 3) and a[0] == "kiem_tra":
        sys.exit(_kiem_tra(a[1], float(a[2]) if len(a) == 3 else 10.0))
    else:
        print(__doc__)
        sys.exit(1)
