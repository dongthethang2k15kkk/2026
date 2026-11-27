"""Nghe goi quang ba BLE cua mu (firmware helmet/firmware), gui luong helmet (cong 5603) deu 5 goi/giay.
Hop dong: helmet/hop_dong.py, helmet/README.md. Giai ma goi BLE dung chung voi helmet/tools/quet_ble.py.

Chay o thu muc MAIN, da bat .venv:
    python3 -m helmet.helmet_receiver --mac AA:BB:CC:DD:EE:FF    # chi nhan mu cua xe minh
    python3 -m helmet.helmet_receiver                            # nhan moi mu ATGT (chi de thu)
Tren xe: helmet/chay_xe.sh (systemd: helmet/helmet.service).

Firmware mu ngu sau: dang cai quai thi thuc moi 10 s (2 phut dau) roi moi 5 phut; thao quai thi gui
1 goi roi ngu han. Nen:
  - chua nhan goi nao: ok = false (khong biet);
  - goi cuoi "da cai" va qua --mat-sau-s (330 s) khong co goi moi: ok = false (mat mu / het pin);
  - goi cuoi "chua cai": ok = true, cai_quai = false cho toi khi co goi moi;
  - Bluetooth cua Pi loi (khong quet duoc): ok = false, cu 3 s thu lai.
"""
import argparse
import asyncio
import logging
import time

from bleak import BleakScanner

from common.bus import Publisher
from helmet.tools.quet_ble import COMPANY_ID, parse

log = logging.getLogger("atgt.helmet")


class TrangThaiMu:
    def __init__(self, mac):
        self.mac = mac
        self.t = None        # time.monotonic() cua goi cuoi
        self.cai = None
        self.pin = None
        self.seq = None
        self.dang_quet = False

    def nhan(self, device, adv):
        pkt = parse(device.address, adv.manufacturer_data.get(COMPANY_ID), adv.rssi)
        if pkt is None or (self.mac and device.address.upper() != self.mac):
            return
        if pkt.seq != self.seq or pkt.buckled != self.cai:
            log.info("Mu %s: %s, pin %s, seq %d, song %d dBm", pkt.address, "DA CAI" if pkt.buckled else "CHUA CAI",
                     "chua do" if pkt.battery is None else f"{pkt.battery}%", pkt.seq, pkt.rssi)
        self.t = time.monotonic()
        self.cai = pkt.buckled
        self.pin = pkt.battery
        self.seq = pkt.seq

    def goi(self, now, mat_sau_s):
        tuoi = round(now - self.t, 1) if self.t is not None else None
        biet = self.dang_quet and self.t is not None and (not self.cai or now - self.t <= mat_sau_s)
        if not biet:
            return {"ok": False, "cai_quai": None, "pin_phan_tram": None, "tuoi_goi_s": tuoi}
        return {"ok": True, "cai_quai": self.cai, "pin_phan_tram": self.pin, "tuoi_goi_s": tuoi}


async def giu_quet(tt):
    """Chay BleakScanner; loi (Bluetooth tat, BlueZ khoi dong lai) thi thu lai."""
    while True:
        scanner = BleakScanner(detection_callback=tt.nhan)
        try:
            await scanner.start()
            tt.dang_quet = True
            log.info("Dang quet BLE")
            while True:  # BleakScanner khong bao loi giua chung; kiem tra dinh ky bang cach ngu
                await asyncio.sleep(3600)
        except asyncio.CancelledError:
            raise
        except Exception as e:  # bleak nem nhieu loai loi tuy backend
            log.error("Khong quet duoc BLE: %s -> thu lai sau 3 s", e)
        finally:
            tt.dang_quet = False
            try:
                await scanner.stop()
            except Exception:
                pass
        await asyncio.sleep(3.0)


async def chay(args):
    pub = Publisher("helmet")
    tt = TrangThaiMu(args.mac.upper() if args.mac else None)
    if tt.mac is None:
        log.warning("Chua truyen --mac: nhan MOI mu ATGT o gan (chi dung khi thu)")
    quet = asyncio.ensure_future(giu_quet(tt))
    period = 1.0 / args.hz
    t_next = time.monotonic()
    try:
        while True:
            pub.send(tt.goi(time.monotonic(), args.mat_sau_s))
            t_next += period
            delay = t_next - time.monotonic()
            if delay < -period:
                t_next = time.monotonic()
                delay = 0
            await asyncio.sleep(max(0.0, delay))
    finally:
        quet.cancel()


def main():
    ap = argparse.ArgumentParser(description="Nhan BLE tu mu, gui luong helmet len bus")
    ap.add_argument("--mac", help="MAC cua mu xe minh (xem bang: python3 -m helmet.tools.quet_ble)")
    ap.add_argument("--hz", type=float, default=5.0, help="so goi/giay (hop dong: >= 5)")
    ap.add_argument("--mat-sau-s", type=float, default=330.0,
                    help="dang cai ma qua bay nhieu giay khong co goi moi thi coi la mat mu (firmware thuc moi 300 s)")
    args = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    try:
        asyncio.run(chay(args))
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
