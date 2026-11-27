"""Tai san o ban do OpenStreetMap cho khu vuc demo vao data/ban_do (Pi con mang), de luc demo khong co Internet
ban do van hien. App cung tu tai o nao chua co khi co mang; cong cu nay chi de "nap truoc".

Chay o thu muc MAIN, da bat .venv:
    python3 -m app.tools.tai_ban_do                                   # quanh tuyen GPS gia lap (app/phat_lai.py)
    python3 -m app.tools.tai_ban_do --tam 21.0050,105.8430 --ban-kinh-km 1.5   # quanh mot diem (vd. truong)

Theo chinh sach su dung o ban do cua OpenStreetMap: khong tai hang loat. Gioi han mac dinh 600 o, 2 o/giay,
zoom 13-17, o da co thi bo qua.
"""
import argparse
import math
import os
import time
import urllib.request

from app.phat_lai import TUYEN_GIA

UA = "HocTuDuong-ATGT2026/1.0 (bo kit an toan giao thong; nap truoc ban do demo)"


def o_cua(lat, lng, z):
    n = 2 ** z
    x = int((lng + 180) / 360 * n)
    y = int((1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * n)
    return x, y


def main():
    ap = argparse.ArgumentParser(description="Nap truoc o ban do cho khu vuc demo")
    ap.add_argument("--tam", help="lat,lng tam khu vuc (bo trong: quanh tuyen GPS gia lap)")
    ap.add_argument("--ban-kinh-km", type=float, default=1.0)
    ap.add_argument("--zoom", default="13-17", help="khoang zoom, vd. 13-17")
    ap.add_argument("--toi-da", type=int, default=600, help="so o toi da")
    ap.add_argument("--thu-muc", default="data/ban_do")
    a = ap.parse_args()
    if a.tam:
        lat, lng = map(float, a.tam.split(","))
        d_lat = a.ban_kinh_km / 111.32
        d_lng = a.ban_kinh_km / (111.32 * math.cos(math.radians(lat)))
        bien = (lat - d_lat, lng - d_lng, lat + d_lat, lng + d_lng)
    else:
        lats, lngs = [p[0] for p in TUYEN_GIA], [p[1] for p in TUYEN_GIA]
        bien = (min(lats) - 0.004, min(lngs) - 0.004, max(lats) + 0.004, max(lngs) + 0.004)
    z0, z1 = map(int, a.zoom.split("-"))
    can = []
    for z in range(z0, z1 + 1):
        x0, y1 = o_cua(bien[0], bien[1], z)
        x1, y0 = o_cua(bien[2], bien[3], z)
        can += [(z, x, y) for x in range(x0, x1 + 1) for y in range(y0, y1 + 1)]
    if len(can) > a.toi_da:
        raise SystemExit(f"Can {len(can)} o, vuot --toi-da {a.toi_da}. Thu nho --ban-kinh-km hoac --zoom.")
    moi = loi = 0
    for z, x, y in can:
        duong = os.path.join(a.thu_muc, str(z), str(x), f"{y}.png")
        if os.path.exists(duong):
            continue
        try:
            req = urllib.request.Request(f"https://tile.openstreetmap.org/{z}/{x}/{y}.png", headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=10) as r:
                data = r.read()
            os.makedirs(os.path.dirname(duong), exist_ok=True)
            with open(duong + ".tam", "wb") as f:
                f.write(data)
            os.replace(duong + ".tam", duong)
            moi += 1
        except OSError as e:
            loi += 1
            print(f"Loi {z}/{x}/{y}: {e}")
        time.sleep(0.5)
    print(f"{len(can)} o trong khu vuc: tai moi {moi}, da co {len(can) - moi - loi}, loi {loi}")


if __name__ == "__main__":
    main()
