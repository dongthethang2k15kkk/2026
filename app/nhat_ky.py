"""Nhat ky chuyen di (giai doan 6 cua ke hoach): ghi tu goi tin tren bus, doc lai cho app.

Moi chuyen mot file data/nhat_ky/<YYYYmmdd_HHMMSS>.jsonl, moi dong mot ban ghi JSON co "loai" va "tg"
(gio that, epoch giay). Mat dien giua chung chi hong dong cuoi.

  bat_dau      mo chuyen (app khoi dong, hoac bat chia lai sau khi nguon bao sap tat)
  vi_tri       lat, lng, kmh: moi giay mot dong khi GPS co fix
  ke_xe_lon    mot lan muc canh bao >= 2 (ke / o trong vung mu xe lon): bat_dau, ket_thuc, ben, muc_max,
               lop, vung, nan_lai_s, anh, lat, lng, kmh, giu (co luc giu canh bao do xe mat dau)
  imu          su_kien (nga / phanh_gap / but_toc / danh_vong), lat, lng
  mu           cai_quai (khi doi)
  luong        luong, trang_thai, ly_do: khi suc khoe mot luong doi (de biet luc do module nao loi)
  phat_lai     ban_ghi, gps_gia: chuyen nay co du lieu phat lai (khong phai di that)
  thong_ke     giay_muc [muc 0, 1, 2, 3], giay_khong_vision: cong don, ghi lai moi 30 s va luc ket thuc
  ket_thuc     dong chuyen
"""
import json
import logging
import math
import os
import threading
import time

from common import hop_dong

log = logging.getLogger("atgt.app")

TEN_SU_KIEN_IMU = ("nga", "phanh_gap", "but_toc", "danh_vong")


def khoang_cach_m(a, b):
    """Haversine, met. a, b: (lat, lng)."""
    r = 6371000.0
    p1, p2 = math.radians(a[0]), math.radians(b[0])
    dp, dl = p2 - p1, math.radians(b[1] - a[1])
    h = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(h))


class NhatKy:
    def __init__(self, thu_muc):
        self.thu_muc = thu_muc
        os.makedirs(thu_muc, exist_ok=True)
        self._lock = threading.Lock()
        self.chuyen = None
        self._f = None
        self.gps = None
        self.t_vi_tri = 0.0
        self.tap = None                 # lan ke xe lon dang mo
        self.imu_truoc = {}
        self.mu_truoc = None
        self.luong_truoc = {}
        self.da_ghi_phat_lai = False
        self.giay_muc = [0.0, 0.0, 0.0, 0.0]
        self.giay_khong_vision = 0.0
        self.t_vision = None
        self.t_thong_ke = 0.0
        self.t_mo = 0.0
        self.xe_gan = {}                # ben -> (time.monotonic(), xe lon vua thay o ben do)

    # ------------------------------------------------------------------ ghi
    def _ghi(self, rec):
        if self._f is None:
            return
        rec = dict(rec)
        rec.setdefault("tg", round(time.time(), 3))
        self._f.write(json.dumps(rec, ensure_ascii=False, separators=(",", ":")) + "\n")
        self._f.flush()

    def mo_chuyen(self):
        with self._lock:
            if self._f is not None:
                return
            self.chuyen = time.strftime("%Y%m%d_%H%M%S")
            self._f = open(os.path.join(self.thu_muc, self.chuyen + ".jsonl"), "a", encoding="utf-8")
            self.tap = None
            self.imu_truoc, self.mu_truoc, self.luong_truoc = {}, None, {}
            self.da_ghi_phat_lai = False
            self.giay_muc, self.giay_khong_vision, self.t_vision = [0.0] * 4, 0.0, None
            self.t_mo = time.monotonic()
            self._ghi({"loai": "bat_dau"})
            log.info("Mo chuyen %s", self.chuyen)

    def dong_chuyen(self):
        with self._lock:
            if self._f is None:
                return
            self._dong_tap()
            self._ghi_thong_ke()
            self._ghi({"loai": "ket_thuc"})
            self._f.close()
            self._f = None
            log.info("Dong chuyen %s", self.chuyen)
            self.chuyen = None

    def _vi_tri_hien_tai(self):
        g = self.gps
        if g and g.get("ok") and time.monotonic() - g.get("_nhan", 0) < 3:
            return {"lat": g["lat"], "lng": g["lng"], "kmh": g["toc_do_kmh"]}
        return {"lat": None, "lng": None, "kmh": None}

    def _ghi_thong_ke(self):
        self._ghi({"loai": "thong_ke", "giay_muc": [round(x, 1) for x in self.giay_muc],
                   "giay_khong_vision": round(self.giay_khong_vision, 1)})

    # ------------------------------------------------------------------ lan ke xe lon
    def _dong_tap(self):
        if self.tap is None:
            return
        tap = self.tap
        self.tap = None
        tap.pop("_muc_xe", None)
        tap["ket_thuc"] = round(time.time(), 3)
        tap["ben"] = "hai_ben" if len(tap["ben"]) > 1 else (tap["ben"][0] if tap["ben"] else None)
        tap["loai"] = "ke_xe_lon"
        tap["tg"] = tap["bat_dau"]
        self._ghi(tap)

    def _vision(self, msg):
        now = time.monotonic()
        dt = 0.0 if self.t_vision is None else min(now - self.t_vision, 1.0)
        self.t_vision = now
        if not msg.get("ok") or msg.get("muc_trai") is None:
            self.giay_khong_vision += dt
            return
        mt, mp = msg["muc_trai"], msg["muc_phai"]
        m = max(mt, mp)
        self.giay_muc[min(max(m, 0), 3)] += dt
        # Nho xe lon vua thay o moi ben: khi canh bao len 2 nho "giu" (xe da khuat) van biet la xe nao
        for x in msg.get("xe", []):
            if x.get("lon") and x.get("vung") and x.get("ben") in ("trai", "phai", "giua"):
                for b in (("trai", "phai") if x["ben"] == "giua" else (x["ben"],)):
                    truoc = self.xe_gan.get(b)
                    if truoc is None or now - truoc[0] > 0.5 or x["muc"] >= truoc[1]["muc"]:
                        self.xe_gan[b] = (now, x)
        if m < 2:
            self._dong_tap()
            return
        ben = [b for b, lv in (("trai", mt), ("phai", mp)) if lv >= 2]
        if self.tap is None:
            self.tap = {"bat_dau": round(time.time(), 3), "ben": [], "muc_max": m, "lop": None, "vung": None,
                        "nan_lai_s": None, "anh": None, "giu": False, "id_xe": None}
            self.tap.update(self._vi_tri_hien_tai())
        tap = self.tap
        for b in ben:
            if b not in tap["ben"]:
                tap["ben"].append(b)
        tap["muc_max"] = max(tap["muc_max"], m)
        tap["giu"] = tap["giu"] or bool(msg.get("giu_trai") and mt >= 2) or bool(msg.get("giu_phai") and mp >= 2)
        if msg.get("anh_canh_bao") and not tap["anh"]:
            tap["anh"] = msg["anh_canh_bao"]
        # Xe gay canh bao: xe muc cao nhat, o ben dang canh bao (hoac ngay truoc mat)
        ung = [x for x in msg.get("xe", []) if x.get("muc", 0) >= 2 and x.get("ben") in ben + ["giua"]]
        if not ung and tap["id_xe"] is None:  # dang giu canh bao: lay xe lon vua thay ben do (<= 3 s)
            ung = [g[1] for b in ben for g in [self.xe_gan.get(b)] if g and now - g[0] <= 3.0]
        if ung:
            x = max(ung, key=lambda x: (x.get("muc", 0), x.get("nan_lai_s") or 0))
            if tap["id_xe"] is None or x.get("muc", 0) >= tap.get("_muc_xe", 0):
                tap["id_xe"], tap["lop"], tap["vung"], tap["_muc_xe"] = x["id"], x["lop"], x["vung"], x["muc"]
            if x.get("nan_lai_s") is not None:
                tap["nan_lai_s"] = round(max(tap["nan_lai_s"] or 0, x["nan_lai_s"]), 1)

    # ------------------------------------------------------------------ nhan goi
    def on_goi(self, src, msg):
        if not isinstance(msg, dict) or hop_dong.kiem(src, msg):
            return  # goi sai hop dong: khong ghi du lieu sai (suc khoe luong da ghi loi nay)
        with self._lock:
            if src == "nguon" and msg.get("ok"):
                if msg.get("sap_tat") and self._f is not None:
                    threading.Thread(target=self.dong_chuyen, daemon=True).start()
                    return
                if msg.get("chia_khoa_bat") and self._f is None:
                    threading.Thread(target=self.mo_chuyen, daemon=True).start()
                    return
            if self._f is None:
                return
            if src == "gps":
                if msg.get("ok"):
                    self.gps = dict(msg, _nhan=time.monotonic())
                    if time.monotonic() - self.t_vi_tri >= 1.0:
                        self.t_vi_tri = time.monotonic()
                        self._ghi({"loai": "vi_tri", "lat": msg["lat"], "lng": msg["lng"], "kmh": msg["toc_do_kmh"]})
            elif src == "vision":
                self._vision(msg)
            elif src == "imu" and msg.get("ok"):
                for ten in TEN_SU_KIEN_IMU:
                    if msg.get(ten) and not self.imu_truoc.get(ten):
                        self._ghi(dict({"loai": "imu", "su_kien": ten}, **self._vi_tri_hien_tai()))
                    self.imu_truoc[ten] = msg.get(ten)
            elif src == "helmet" and msg.get("ok"):
                if msg.get("cai_quai") != self.mu_truoc:
                    self.mu_truoc = msg.get("cai_quai")
                    self._ghi({"loai": "mu", "cai_quai": self.mu_truoc})
            elif src == "app_phat_lai" and not self.da_ghi_phat_lai:
                self.da_ghi_phat_lai = True
                self._ghi({"loai": "phat_lai", "ban_ghi": msg.get("ban_ghi"), "gps_gia": msg.get("gps_gia")})
            if time.monotonic() - self.t_thong_ke >= 30:
                self.t_thong_ke = time.monotonic()
                self._ghi_thong_ke()

    def cap_nhat_suc_khoe(self, suc_khoe):
        """Goi dinh ky (moi giay): ghi lai khi trang thai mot luong doi."""
        with self._lock:
            # 5 s dau chuyen: cac module vua bat chua kip gui goi, khong ghi thanh loi
            if self._f is None or time.monotonic() - self.t_mo < 5.0:
                return
            for s in suc_khoe:
                if s["luong"].startswith("app"):
                    continue
                tt = s["trang_thai"]
                if self.luong_truoc.get(s["luong"]) != tt:
                    self.luong_truoc[s["luong"]] = tt
                    self._ghi({"loai": "luong", "luong": s["luong"], "trang_thai": tt, "ly_do": s["ly_do"]})

    # ------------------------------------------------------------------ doc lai
    def _doc(self, chuyen):
        if not chuyen.replace("_", "").isdigit():
            return None
        duong = os.path.join(self.thu_muc, chuyen + ".jsonl")
        try:
            with open(duong, encoding="utf-8") as f:
                out = []
                for dong in f:
                    try:
                        out.append(json.loads(dong))
                    except ValueError:
                        pass  # dong cuoi do dang (mat dien)
                return out
        except OSError:
            return None

    @staticmethod
    def tom_tat(chuyen, recs):
        vi_tri = [(r["lat"], r["lng"]) for r in recs if r.get("loai") == "vi_tri" and r.get("lat") is not None]
        km = sum(khoang_cach_m(a, b) for a, b in zip(vi_tri, vi_tri[1:])) / 1000.0
        ke = [r for r in recs if r.get("loai") == "ke_xe_lon"]
        imu = [r for r in recs if r.get("loai") == "imu"]
        tk = ([r for r in recs if r.get("loai") == "thong_ke"] or [{}])[-1]
        giay_muc = tk.get("giay_muc", [0, 0, 0, 0])
        tg = [r["tg"] for r in recs if "tg" in r]
        phat_lai = next((r for r in recs if r.get("loai") == "phat_lai"), None)
        # Diem an toan (thu nghiem): tru theo so lan ke xe lon, muc 3, su kien IMU, thoi gian o muc >= 2
        diem = 100.0
        diem -= sum(12 if r.get("muc_max", 2) >= 3 else 6 for r in ke)
        diem -= sum(10 if r.get("su_kien") == "nga" else 3 for r in imu if r.get("su_kien") != "but_toc")
        diem -= min(20.0, 0.5 * (giay_muc[2] + giay_muc[3]))
        return {
            "id": chuyen, "bat_dau": min(tg) if tg else None, "ket_thuc": max(tg) if tg else None,
            "da_ket_thuc": any(r.get("loai") == "ket_thuc" for r in recs),
            "quang_duong_km": round(km, 2), "so_lan_ke": len(ke), "so_muc3": sum(1 for r in ke if r.get("muc_max", 0) >= 3),
            "so_su_kien_imu": len(imu), "giay_muc": giay_muc, "giay_khong_vision": tk.get("giay_khong_vision", 0),
            "co_gps": bool(vi_tri), "phat_lai": phat_lai is not None,
            "gps_gia": bool(phat_lai and phat_lai.get("gps_gia")),
            "diem": int(round(max(0.0, min(100.0, diem)))),
        }

    def danh_sach(self):
        out = []
        for ten in sorted(os.listdir(self.thu_muc), reverse=True):
            if not ten.endswith(".jsonl"):
                continue
            chuyen = ten[:-6]
            recs = self._doc(chuyen)
            if not recs:
                continue
            tt = self.tom_tat(chuyen, recs)
            dang_chay = chuyen == self.chuyen
            # An chuyen rong (bat app vai giay roi tat, khong co du lieu)
            if not dang_chay and not tt["co_gps"] and tt["so_lan_ke"] == 0 and sum(tt["giay_muc"]) < 5:
                continue
            tt["dang_chay"] = dang_chay
            out.append(tt)
        return out

    def chi_tiet(self, chuyen):
        recs = self._doc(chuyen)
        if recs is None:
            return None
        return {
            "tom_tat": dict(self.tom_tat(chuyen, recs), dang_chay=chuyen == self.chuyen),
            "duong_di": [[r["lat"], r["lng"]] for r in recs if r.get("loai") == "vi_tri" and r.get("lat") is not None],
            "su_kien": [r for r in recs if r.get("loai") in ("ke_xe_lon", "imu", "mu")],
            "luong": [r for r in recs if r.get("loai") == "luong"],
        }
