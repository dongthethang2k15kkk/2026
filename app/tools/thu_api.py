"""Thu API dang nhap + phan quyen cua app tren mot CSDL tam (khong dong vao data/hoc_tu_duong.db).

Chay o thu muc MAIN, da bat .venv:
    python3 -m app.tools.thu_api
Tu bat app o cong 8099 voi CSDL data/thu/thu_api.db (xoa truoc khi chay), chay cac kich ban, in DAT / KHONG DAT.
"""
import http.cookiejar
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request

CONG = 8099
DB = "data/thu/thu_api.db"
loi = []


class May:
    """Mot "trinh duyet": giu cookie rieng."""

    def __init__(self):
        self.op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))

    def goi(self, path, body=None, header=True):
        req = urllib.request.Request(f"http://127.0.0.1:{CONG}{path}", method="GET" if body is None else "POST",
                                     data=None if body is None else json.dumps(body).encode())
        if body is not None:
            req.add_header("Content-Type", "application/json")
            if header:
                req.add_header("X-HTD", "1")
        try:
            with self.op.open(req, timeout=5) as r:
                return r.status, json.loads(r.read() or b"{}")
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read() or b"{}")


def kiem(ten, dung):
    print(("DAT       " if dung else "KHONG DAT ") + ten)
    if not dung:
        loi.append(ten)


def main():
    os.makedirs(os.path.dirname(DB), exist_ok=True)
    for f in (DB, DB + "-wal", DB + "-shm", os.path.join(os.path.dirname(DB), "tai_khoan_demo.txt")):
        if os.path.exists(f):
            os.remove(f)
    app = subprocess.Popen([sys.executable, "-m", "app.app", "--cong", str(CONG), "--nghe", "127.0.0.1", "--csdl", DB,
                            "--nhat-ky", "data/thu/khong_co"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(50):
            try:
                urllib.request.urlopen(f"http://127.0.0.1:{CONG}/", timeout=1)
                break
            except OSError:
                time.sleep(0.2)
        mk = {}
        with open(os.path.join(os.path.dirname(DB), "tai_khoan_demo.txt"), encoding="utf-8") as f:
            for dong in f:
                m = re.match(r"(\w+)\s+(\S+)\s+(\S+)", dong)
                if m and not dong.startswith("#"):
                    mk[m.group(2)] = m.group(3)
        hs, ph, qt, la = May(), May(), May(), May()

        kiem("chua dang nhap -> 401", la.goi("/api/toi")[0] == 401)
        kiem("sai mat khau -> 400", la.goi("/api/dang_nhap", {"ten": "an", "mat_khau": "sai"})[0] == 400)
        kiem("POST thieu X-HTD -> 403", la.goi("/api/dang_nhap", {"ten": "an", "mat_khau": mk["an"]}, header=False)[0] == 403)
        for m_, ten in ((hs, "an"), (ph, "me_an"), (qt, "quantri")):
            kiem(f"dang nhap {ten}", m_.goi("/api/dang_nhap", {"ten": ten, "mat_khau": mk[ten]})[0] == 200)
        s, toi = hs.goi("/api/toi")
        kiem("hoc sinh la chu kit", s == 200 and toi["chu_kit"])
        hs_id = toi["nguoi"]["id"]

        kiem("phu huynh chua lien ket: xem chuyen -> 403", ph.goi(f"/api/chuyen?hs={hs_id}")[0] == 403)
        kiem("phu huynh: radar truc tiep -> 403", ph.goi("/api/truc_tiep")[0] == 403)
        kiem("quan tri: xem chuyen -> 403", qt.goi("/api/chuyen")[0] == 403)
        kiem("quan tri: xem thiet bi -> 200", qt.goi("/api/suc_khoe")[0] == 200)
        kiem("hoc sinh: trang quan tri -> 403", hs.goi("/api/qt/nguoi_dung")[0] == 403)

        s, r = hs.goi("/api/lien_ket/ma", {})
        kiem("hoc sinh tao ma 6 so", s == 200 and len(r["ma"]) == 6)
        kiem("phu huynh nhap ma sai -> 400", ph.goi("/api/lien_ket/nhap_ma", {"ma": "000000" if r["ma"] != "000000" else "111111"})[0] == 400)
        s, lk = ph.goi("/api/lien_ket/nhap_ma", {"ma": r["ma"]})
        kiem("phu huynh nhap ma dung", s == 200)
        kiem("ma chi dung mot lan", ph.goi("/api/lien_ket/nhap_ma", {"ma": r["ma"]})[0] == 400)
        kiem("lien ket cho: van chua xem duoc chuyen", ph.goi(f"/api/chuyen?hs={hs_id}")[0] == 403)
        kiem("phu huynh khong tu dong y duoc", ph.goi(f"/api/lien_ket/{lk['id']}/dong_y", {"quyen": {}})[0] == 403)
        kiem("hoc sinh dong y (tat quyen hoc tap)",
             hs.goi(f"/api/lien_ket/{lk['id']}/dong_y", {"quyen": {"q_vi_tri": True, "q_lich_su": True, "q_canh_bao": True, "q_hoc_tap": False}})[0] == 200)
        kiem("phu huynh xem chuyen -> 200", ph.goi(f"/api/chuyen?hs={hs_id}")[0] == 200)
        kiem("phu huynh xem hoc tap (da tat) -> 403", ph.goi(f"/api/hoc/thong_ke?hs={hs_id}")[0] == 403)
        kiem("hoc sinh mo quyen hoc tap", hs.goi(f"/api/lien_ket/{lk['id']}/quyen", {"quyen": "q_hoc_tap", "bat": True})[0] == 200)
        hs.goi("/api/hoc/tra_loi", {"cau": "chung0", "nhom": "chung", "dung": True})
        s, tk = ph.goi(f"/api/hoc/thong_ke?hs={hs_id}")
        kiem("phu huynh thay ket qua on tap", s == 200 and tk["tong"] == 1 and tk["dung"] == 1)
        kiem("quyen sai ten bi tu choi", hs.goi(f"/api/lien_ket/{lk['id']}/quyen", {"quyen": "mat_khau", "bat": True})[0] == 400)
        kiem("hoc sinh tat vi tri", hs.goi(f"/api/lien_ket/{lk['id']}/quyen", {"quyen": "q_vi_tri", "bat": False})[0] == 200)
        kiem("phu huynh xem vi tri (da tat) -> 403", ph.goi(f"/api/ph/vi_tri?hs={hs_id}")[0] == 403)
        s, tb = ph.goi("/api/thong_bao")
        kiem("phu huynh nhan thong bao doi quyen", s == 200 and any("tắt quyền" in t["noi_dung"] for t in tb))
        s, toi = hs.goi("/api/toi")
        kiem("hoc sinh thay ai dang xem gi", toi["nguoi_xem"]["q_lich_su"] == ["Trần Thị Hoa"] and toi["nguoi_xem"]["q_vi_tri"] == [])

        s, r = qt.goi("/api/qt/nguoi_dung", {"ten": "binh", "vai_tro": "hoc_sinh", "ho_ten": "Lê Bình", "mat_khau": "matkhau1"})
        kiem("quan tri tao tai khoan", s == 200)
        b = May()
        kiem("tai khoan moi dang nhap duoc", b.goi("/api/dang_nhap", {"ten": "binh", "mat_khau": "matkhau1"})[0] == 200)
        kiem("hoc sinh khong gan kit: radar -> 403", b.goi("/api/truc_tiep")[0] == 403)
        kiem("hoc sinh khac khong xem duoc cua an", b.goi(f"/api/chuyen?hs={hs_id}")[0] == 403)
        qt.goi(f"/api/qt/nguoi_dung/{r['id']}/khoa", {"khoa": True})
        kiem("bi khoa: phien cu mat hieu luc", b.goi("/api/toi")[0] == 401)

        kiem("phu huynh huy lien ket", ph.goi(f"/api/lien_ket/{lk['id']}/huy", {})[0] == 200)
        kiem("huy roi: het quyen", ph.goi(f"/api/chuyen?hs={hs_id}")[0] == 403)
        kiem("dang xuat", hs.goi("/api/dang_xuat", {})[0] == 200 and hs.goi("/api/toi")[0] == 401)
    finally:
        app.terminate()
        app.wait(5)
    print(f"\n{'DAT HET' if not loi else f'KHONG DAT {len(loi)} muc'}")
    sys.exit(1 if loi else 0)


if __name__ == "__main__":
    main()
