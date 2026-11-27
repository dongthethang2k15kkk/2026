"""Gui luong imu (cong 5604) deu 20 goi/giay tu MPU-6050 (imu/mpu6050.py). Hop dong: imu/hop_dong.py, imu/README.md.

Chay o thu muc MAIN, da bat .venv:
    python3 -m imu.imu                         # I2C bus 0, dia chi 0x68, truc (1, 2, 3)
    python3 -m imu.imu --bus 0 --address 0x68 --axes 1 2 3
Tren xe: imu/chay_xe.sh (systemd: imu/imu.service).

- Doc cam bien ~100 lan/giay o luong rieng; vong chinh gui 20 goi/giay, khong bi doc I2C chan.
- Luc bat: hieu chuan khi xe dung yen. Hieu chuan khong dat (xe dang nghieng tren chan chong...) thi
  thu lai vai lan, roi chay voi do lech 0 va ghi canh bao vao log.
- I2C loi: gui ok = false, cu 2 s mo lai cam bien. Khong thoat.
- phanh_gap / but_toc: gia toc doc than xe vuot nguong. Cac co bool duoc GIU true them --giu-s giay
  (mac dinh 1 s) de ben nhan khong lo khoanh khac (imu/README.md muc "Mot cho phai chot").
"""
import argparse
import logging
import threading
import time

from common.bus import Publisher
from imu.mpu6050 import MPU6050

log = logging.getLogger("atgt.imu")


class DocImu(threading.Thread):
    """Luong doc MPU-6050. ket_qua(): (ok, nga, danh_vong, ax, thoi diem doc cuoi)."""

    def __init__(self, bus, address, axes, hz=100.0):
        super().__init__(daemon=True)
        self.bus, self.address, self.axes = bus, address, axes
        self.period = 1.0 / hz
        self._lock = threading.Lock()
        self._kq = (False, False, False, None, 0.0)
        self._chay = True

    def ket_qua(self):
        with self._lock:
            return self._kq

    def _dat(self, kq):
        with self._lock:
            self._kq = kq

    def _mo(self):
        imu = MPU6050(self.bus, self.address, self.axes)
        for lan in range(5):
            try:
                imu.calibrate()
                log.info("Da hieu chuan MPU-6050 (lan %d)", lan + 1)
                return imu
            except ValueError as e:
                log.warning("Hieu chuan chua dat (%s), thu lai", e)
                time.sleep(1.0)
        log.warning("Khong hieu chuan duoc sau 5 lan: chay voi do lech 0 (ket qua kem chinh xac hon)")
        return imu

    def run(self):
        imu = None
        while self._chay:
            try:
                if imu is None:
                    imu = self._mo()
                    log.info("Da mo MPU-6050 tren /dev/i2c-%d, dia chi 0x%02x", self.bus, self.address)
                    deadline = time.monotonic()
                nga, danh_vong, ax = imu.read_imu()
                self._dat((True, bool(nga), bool(danh_vong), float(ax), time.monotonic()))
                deadline = max(deadline + self.period, time.monotonic())
                time.sleep(max(0.0, deadline - time.monotonic()))
            except (OSError, ValueError) as e:
                log.error("Loi doc MPU-6050: %s -> thu lai sau 2 s", e)
                self._dat((False, False, False, None, time.monotonic()))
                if imu is not None:
                    try:
                        imu.close()
                    except OSError:
                        pass
                imu = None
                time.sleep(2.0)

    def dung(self):
        self._chay = False


def main():
    ap = argparse.ArgumentParser(description="Gui luong imu len bus")
    ap.add_argument("--bus", type=int, default=0, help="chi so /dev/i2c-N")
    ap.add_argument("--address", type=lambda v: int(v, 0), default=0x68)
    ap.add_argument("--axes", type=int, nargs=3, default=(1, 2, 3), help="he truc co dau, vd. 2 -1 3")
    ap.add_argument("--hz", type=float, default=20.0, help="so goi/giay (hop dong: >= 20)")
    ap.add_argument("--phanh-mps2", type=float, default=-3.5, help="ax duoi nguong nay: phanh gap")
    ap.add_argument("--but-toc-mps2", type=float, default=3.0, help="ax tren nguong nay: but toc")
    ap.add_argument("--giu-s", type=float, default=1.0, help="giu co true them bay nhieu giay")
    ap.add_argument("--het-han-doc-s", type=float, default=0.3,
                    help="qua bay nhieu giay khong doc duoc mau moi thi bao ok = false")
    args = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

    pub = Publisher("imu")
    doc = DocImu(args.bus, args.address, tuple(args.axes))
    doc.start()
    lan_cuoi = {"nga": -1e9, "phanh_gap": -1e9, "but_toc": -1e9, "danh_vong": -1e9}
    period = 1.0 / args.hz
    t_next = time.monotonic()
    log.info("Gui luong imu %.0f goi/giay", args.hz)
    try:
        while True:
            now = time.monotonic()
            ok, nga, danh_vong, ax, t_doc = doc.ket_qua()
            ok = ok and now - t_doc <= args.het_han_doc_s
            if ok:
                co = {"nga": nga, "phanh_gap": ax <= args.phanh_mps2, "but_toc": ax >= args.but_toc_mps2,
                      "danh_vong": danh_vong}
                for ten, dung in co.items():
                    if dung:
                        if now - lan_cuoi[ten] > args.giu_s:
                            log.info("Su kien %s (ax %.1f m/s2)", ten, ax)
                        lan_cuoi[ten] = now
                msg = {"ok": True, "ax_mps2": round(ax, 2)}
                msg.update({ten: now - lan_cuoi[ten] <= args.giu_s for ten in lan_cuoi})
            else:
                msg = {"ok": False, "nga": False, "phanh_gap": False, "but_toc": False, "danh_vong": False,
                       "ax_mps2": None}
            pub.send(msg)
            t_next += period
            delay = t_next - time.monotonic()
            if delay < -period:
                t_next = time.monotonic()
                delay = 0
            time.sleep(max(0.0, delay))
    except KeyboardInterrupt:
        pass
    finally:
        doc.dung()


if __name__ == "__main__":
    main()
