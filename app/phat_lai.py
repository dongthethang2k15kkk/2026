"""Ghi lai moi goi tren bus thanh ban ghi, va phat lai ban ghi (trinh dien khong can chay xe).

Chay o thu muc MAIN, da bat .venv:
    python3 -m app.phat_lai ghi saigon                 # ghi toi khi Ctrl+C -> data/ban_ghi/saigon.jsonl
    python3 -m app.phat_lai ghi saigon --giay 120      # ghi 120 giay
    python3 -m app.phat_lai phat saigon                # phat lai dung nhip
    python3 -m app.phat_lai phat saigon --lap --gps-gia   # lap lai mai; GPS gia lap doc mot tuyen pho
    python3 -m app.phat_lai danh_sach

Phat lai gui qua common.bus.Publisher nen goi cung bi kiem hop dong nhu goi that. Trong luc phat, luong
app_phat_lai (cong 5607) bao cho app hien chu "PHAT LAI". KHONG phat lai khi cac module that dang chay
(goi se tron lan): tat chung truoc (sudo systemctl stop atgt-vision ...).
"""
import argparse
import json
import logging
import math
import os
import time

from common import hop_dong
from common.bus import Publisher, Subscriber

log = logging.getLogger("atgt.app")
THU_MUC = os.path.join(hop_dong.MAIN, "data", "ban_ghi")
CHUNG = ("v", "src", "seq", "t")

# Tuyen pho gia lap (GPS gia): mot doan duong o TP.HCM, chi de ve ban do khi trinh dien
TUYEN_GIA = [(10.78665, 106.68800), (10.78450, 106.69100), (10.78260, 106.69360), (10.78050, 106.69640),
             (10.77870, 106.69900), (10.77660, 106.70180), (10.77450, 106.70460)]


def duong_dan(ten):
    if not ten.replace("_", "").replace("-", "").isalnum():
        raise SystemExit("Ten ban ghi chi gom chu, so, _ va -")
    return os.path.join(THU_MUC, ten + ".jsonl")


def ghi(args):
    os.makedirs(THU_MUC, exist_ok=True)
    luong = [s for s in sorted(hop_dong.tat_ca()) if not s.startswith("app")]
    subs = {s: Subscriber(s) for s in luong}
    t0 = time.monotonic()
    n = 0
    with open(duong_dan(args.ten), "w", encoding="utf-8") as f:
        log.info("Ghi %s vao %s (Ctrl+C de dung)", ", ".join(luong), duong_dan(args.ten))
        try:
            while args.giay <= 0 or time.monotonic() - t0 < args.giay:
                for s, sub in subs.items():
                    m = sub.recv(timeout=0)
                    if m is not None:
                        f.write(json.dumps({"dt": round(time.monotonic() - t0, 3), "src": s, "goi": m},
                                           ensure_ascii=False, separators=(",", ":")) + "\n")
                        n += 1
                time.sleep(0.005)
        except KeyboardInterrupt:
            pass
    log.info("Da ghi %d goi trong %.0f s", n, time.monotonic() - t0)


class GpsGia:
    """Diem chay deu doc TUYEN_GIA (di roi quay lai), toc do kmh."""

    def __init__(self, kmh=22.0):
        self.kmh = kmh
        self.doan = []
        for a, b in zip(TUYEN_GIA, TUYEN_GIA[1:]):
            dy = (b[0] - a[0]) * 111320.0
            dx = (b[1] - a[1]) * 111320.0 * math.cos(math.radians(a[0]))
            self.doan.append((a, b, math.hypot(dx, dy)))
        self.dai = sum(d[2] for d in self.doan)

    def goi(self, giay):
        s = (giay * self.kmh / 3.6) % (2 * self.dai)
        if s > self.dai:
            s = 2 * self.dai - s
        for a, b, d in self.doan:
            if s <= d:
                k = s / d if d else 0
                return {"ok": True, "lat": round(a[0] + k * (b[0] - a[0]), 6), "lng": round(a[1] + k * (b[1] - a[1]), 6),
                        "toc_do_kmh": self.kmh, "tuoi_fix_s": 0.2}
            s -= d
        return {"ok": True, "lat": TUYEN_GIA[-1][0], "lng": TUYEN_GIA[-1][1], "toc_do_kmh": self.kmh, "tuoi_fix_s": 0.2}


def phat(args):
    with open(duong_dan(args.ten), encoding="utf-8") as f:
        recs = [json.loads(d) for d in f if d.strip()]
    if not recs:
        raise SystemExit("Ban ghi rong")
    co_gps_that = any(r["src"] == "gps" and r["goi"].get("ok") for r in recs)
    gps_gia = args.gps_gia or False
    if gps_gia:
        recs = [r for r in recs if r["src"] != "gps"]
    elif not co_gps_that:
        log.warning("Ban ghi khong co GPS that: ban do se trong. Them --gps-gia de gia lap duong di")
    pubs = {}
    bao = Publisher("app_phat_lai")
    gps = GpsGia(args.kmh) if gps_gia else None
    gps_pub = Publisher("gps") if gps_gia else None
    dai = recs[-1]["dt"]
    vong = 0
    log.info("Phat %s: %d goi, %.0f s%s", args.ten, len(recs), dai, ", GPS gia" if gps_gia else "")
    try:
        while True:
            t0 = time.monotonic()
            t_bao = t_gps = 0.0
            for r in recs:
                while True:  # cho toi luc cua goi nay; trong luc cho van gui luong bao + GPS gia deu nhip
                    now = time.monotonic() - t0
                    if now >= t_bao:
                        bao.send({"ok": True, "ban_ghi": args.ten, "tien_do": round(min(now / max(dai, 1e-3), 1.0), 3),
                                  "gps_gia": gps_gia})
                        t_bao = now + 0.5
                    if gps and now >= t_gps:
                        gps_pub.send(gps.goi(vong * dai + now))
                        t_gps = now + 0.2
                    cho = r["dt"] - now
                    if cho <= 0:
                        break
                    time.sleep(min(cho, 0.05))
                src = r["src"]
                if src not in pubs:
                    pubs[src] = Publisher(src)
                pubs[src].send({k: v for k, v in r["goi"].items() if k not in CHUNG})
            vong += 1
            if not args.lap:
                break
    except KeyboardInterrupt:
        pass
    log.info("Xong phat lai")


def danh_sach(_args):
    if not os.path.isdir(THU_MUC):
        print("(chua co ban ghi)")
        return
    for ten in sorted(os.listdir(THU_MUC)):
        if ten.endswith(".jsonl"):
            with open(os.path.join(THU_MUC, ten), encoding="utf-8") as f:
                dong = f.readlines()
            dai = json.loads(dong[-1])["dt"] if dong else 0
            print(f"{ten[:-6]:20} {len(dong):7} goi  {dai:6.0f} s")


def main():
    ap = argparse.ArgumentParser(description="Ghi / phat lai goi tin tren bus")
    sp = ap.add_subparsers(dest="lenh", required=True)
    a = sp.add_parser("ghi")
    a.add_argument("ten")
    a.add_argument("--giay", type=float, default=0, help="ghi bay nhieu giay (0: toi khi Ctrl+C)")
    a.set_defaults(ham=ghi)
    a = sp.add_parser("phat")
    a.add_argument("ten")
    a.add_argument("--lap", action="store_true", help="phat lai lien tuc")
    a.add_argument("--gps-gia", action="store_true", help="bo GPS trong ban ghi, gia lap duong di doc mot tuyen pho")
    a.add_argument("--kmh", type=float, default=22.0, help="toc do GPS gia")
    a.set_defaults(ham=phat)
    a = sp.add_parser("danh_sach")
    a.set_defaults(ham=danh_sach)
    args = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    args.ham(args)


if __name__ == "__main__":
    main()
