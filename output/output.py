"""Quyet dinh canh bao va bat LED guong trai/phai, coi. Gui luong output (cong 5606) 5 goi/giay.
Hop dong: output/hop_dong.py, output/README.md.

Chay o thu muc MAIN, da bat .venv:
    python3 -m output.output                           # coi o GPIO 356 (PL4, chan 7), LED chua khai bao
    python3 -m output.output --led-trai 357 --led-phai 358 --coi 356
    python3 -m output.output --coi -1                  # khong dung chan nao, chi ghi log (thu tren ban)
Tren xe: output/chay_xe.sh (systemd: output/output.service).

So GPIO la so sysfs (/sys/class/gpio/gpioN): chip PL bat dau tu 352, nen PLn = 352 + n (PL4 = 356).
Khong can sudo: /sys/class/gpio/export thuoc nhom dialout.

Nghe: vision (muc_trai, muc_phai: DA chong nhap nhay o vision), helmet (cai_quai), gps (toc_do_kmh),
imu, nguon (chi de bao luong loi). Luong mat / ok = false KHONG duoc coi la an toan:
  - vision mat: hai den chop bao loi (-1), khong bao gio hien muc 0.
  - luong nao mat thi ghi vao luong_loi trong goi output (app hien len de biet loi o module nao).
"""
import argparse
import logging
import os
import time

from common.bus import Publisher, Subscriber

log = logging.getLogger("atgt.output")

LUONG_NGHE = ("vision", "gps", "helmet", "imu", "nguon")

# (chu ky s, thoi gian bat s); None = tat, "on" = sang lien tuc
MAU_DEN = {0: None, 1: (1.0, 0.5), 2: (0.25, 0.125), 3: "on", -1: (1.0, 0.1)}
MAU_COI = {None: None, "muc2": (0.5, 0.15), "muc3": "on", "cai_quai": (3.0, 0.1)}


def theo_mau(mau, t):
    if mau is None:
        return False
    if mau == "on":
        return True
    chu_ky, bat = mau
    return (t % chu_ky) < bat


class ChanGpio:
    """Mot chan GPIO xuat qua sysfs. so < 0: khong dung (chi ghi log). Loi ghi thi ok = False, thu lai sau 5 s."""

    def __init__(self, ten, so, muc_cao_la_bat=True):
        self.ten, self.so, self.cao_bat = ten, so, muc_cao_la_bat
        self.dung = so >= 0
        self.ok = True
        self._gia_tri = None
        self._thu_lai = 0.0
        self._f = None
        if self.dung:
            self._mo()

    def _mo(self):
        duong = f"/sys/class/gpio/gpio{self.so}"
        try:
            if not os.path.exists(duong):
                with open("/sys/class/gpio/export", "w") as f:
                    f.write(str(self.so))
                for _ in range(50):  # udev can mot chut de doi quyen file
                    if os.access(f"{duong}/direction", os.W_OK):
                        break
                    time.sleep(0.02)
            with open(f"{duong}/direction", "w") as f:
                f.write("low" if self.cao_bat else "high")  # dat huong xuat va tat ngay
            self._f = open(f"{duong}/value", "w")
            self.ok = True
            self._gia_tri = False
            log.info("Chan %s: GPIO %d", self.ten, self.so)
        except OSError as e:
            self.ok = False
            self._f = None
            self._thu_lai = time.monotonic() + 5.0
            log.error("Khong mo duoc GPIO %d (%s): %s", self.so, self.ten, e)

    def dat(self, bat):
        if not self.dung or bat == self._gia_tri:
            return
        if self._f is None:
            if time.monotonic() >= self._thu_lai:
                self._mo()
            if self._f is None:
                return
        try:
            self._f.write("1" if bat == self.cao_bat else "0")
            self._f.flush()
            self._gia_tri = bat
        except OSError as e:
            log.error("Loi ghi GPIO %d (%s): %s", self.so, self.ten, e)
            self.ok = False
            self._f = None
            self._thu_lai = time.monotonic() + 5.0

    def tat_het(self):
        self.dat(False)


def quyet_dinh(msgs, mat, args):
    """msgs: {luong: goi moi nhat}; mat: {luong: True neu mat / ok false}. Tra (den_trai, den_phai, coi, luong_loi)."""
    luong_loi = []
    for src in LUONG_NGHE:
        m = msgs.get(src)
        if m is None or mat[src]:
            luong_loi.append(f"{src}: mat luong")
        elif not m.get("ok"):
            luong_loi.append(f"{src}: ok=false")

    v = msgs.get("vision")
    vision_tot = v is not None and not mat["vision"] and v.get("ok") and v.get("muc_trai") is not None
    if vision_tot:
        den = [v["muc_trai"], v["muc_phai"]]
    else:
        den = [-1, -1]  # KHONG biet tinh hinh: bao loi, khong coi la muc 0

    coi = None
    muc_max = max(den)
    if muc_max >= 3:
        coi = "muc3"
    elif muc_max == 2:
        coi = "muc2"
    else:
        h, g = msgs.get("helmet"), msgs.get("gps")
        chua_cai = h is not None and not mat["helmet"] and h.get("ok") and h.get("cai_quai") is False
        dang_chay = (g is not None and not mat["gps"] and g.get("ok") and (g.get("toc_do_kmh") or 0) >= args.chay_kmh)
        if chua_cai and dang_chay:
            coi = "cai_quai"
    return den[0], den[1], coi, luong_loi


def main():
    ap = argparse.ArgumentParser(description="Canh bao: LED guong trai/phai, coi")
    ap.add_argument("--led-trai", type=int, default=-1, help="so GPIO sysfs LED guong trai (-1: chua dau)")
    ap.add_argument("--led-phai", type=int, default=-1, help="so GPIO sysfs LED guong phai (-1: chua dau)")
    ap.add_argument("--coi", type=int, default=356, help="so GPIO sysfs coi (mac dinh PL4 = chan 7, theo mofset.py)")
    ap.add_argument("--muc-thap-la-bat", action="store_true", help="MOSFET kich muc thap (mac dinh: muc cao la bat)")
    ap.add_argument("--chay-kmh", type=float, default=5.0, help="toc do tren muc nay moi bao chua cai quai")
    ap.add_argument("--hz", type=float, default=5.0, help="so goi output/giay")
    args = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

    cao = not args.muc_thap_la_bat
    led_trai = ChanGpio("led_trai", args.led_trai, cao)
    led_phai = ChanGpio("led_phai", args.led_phai, cao)
    coi_pin = ChanGpio("coi", args.coi, cao)
    chan = (led_trai, led_phai, coi_pin)
    chan_thieu = [c.ten for c in chan if not c.dung]
    if chan_thieu:
        log.warning("Chua khai bao chan: %s (chi ghi log)", ", ".join(chan_thieu))

    subs = {src: Subscriber(src) for src in LUONG_NGHE}
    msgs = {}
    pub = Publisher("output")
    t_gui = time.monotonic()
    truoc = None
    try:
        while True:
            now = time.monotonic()
            for src, sub in subs.items():
                m = sub.recv(timeout=0)
                if m is not None:
                    msgs[src] = m
            mat = {src: subs[src].mat(msgs.get(src)) for src in LUONG_NGHE}
            den_t, den_p, coi, luong_loi = quyet_dinh(msgs, mat, args)

            led_trai.dat(theo_mau(MAU_DEN[den_t], now))
            led_phai.dat(theo_mau(MAU_DEN[den_p], now))
            coi_pin.dat(theo_mau(MAU_COI[coi], now))

            hien_tai = (den_t, den_p, coi)
            if hien_tai != truoc:
                log.info("Den trai %d, den phai %d, coi %s", den_t, den_p, coi)
                truoc = hien_tai
            if now >= t_gui:
                pub.send({"ok": all(c.ok for c in chan), "den_trai": den_t, "den_phai": den_p, "coi": coi,
                          "chan_thieu": chan_thieu, "luong_loi": luong_loi})
                t_gui += 1.0 / args.hz
                if t_gui < now:
                    t_gui = now + 1.0 / args.hz
            time.sleep(0.02)  # 50 Hz: du min cho nhay 4 Hz
    except KeyboardInterrupt:
        pass
    finally:
        for c in chan:
            c.tat_het()


if __name__ == "__main__":
    main()
