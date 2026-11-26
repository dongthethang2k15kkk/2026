"""Tool thu: quet BLE, tim goi quang ba cua mu, in "DA CAI / CHUA CAI" kem MAC cua mu.

Lay tu helmet/pi/ble_scanner.py (nhanh mu-bao-hiem-quang-ba tren GitHub), phan giai ma goi giu nguyen.
Dinh dang goi 8 byte: helmet/firmware/include/helmet_protocol.h.

Chay o thu muc MAIN, da bat .venv (khong can sudo):
    python3 -m helmet.tools.quet_ble                       # nhan moi mu ATGT o gan
    python3 -m helmet.tools.quet_ble --mac AA:BB:CC:DD:EE:FF   # chi nhan mu nay
Moi khi mu gui goi moi (seq doi) thi in 1 dong. Ctrl+C de dung.
"""

from __future__ import annotations

import argparse
import asyncio
import logging
from dataclasses import dataclass

from bleak import BleakScanner

COMPANY_ID = 0xFFFF
MAGIC = b"AT"
PROTOCOL_VERSION = 2
FLAG_BUCKLED = 0x01
BATTERY_UNKNOWN = 255

log = logging.getLogger("quet_ble")


@dataclass
class HelmetPacket:
    address: str
    buckled: bool
    battery: int | None  # % pin, None = chua do
    seq: int
    rssi: int


def parse(address, data, rssi):
    """Giai ma 6 byte sau company ID. Khong phai goi cua mu thi tra None.

    bleak da tach san 2 byte company ID, nen `data` bat dau tu byte 'A' 'T'.
    """
    if data is None or len(data) < 6 or data[:2] != MAGIC:
        return None
    version, flags, battery, seq = data[2], data[3], data[4], data[5]
    if version != PROTOCOL_VERSION:
        log.warning("Mu %s gui goi phien ban %d, can %d. Nap lai firmware?", address, version, PROTOCOL_VERSION)
        return None
    return HelmetPacket(
        address=address,
        buckled=bool(flags & FLAG_BUCKLED),
        battery=None if battery == BATTERY_UNKNOWN else battery,
        seq=seq,
        rssi=rssi,
    )


async def quet(mac):
    last_seq = {}  # MAC -> seq gan nhat, chi in khi co goi moi

    def on_adv(device, adv):
        pkt = parse(device.address, adv.manufacturer_data.get(COMPANY_ID), adv.rssi)
        if pkt is None:
            return
        if mac and device.address.upper() != mac:
            return  # mu cua xe khac
        if last_seq.get(pkt.address) == pkt.seq:
            return
        last_seq[pkt.address] = pkt.seq
        log.info("Mu %s: %s, pin %s, seq=%d, song %d dBm",
                 pkt.address, "DA CAI" if pkt.buckled else "CHUA CAI",
                 "chua do" if pkt.battery is None else f"{pkt.battery}%", pkt.seq, pkt.rssi)

    if mac is None:
        log.warning("Chua truyen --mac: dang nhan MOI mu ATGT o gan")
    scanner = BleakScanner(detection_callback=on_adv)
    await scanner.start()
    log.info("Dang quet... cai/thao quai de thu. Ctrl+C de dung.")
    try:
        await asyncio.Event().wait()  # cho mai
    finally:
        await scanner.stop()


def main():
    ap = argparse.ArgumentParser(description="Quet BLE, in trang thai quai mu ATGT")
    ap.add_argument("--mac", help="MAC cua mu, vi du AA:BB:CC:DD:EE:FF (bo trong = nhan moi mu)")
    args = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    try:
        asyncio.run(quet(args.mac.upper() if args.mac else None))
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
