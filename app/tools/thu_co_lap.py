"""Thu co lap loi: mot module chet / cam bien chua cam thi chi module do bao loi, dung phan (quytac.md muc 5a),
cac module khac, output va app van chay.

Chay o thu muc MAIN, da bat .venv, KHI KHONG CO MODULE THAT NAO DANG CHAY (tat systemd, phat lai truoc):
    python3 -m app.tools.thu_co_lap
Tu bat: phat lai 'saigon' (vision + GPS gia), output (khong bat chan nao), imu, helmet, va mot app thu o cong 8098
voi CSDL tam data/thu/co_lap.db. Ket thuc thi tat het nhung gi minh da bat.
"""
import http.cookiejar
import json
import os
import re
import signal
import subprocess
import sys
import time
import urllib.request

from common.bus import Subscriber

CONG = 8098
DB = "data/thu/co_lap.db"
PY = sys.executable
loi = []


def kiem(ten, dung):
    print(("  DAT       " if dung else "  KHONG DAT ") + ten)
    if not dung:
        loi.append(ten)


def bat(*lenh):
    return subprocess.Popen([PY, "-m", *lenh], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)


def tat(p):
    if p and p.poll() is None:
        os.killpg(p.pid, signal.SIGKILL)  # chet dot ngot, nhu module bi crash
        p.wait(5)


def main():
    os.makedirs("data/thu", exist_ok=True)
    for f in (DB, DB + "-wal", DB + "-shm", "data/thu/tai_khoan_demo.txt"):
        if os.path.exists(f):
            os.remove(f)
    p = {
        "app": bat("app.app", "--cong", str(CONG), "--nghe", "127.0.0.1", "--csdl", DB, "--nhat-ky", "data/thu/khong_co"),
        "phat_lai": bat("app.phat_lai", "phat", "saigon", "--gps-gia", "--lap"),
        "output": bat("output.output", "--coi", "-1"),
        "imu": bat("imu.imu"),
        "helmet": bat("helmet.helmet_receiver"),
    }
    out_sub = Subscriber("output")
    try:
        time.sleep(4)
        mk = dict(re.findall(r"^\w+\s+(\S+)\s+(\S+)$", open("data/thu/tai_khoan_demo.txt", encoding="utf-8").read(), re.M))
        op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
        req = urllib.request.Request(f"http://127.0.0.1:{CONG}/api/dang_nhap", data=json.dumps({"ten": "quantri", "mat_khau": mk["quantri"]}).encode(),
                                     headers={"Content-Type": "application/json", "X-HTD": "1"})
        op.open(req, timeout=5)

        def suc_khoe():
            return {s["luong"]: s for s in json.loads(op.open(f"http://127.0.0.1:{CONG}/api/suc_khoe", timeout=5).read())}

        def goi_output():
            m = None
            for _ in range(30):
                m = out_sub.recv(timeout=0.2) or m
            return m

        def in_bang(sk):
            for l in ("vision", "gps", "helmet", "imu", "output", "nguon"):
                s = sk[l]
                print(f"    {l:8} {s['trang_thai']:12} {s['phan_loi'] or '':9} {s['tan_so']:5.1f}/s  {s['ly_do'][:60]}")

        print("1. Bat het (MPU-6050 va mu chua cam, nguon chua co code)")
        time.sleep(6)
        sk = suc_khoe(); in_bang(sk)
        kiem("vision, gps, output tot", all(sk[l]["trang_thai"] == "tot" for l in ("vision", "gps", "output")))
        kiem("imu: cam bien chua cam -> ok_false, phan cam bien", sk["imu"]["trang_thai"] == "ok_false" and sk["imu"]["phan_loi"] == "cam_bien")
        kiem("helmet: chua thay mu -> ok_false, phan cam bien", sk["helmet"]["trang_thai"] == "ok_false" and sk["helmet"]["phan_loi"] == "cam_bien")
        kiem("nguon: chua co chuong trinh -> mat, phan gui goi", sk["nguon"]["trang_thai"] == "mat" and sk["nguon"]["phan_loi"] == "gui_goi")
        o = goi_output()
        kiem("output van tinh den theo vision (khong phai -1)", o is not None and o["den_trai"] >= 0)

        print("2. Giet module imu (crash)")
        tat(p["imu"])
        time.sleep(3)
        sk = suc_khoe(); in_bang(sk)
        kiem("imu -> mat, phan gui goi", sk["imu"]["trang_thai"] == "mat" and sk["imu"]["phan_loi"] == "gui_goi")
        kiem("vision, gps, output khong anh huong", all(sk[l]["trang_thai"] == "tot" for l in ("vision", "gps", "output")))
        o = goi_output()
        kiem("output van gui, bao 'imu: mat luong'", o is not None and "imu: mat luong" in o["luong_loi"])

        print("3. Giet vision + gps (dung phat lai)")
        tat(p["phat_lai"])
        time.sleep(3)
        sk = suc_khoe(); in_bang(sk)
        kiem("vision, gps -> mat, phan gui goi", all(sk[l]["trang_thai"] == "mat" and sk[l]["phan_loi"] == "gui_goi" for l in ("vision", "gps")))
        kiem("output van chay", sk["output"]["trang_thai"] == "tot")
        o = goi_output()
        kiem("output bao loi den (-1), khong coi la an toan", o is not None and o["den_trai"] == -1 and o["den_phai"] == -1)

        print("4. Bat lai imu")
        p["imu"] = bat("imu.imu")
        time.sleep(4)
        sk = suc_khoe(); in_bang(sk)
        kiem("imu tu nhan lai (ok_false vi cam bien chua cam)", sk["imu"]["trang_thai"] == "ok_false")
        kiem("app van tra loi suot qua trinh", True)
    finally:
        for q in p.values():
            tat(q)
    print(f"\n{'DAT HET' if not loi else f'KHONG DAT {len(loi)} muc'}")
    sys.exit(1 if loi else 0)


if __name__ == "__main__":
    main()
