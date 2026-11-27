"""Nghe MOI luong tren bus (theo common/hop_dong.py), giu goi moi nhat va tinh "suc khoe" tung luong.

Suc khoe dung de app chi ra loi nam o module nao (app chi doc goi tin, khong doan, khong va du lieu):
  - "tot"        goi dung hop dong, ok = true, du tan so
  - "ok_false"   module dang chay nhung bao cam bien loi / chua san sang (ok = false)
  - "sai_hop_dong" goi khong dung hop_dong.py cua chinh module do (loi cu the trong "loi")
  - "cham"       gui it hon tan_so_hz trong hop dong
  - "mat"        qua het_han_s khong co goi (module chet / chua chay)
"""
import logging
import os
import re
import threading
import time
from collections import deque

from common import hop_dong
from common.bus import Subscriber

log = logging.getLogger("atgt.app")

CUA_SO_TAN_SO_S = 3.0


def nguoi_phu_trach(src):
    """Doc dong 'Nguoi phu trach:' trong README cua module (chi de hien len app)."""
    thu_muc = src.split("_")[0]
    duong = os.path.join(hop_dong.MAIN, thu_muc, "README.md")
    try:
        with open(duong, encoding="utf-8") as f:
            for dong in f:
                m = re.match(r"\s*Người phụ trách:\s*(.+)", dong)
                if m:
                    ten = m.group(1).strip()
                    return None if ten.startswith("(") else ten
    except OSError:
        pass
    return None


class Luong:
    def __init__(self, src):
        self.src = src
        self.hd = hop_dong.doc(src)
        self.sub = Subscriber(src)
        self.msg = None          # goi moi nhat (ke ca sai hop dong)
        self.t_nhan = None       # time.monotonic() luc nhan goi moi nhat
        self.loi = []            # loi hop dong cua goi moi nhat
        self.so_goi = 0
        self.so_sai = 0
        self.seq_hist = deque()  # (t nhan, seq) trong cua so, de tinh tan so ke ca goi bi bo do recv lay goi moi nhat
        self.phu_trach = nguoi_phu_trach(src)

    def nhan(self, now):
        m = self.sub.recv(timeout=0)
        if m is None:
            return False
        self.msg = m
        self.t_nhan = now
        self.so_goi += 1
        self.loi = hop_dong.kiem(self.src, m)
        if self.loi:
            self.so_sai += 1
        seq = m.get("seq") if isinstance(m, dict) else None
        if isinstance(seq, int):
            self.seq_hist.append((now, seq))
        while self.seq_hist and now - self.seq_hist[0][0] > CUA_SO_TAN_SO_S:
            self.seq_hist.popleft()
        return True

    def tan_so(self, now):
        while self.seq_hist and now - self.seq_hist[0][0] > CUA_SO_TAN_SO_S:
            self.seq_hist.popleft()
        if len(self.seq_hist) < 2:
            return 0.0
        (t0, s0), (t1, s1) = self.seq_hist[0], self.seq_hist[-1]
        if s1 <= s0 or t1 <= t0:
            return 0.0
        return (s1 - s0) / max(t1 - t0, 1e-3)

    def mat(self, now):
        return self.t_nhan is None or now - self.t_nhan > self.hd["het_han_s"]

    def suc_khoe(self, now):
        ts = self.tan_so(now)
        if self.mat(now):
            tt, ly_do = "mat", ("chua nhan goi nao" if self.t_nhan is None
                                else f"{now - self.t_nhan:.1f} s khong co goi (han {self.hd['het_han_s']} s)")
        elif self.loi:
            tt, ly_do = "sai_hop_dong", "; ".join(self.loi[:3])
        elif not self.msg.get("ok"):
            tt, ly_do = "ok_false", "module bao ok = false (cam bien loi / chua san sang)"
        elif ts < self.hd["tan_so_hz"] * 0.9 and len(self.seq_hist) >= 2:
            tt, ly_do = "cham", f"gui {ts:.1f} goi/s, hop dong can >= {self.hd['tan_so_hz']}"
        else:
            tt, ly_do = "tot", ""
        return {"luong": self.src, "trang_thai": tt, "ly_do": ly_do, "tan_so": round(ts, 1),
                "can_tan_so": self.hd["tan_so_hz"], "cong": self.hd["cong"], "so_goi": self.so_goi,
                "so_sai": self.so_sai, "phu_trach": self.phu_trach,
                "tuoi_s": None if self.t_nhan is None else round(now - self.t_nhan, 2)}


class TheoDoiBus(threading.Thread):
    """Luong nen: nghe moi luong ~50 lan/giay. Ham goi lai on_goi(src, msg) cho moi goi moi (vd. nhat ky)."""

    def __init__(self, bo_qua=("app",), on_goi=None):
        super().__init__(daemon=True)
        self.luong = {}
        for src in sorted(hop_dong.tat_ca()):
            if src.split("_")[0] in bo_qua and src != "app_phat_lai":
                continue
            try:
                self.luong[src] = Luong(src)
            except OSError as e:
                log.error("Khong nghe duoc luong %s: %s", src, e)
        self.on_goi = on_goi
        self._lock = threading.Lock()
        self._chay = True

    def run(self):
        while self._chay:
            now = time.monotonic()
            for src, l in self.luong.items():
                with self._lock:
                    co = l.nhan(now)
                    msg = l.msg
                if co and self.on_goi:
                    try:
                        self.on_goi(src, msg)
                    except Exception:  # loi nhat ky khong duoc lam chet viec nghe bus
                        log.exception("Loi xu ly goi %s", src)
            time.sleep(0.02)

    def anh_chup(self):
        """{"goi": {src: goi moi nhat hoac None neu mat}, "suc_khoe": [...]}"""
        now = time.monotonic()
        with self._lock:
            goi = {src: (None if l.mat(now) else l.msg) for src, l in self.luong.items()}
            sk = [l.suc_khoe(now) for l in self.luong.values()]
        return {"goi": goi, "suc_khoe": sk}

    def dung(self):
        self._chay = False
