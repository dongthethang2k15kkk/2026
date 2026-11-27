"""Nhat ky chuyen di (giai doan 6 cua ke hoach kit): ghi tu goi tin tren bus vao SQLite (app/csdl.py), doc lai cho app.

Chuyen mo khi app khoi dong, hoac khi luong nguon bao bat chia lai sau khi sap tat; dong khi nguon bao sap_tat
hoac app dung. Bang dung: chuyen, diem_gps (moi giay khi GPS co fix), su_kien (ke_xe_lon: moi lan muc canh bao >= 2;
imu; mu), su_co (trang thai luong doi), thong_ke (giay o moi muc).

Ban cu ghi file data/nhat_ky/*.jsonl: lan chay dau tu nhap vao CSDL (nhap_jsonl).
"""
import json
import logging
import math
import os
import threading
import time

from app.csdl import CSDL, bay_gio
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
    def __init__(self, db: CSDL, kit_id, khi_su_kien=None):
        """khi_su_kien(chuyen_id, su_kien_dict): goi sau khi ghi ke_xe_lon / imu (de bao phu huynh)."""
        self.db = db
        self.kit_id = kit_id
        self.khi_su_kien = khi_su_kien
        self._lock = threading.RLock()
        self.chuyen = None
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

    # ------------------------------------------------------------------ mo / dong chuyen
    def mo_chuyen(self):
        with self._lock:
            if self.chuyen is not None:
                return
            cid = time.strftime("%Y%m%d_%H%M%S")
            while self.db.q1("SELECT id FROM chuyen WHERE id=?", (cid,)):
                cid += "b"
            now = bay_gio()
            self.db.x("INSERT INTO chuyen(id, kit_id, bat_dau, ket_thuc) VALUES (?,?,?,?)", (cid, self.kit_id, now, now))
            self.db.x("INSERT INTO thong_ke(chuyen_id) VALUES (?)", (cid,))
            self.chuyen = cid
            self.tap = None
            self.imu_truoc, self.mu_truoc, self.luong_truoc, self.xe_gan = {}, None, {}, {}
            self.da_ghi_phat_lai = False
            self.giay_muc, self.giay_khong_vision, self.t_vision = [0.0] * 4, 0.0, None
            self.t_mo = time.monotonic()
            log.info("Mo chuyen %s", cid)

    def dong_chuyen(self):
        with self._lock:
            if self.chuyen is None:
                return
            self._dong_tap()
            self._luu_thong_ke()
            self.db.x("UPDATE chuyen SET ket_thuc=?, da_ket_thuc=1 WHERE id=?", (bay_gio(), self.chuyen))
            log.info("Dong chuyen %s", self.chuyen)
            self.chuyen = None

    def _luu_thong_ke(self):
        g = self.giay_muc
        self.db.x("UPDATE thong_ke SET giay_muc0=?, giay_muc1=?, giay_muc2=?, giay_muc3=?, giay_khong_vision=? WHERE chuyen_id=?",
                  (round(g[0], 1), round(g[1], 1), round(g[2], 1), round(g[3], 1), round(self.giay_khong_vision, 1), self.chuyen))
        self.db.x("UPDATE chuyen SET ket_thuc=? WHERE id=?", (bay_gio(), self.chuyen))

    def _vi_tri_hien_tai(self):
        g = self.gps
        if g and g.get("ok") and time.monotonic() - g.get("_nhan", 0) < 3:
            return {"lat": g["lat"], "lng": g["lng"], "kmh": g["toc_do_kmh"]}
        return {"lat": None, "lng": None, "kmh": None}

    def _ghi_su_kien(self, sk):
        cot = ("loai", "tg", "ket_thuc", "ben", "muc_max", "lop", "vung", "nan_lai_s", "anh", "giu", "su_kien", "cai_quai",
               "lat", "lng", "kmh")
        sk = {k: sk.get(k) for k in cot}
        self.db.x(f"INSERT INTO su_kien(chuyen_id, {', '.join(cot)}) VALUES (?{', ?' * len(cot)})",
                  (self.chuyen, *[sk[k] for k in cot]))
        if self.khi_su_kien and sk["loai"] in ("ke_xe_lon", "imu"):
            cid = self.chuyen
            threading.Thread(target=self.khi_su_kien, args=(cid, sk), daemon=True).start()

    # ------------------------------------------------------------------ lan ke xe lon
    def _dong_tap(self):
        if self.tap is None:
            return
        tap = self.tap
        self.tap = None
        ben = "hai_ben" if len(tap["ben"]) > 1 else (tap["ben"][0] if tap["ben"] else None)
        self._ghi_su_kien(dict(tap, loai="ke_xe_lon", tg=tap["bat_dau"], ket_thuc=bay_gio(), ben=ben, giu=int(tap["giu"])))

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
            self.tap = {"bat_dau": bay_gio(), "ben": [], "muc_max": m, "lop": None, "vung": None,
                        "nan_lai_s": None, "anh": None, "giu": False, "id_xe": None, "_muc_xe": 0}
            self.tap.update(self._vi_tri_hien_tai())
        tap = self.tap
        for b in ben:
            if b not in tap["ben"]:
                tap["ben"].append(b)
        tap["muc_max"] = max(tap["muc_max"], m)
        tap["giu"] = tap["giu"] or bool(msg.get("giu_trai") and mt >= 2) or bool(msg.get("giu_phai") and mp >= 2)
        if msg.get("anh_canh_bao") and not tap["anh"]:
            tap["anh"] = msg["anh_canh_bao"]
        ung = [x for x in msg.get("xe", []) if x.get("muc", 0) >= 2 and x.get("ben") in ben + ["giua"]]
        if not ung and tap["id_xe"] is None:  # dang giu canh bao: lay xe lon vua thay ben do (<= 3 s)
            ung = [g[1] for b in ben for g in [self.xe_gan.get(b)] if g and now - g[0] <= 3.0]
        if ung:
            x = max(ung, key=lambda x: (x.get("muc", 0), x.get("nan_lai_s") or 0))
            if tap["id_xe"] is None or x.get("muc", 0) >= tap["_muc_xe"]:
                tap["id_xe"], tap["lop"], tap["vung"], tap["_muc_xe"] = x["id"], x["lop"], x["vung"], x.get("muc", 0)
            if x.get("nan_lai_s") is not None:
                tap["nan_lai_s"] = round(max(tap["nan_lai_s"] or 0, x["nan_lai_s"]), 1)

    # ------------------------------------------------------------------ nhan goi
    def on_goi(self, src, msg):
        if not isinstance(msg, dict) or hop_dong.kiem(src, msg):
            return  # goi sai hop dong: khong ghi du lieu sai (trang Thiet bi da bao loi nay)
        with self._lock:
            if src == "nguon" and msg.get("ok"):
                if msg.get("sap_tat") and self.chuyen is not None:
                    threading.Thread(target=self.dong_chuyen, daemon=True).start()
                    return
                if msg.get("chia_khoa_bat") and self.chuyen is None:
                    threading.Thread(target=self.mo_chuyen, daemon=True).start()
                    return
            if self.chuyen is None:
                return
            if src == "gps":
                if msg.get("ok"):
                    self.gps = dict(msg, _nhan=time.monotonic())
                    if time.monotonic() - self.t_vi_tri >= 1.0:
                        self.t_vi_tri = time.monotonic()
                        self.db.x("INSERT INTO diem_gps(chuyen_id, tg, lat, lng, kmh) VALUES (?,?,?,?,?)",
                                  (self.chuyen, bay_gio(), msg["lat"], msg["lng"], msg["toc_do_kmh"]))
            elif src == "vision":
                self._vision(msg)
            elif src == "imu" and msg.get("ok"):
                for ten in TEN_SU_KIEN_IMU:
                    if msg.get(ten) and not self.imu_truoc.get(ten):
                        self._ghi_su_kien(dict({"loai": "imu", "su_kien": ten, "tg": bay_gio()}, **self._vi_tri_hien_tai()))
                    self.imu_truoc[ten] = msg.get(ten)
            elif src == "helmet" and msg.get("ok"):
                if msg.get("cai_quai") != self.mu_truoc:
                    self.mu_truoc = msg.get("cai_quai")
                    self._ghi_su_kien({"loai": "mu", "tg": bay_gio(), "cai_quai": int(bool(self.mu_truoc))})
            elif src == "app_phat_lai" and not self.da_ghi_phat_lai:
                self.da_ghi_phat_lai = True
                self.db.x("UPDATE chuyen SET phat_lai=1, gps_gia=? WHERE id=?", (1 if msg.get("gps_gia") else 0, self.chuyen))
            if time.monotonic() - self.t_thong_ke >= 30:
                self.t_thong_ke = time.monotonic()
                self._luu_thong_ke()

    def cap_nhat_suc_khoe(self, suc_khoe):
        """Goi dinh ky (moi giay): ghi lai khi trang thai mot luong doi."""
        with self._lock:
            # 5 s dau chuyen: cac module vua bat chua kip gui goi, khong ghi thanh loi
            if self.chuyen is None or time.monotonic() - self.t_mo < 5.0:
                return
            for s in suc_khoe:
                if s["luong"].startswith("app"):
                    continue
                if self.luong_truoc.get(s["luong"]) != s["trang_thai"]:
                    self.luong_truoc[s["luong"]] = s["trang_thai"]
                    self.db.x("INSERT INTO su_co(chuyen_id, tg, luong, trang_thai, ly_do, phan) VALUES (?,?,?,?,?,?)",
                              (self.chuyen, bay_gio(), s["luong"], s["trang_thai"], s["ly_do"], s.get("phan_loi")))

    def vi_tri_truc_tiep(self):
        """Vi tri xe neu dang co chuyen va GPS moi (<= 10 s). Khong co chuyen thi khong co vi tri (muc 8)."""
        with self._lock:
            if self.chuyen is None:
                return None
            g = self.gps
            if not g or time.monotonic() - g.get("_nhan", 0) > 10:
                return {"chuyen": self.chuyen, "lat": None, "lng": None, "kmh": None}
            return {"chuyen": self.chuyen, "lat": g["lat"], "lng": g["lng"], "kmh": g["toc_do_kmh"],
                    "tuoi_s": round(time.monotonic() - g["_nhan"], 1)}

    # ------------------------------------------------------------------ doc lai
    def tom_tat(self, c):
        cid = c["id"]
        diem = self.db.q("SELECT lat, lng FROM diem_gps WHERE chuyen_id=? ORDER BY tg", (cid,))
        km = sum(khoang_cach_m((a["lat"], a["lng"]), (b["lat"], b["lng"])) for a, b in zip(diem, diem[1:])) / 1000.0
        ke = self.db.q("SELECT muc_max FROM su_kien WHERE chuyen_id=? AND loai='ke_xe_lon'", (cid,))
        imu = self.db.q("SELECT su_kien FROM su_kien WHERE chuyen_id=? AND loai='imu'", (cid,))
        tk = self.db.q1("SELECT * FROM thong_ke WHERE chuyen_id=?", (cid,)) or {}
        giay_muc = [tk.get(f"giay_muc{i}", 0) for i in range(4)]
        # Diem an toan (thu nghiem): tru theo so lan sat xe lon, muc 3, su kien IMU, thoi gian o muc >= 2
        d = 100.0
        d -= sum(12 if (r["muc_max"] or 2) >= 3 else 6 for r in ke)
        d -= sum(10 if r["su_kien"] == "nga" else 3 for r in imu if r["su_kien"] != "but_toc")
        d -= min(20.0, 0.5 * (giay_muc[2] + giay_muc[3]))
        return {
            "id": cid, "bat_dau": c["bat_dau"], "ket_thuc": c["ket_thuc"], "da_ket_thuc": bool(c["da_ket_thuc"]),
            "quang_duong_km": round(km, 2), "so_lan_ke": len(ke), "so_muc3": sum(1 for r in ke if (r["muc_max"] or 0) >= 3),
            "so_su_kien_imu": len(imu), "giay_muc": giay_muc, "giay_khong_vision": tk.get("giay_khong_vision", 0),
            "co_gps": bool(diem), "phat_lai": bool(c["phat_lai"]), "gps_gia": bool(c["gps_gia"]),
            "diem": int(round(max(0.0, min(100.0, d)))), "dang_chay": cid == self.chuyen,
        }

    def danh_sach(self, gioi_han=100):
        out = []
        for c in self.db.q("SELECT * FROM chuyen WHERE kit_id=? ORDER BY bat_dau DESC LIMIT ?", (self.kit_id, gioi_han)):
            tt = self.tom_tat(c)
            # An chuyen rong (bat app vai giay roi tat, khong co du lieu)
            if not tt["dang_chay"] and not tt["co_gps"] and tt["so_lan_ke"] == 0 and sum(tt["giay_muc"]) < 5:
                continue
            out.append(tt)
        return out

    def chi_tiet(self, cid, xem_su_kien=True, xem_su_co=True):
        c = self.db.q1("SELECT * FROM chuyen WHERE id=? AND kit_id=?", (cid, self.kit_id))
        if not c:
            return None
        sk = self.db.q("SELECT * FROM su_kien WHERE chuyen_id=? ORDER BY tg", (cid,)) if xem_su_kien else []
        for e in sk:
            e["bat_dau"] = e["tg"]
            e["giu"] = bool(e["giu"])
        return {
            "tom_tat": self.tom_tat(c),
            "duong_di": [[r["lat"], r["lng"]] for r in self.db.q("SELECT lat, lng FROM diem_gps WHERE chuyen_id=? ORDER BY tg", (cid,))],
            "su_kien": sk,
            "luong": self.db.q("SELECT tg, luong, trang_thai, ly_do, phan FROM su_co WHERE chuyen_id=? ORDER BY tg", (cid,)) if xem_su_co else [],
        }

    def su_kien_gan_day(self, gioi_han=100):
        """Canh bao an toan cua kit (cho phu huynh co quyen canh bao)."""
        return self.db.q("""SELECT s.*, s.tg bat_dau FROM su_kien s JOIN chuyen c ON c.id=s.chuyen_id
                            WHERE c.kit_id=? AND s.loai IN ('ke_xe_lon','imu') ORDER BY s.tg DESC LIMIT ?""",
                         (self.kit_id, gioi_han))

    # ------------------------------------------------------------------ nhap ban cu (file JSONL)
    def nhap_jsonl(self, thu_muc):
        if not os.path.isdir(thu_muc):
            return 0
        n = 0
        for ten in sorted(os.listdir(thu_muc)):
            cid = ten[:-6]
            if not ten.endswith(".jsonl") or self.db.q1("SELECT id FROM chuyen WHERE id=?", (cid,)):
                continue
            with open(os.path.join(thu_muc, ten), encoding="utf-8") as f:
                recs = []
                for dong in f:
                    try:
                        recs.append(json.loads(dong))
                    except ValueError:
                        pass
            tg = [r["tg"] for r in recs if "tg" in r]
            if not tg:
                continue
            pl = next((r for r in recs if r.get("loai") == "phat_lai"), None)
            tk = ([r for r in recs if r.get("loai") == "thong_ke"] or [{}])[-1]
            g = tk.get("giay_muc", [0, 0, 0, 0])
            with self.db.giao_dich() as db:
                db._c.execute("INSERT INTO chuyen(id, kit_id, bat_dau, ket_thuc, da_ket_thuc, phat_lai, gps_gia) VALUES (?,?,?,?,1,?,?)",
                              (cid, self.kit_id, min(tg), max(tg), 1 if pl else 0, 1 if pl and pl.get("gps_gia") else 0))
                db._c.execute("INSERT INTO thong_ke VALUES (?,?,?,?,?,?)", (cid, *g, tk.get("giay_khong_vision", 0)))
                for r in recs:
                    l = r.get("loai")
                    if l == "vi_tri" and r.get("lat") is not None:
                        db._c.execute("INSERT INTO diem_gps VALUES (?,?,?,?,?)", (cid, r["tg"], r["lat"], r["lng"], r.get("kmh")))
                    elif l in ("ke_xe_lon", "imu", "mu"):
                        db._c.execute("""INSERT INTO su_kien(chuyen_id, loai, tg, ket_thuc, ben, muc_max, lop, vung, nan_lai_s, anh, giu,
                                         su_kien, cai_quai, lat, lng, kmh) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                                      (cid, l, r.get("bat_dau", r["tg"]), r.get("ket_thuc"), r.get("ben"), r.get("muc_max"),
                                       r.get("lop"), r.get("vung"), r.get("nan_lai_s"), r.get("anh"), int(bool(r.get("giu"))),
                                       r.get("su_kien"), None if r.get("cai_quai") is None else int(bool(r["cai_quai"])),
                                       r.get("lat"), r.get("lng"), r.get("kmh")))
                    elif l == "luong":
                        db._c.execute("INSERT INTO su_co(chuyen_id, tg, luong, trang_thai, ly_do) VALUES (?,?,?,?,?)",
                                      (cid, r["tg"], r["luong"], r["trang_thai"], r.get("ly_do")))
            n += 1
        return n
