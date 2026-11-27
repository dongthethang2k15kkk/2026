"""Gui luong gps (cong 5602) deu 5 goi/giay, lay tu GPSWorker (gps/gps.py). Hop dong: gps/hop_dong.py, gps/README.md.

Chay o thu muc MAIN, da bat .venv:
    python3 -m gps.gps_gui                       # /dev/ttyS7, 9600 baud
    python3 -m gps.gps_gui --port /dev/ttyS7 --baud 9600
Tren xe: gps/chay_xe.sh (systemd: gps/gps.service).

Khong mo duoc cong / chua fix / mat day: van gui deu voi ok = false, va cu 5 s thu mo lai cong.
"""
import argparse
import logging
import time

from common.bus import Publisher
from gps.gps import GPSWorker

log = logging.getLogger("atgt.gps")


def dung_goi(d, now):
    """Goi tin theo hop dong tu GPSData (hoac None khi chua mo duoc cong)."""
    if d is None:
        return {"ok": False, "lat": None, "lng": None, "toc_do_kmh": None, "tuoi_fix_s": None}
    tuoi = round(now - d["last_update"], 2) if d["last_update"] > 0 else None
    if d["valid"]:
        return {"ok": True, "lat": d["lat"], "lng": d["lng"], "toc_do_kmh": d["current_speed"], "tuoi_fix_s": tuoi}
    # Mat fix: giu vi tri cuoi (neu da tung co), toc do null
    return {"ok": False, "lat": d["lat"], "lng": d["lng"], "toc_do_kmh": None, "tuoi_fix_s": tuoi}


def main():
    ap = argparse.ArgumentParser(description="Gui luong gps len bus")
    ap.add_argument("--port", default="/dev/ttyS7", help="cong UART cua NEO-6M (UART7: chan 8 TX, chan 10 RX)")
    ap.add_argument("--baud", type=int, default=9600)
    ap.add_argument("--hz", type=float, default=5.0, help="so goi/giay (hop dong: >= 5)")
    args = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

    pub = Publisher("gps")
    gps = GPSWorker(port=args.port, baudrate=args.baud)
    started = gps.start()
    next_try = time.monotonic() + 5.0
    period = 1.0 / args.hz
    t_next = time.monotonic()
    was_ok = None
    log.info("Gui luong gps %.0f goi/giay tu %s", args.hz, args.port)
    try:
        while True:
            now = time.monotonic()
            if not started and now >= next_try:
                started = gps.start()
                next_try = now + 5.0
            msg = dung_goi(gps.get_latest_data() if started else None, now)
            if msg["ok"] != was_ok:
                log.info("GPS %s", "co fix" if msg["ok"] else "KHONG co fix / mat cong")
                was_ok = msg["ok"]
            pub.send(msg)
            # Giu nhip bang monotonic, khong cong don sleep (quytac.md muc 5)
            t_next += period
            delay = t_next - time.monotonic()
            if delay < -period:  # bi tre qua mot nhip (may ban): bat lai nhip, khong gui don
                t_next = time.monotonic()
                delay = 0
            time.sleep(max(0.0, delay))
    except KeyboardInterrupt:
        pass
    finally:
        if started:
            gps.stop()


if __name__ == "__main__":
    main()
