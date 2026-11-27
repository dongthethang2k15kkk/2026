"""Lien ket phu huynh - hoc sinh, 4 quyen, thong bao trong app (App/docs/ke-hoach-phat-trien.md muc 8).

Quy trinh:
  1. Hoc sinh tao ma 6 so (het han 10 phut).
  2. Phu huynh nhap ma -> lien ket "cho", hoc sinh nhan thong bao.
  3. Hoc sinh xem 4 quyen, dong y -> "hoat_dong". Ca hai ben nhan thong bao.
Hoc sinh bat / tat tung quyen va huy lien ket luc nao cung duoc; phu huynh duoc huy. Moi thay doi bao ca hai ben.
Server kiem quyen o tung API bang co_quyen(); an nut tren app khong du.
"""
import secrets
import time

from app.csdl import CSDL, bay_gio

QUYEN = {
    "q_vi_tri": "vị trí khi đang đi",
    "q_lich_su": "lịch sử chuyến đi",
    "q_canh_bao": "cảnh báo an toàn",
    "q_hoc_tap": "kết quả ôn tập",
}
MA_HET_HAN_S = 600


class LienKet:
    def __init__(self, db: CSDL):
        self.db = db

    # ------------------------------------------------------------------ thong bao
    def bao(self, user_id, loai, noi_dung):
        self.db.x("INSERT INTO thong_bao(user_id, loai, noi_dung, tg) VALUES (?,?,?,?)", (user_id, loai, noi_dung, bay_gio()))

    def thong_bao(self, user_id, gioi_han=50):
        return self.db.q("SELECT id, loai, noi_dung, tg, da_doc FROM thong_bao WHERE user_id=? ORDER BY tg DESC LIMIT ?",
                         (user_id, gioi_han))

    def so_chua_doc(self, user_id):
        return self.db.q1("SELECT COUNT(*) n FROM thong_bao WHERE user_id=? AND da_doc=0", (user_id,))["n"]

    def da_doc_het(self, user_id):
        self.db.x("UPDATE thong_bao SET da_doc=1 WHERE user_id=?", (user_id,))

    # ------------------------------------------------------------------ ma lien ket
    def tao_ma(self, hoc_sinh_id):
        self.db.x("DELETE FROM ma_lien_ket WHERE het_han < ? OR hoc_sinh_id=?", (time.time(), hoc_sinh_id))
        for _ in range(20):
            ma = f"{secrets.randbelow(10 ** 6):06d}"
            if not self.db.q1("SELECT ma FROM ma_lien_ket WHERE ma=?", (ma,)):
                het = time.time() + MA_HET_HAN_S
                self.db.x("INSERT INTO ma_lien_ket(ma, hoc_sinh_id, het_han) VALUES (?,?,?)", (ma, hoc_sinh_id, het))
                return {"ma": ma, "het_han": het}
        raise ValueError("Không tạo được mã, thử lại")

    def nhap_ma(self, phu_huynh_id, ma):
        """Phu huynh nhap ma: tao lien ket 'cho' (hoc sinh phai dong y)."""
        r = self.db.q1("SELECT * FROM ma_lien_ket WHERE ma=? AND het_han >= ?", ((ma or "").strip(), time.time()))
        if not r:
            raise ValueError("Mã sai hoặc đã hết hạn")
        hs = r["hoc_sinh_id"]
        cu = self.db.q1("SELECT id, trang_thai FROM lien_ket WHERE phu_huynh_id=? AND hoc_sinh_id=? AND trang_thai!='da_huy'",
                        (phu_huynh_id, hs))
        if cu:
            raise ValueError("Đã liên kết rồi" if cu["trang_thai"] == "hoat_dong" else "Đang chờ con xác nhận")
        self.db.x("DELETE FROM ma_lien_ket WHERE ma=?", (r["ma"],))  # ma dung mot lan
        lid = self.db.x("INSERT INTO lien_ket(phu_huynh_id, hoc_sinh_id, trang_thai, tao_luc) VALUES (?,?,'cho',?)",
                        (phu_huynh_id, hs, bay_gio()))
        ph = self._ten(phu_huynh_id)
        self.bao(hs, "lien_ket", f"{ph} muốn liên kết với bạn. Vào Tài khoản để xem và đồng ý.")
        return lid

    # ------------------------------------------------------------------ xu ly lien ket
    def _ten(self, uid):
        u = self.db.q1("SELECT ho_ten FROM users WHERE id=?", (uid,))
        return u["ho_ten"] if u else "?"

    def _lay(self, lid):
        lk = self.db.q1("SELECT * FROM lien_ket WHERE id=?", (lid,))
        if not lk:
            raise ValueError("Không có liên kết này")
        return lk

    def dong_y(self, hoc_sinh_id, lid, quyen):
        lk = self._lay(lid)
        if lk["hoc_sinh_id"] != hoc_sinh_id or lk["trang_thai"] != "cho":
            raise PermissionError("Không xác nhận được liên kết này")
        q = {k: 1 if quyen.get(k, True) else 0 for k in QUYEN}
        self.db.x("UPDATE lien_ket SET trang_thai='hoat_dong', xac_nhan_luc=?, q_vi_tri=?, q_lich_su=?, q_canh_bao=?, q_hoc_tap=? WHERE id=?",
                  (bay_gio(), q["q_vi_tri"], q["q_lich_su"], q["q_canh_bao"], q["q_hoc_tap"], lid))
        cho = ", ".join(QUYEN[k] for k in QUYEN if q[k]) or "chưa có quyền nào"
        self.bao(lk["phu_huynh_id"], "lien_ket", f"{self._ten(hoc_sinh_id)} đã đồng ý liên kết. Bạn được xem: {cho}.")
        self.bao(hoc_sinh_id, "lien_ket", f"Đã liên kết với {self._ten(lk['phu_huynh_id'])}.")

    def doi_quyen(self, hoc_sinh_id, lid, quyen, bat):
        if quyen not in QUYEN:
            raise ValueError("Quyền không hợp lệ")
        lk = self._lay(lid)
        if lk["hoc_sinh_id"] != hoc_sinh_id or lk["trang_thai"] != "hoat_dong":
            raise PermissionError("Không đổi được quyền của liên kết này")
        self.db.x(f"UPDATE lien_ket SET {quyen}=? WHERE id=?", (1 if bat else 0, lid))  # quyen da kiem trong QUYEN
        viec = "mở lại" if bat else "tắt"
        self.bao(lk["phu_huynh_id"], "quyen", f"{self._ten(hoc_sinh_id)} đã {viec} quyền xem {QUYEN[quyen]}.")
        self.bao(hoc_sinh_id, "quyen", f"Bạn đã {viec} quyền xem {QUYEN[quyen]} của {self._ten(lk['phu_huynh_id'])}.")

    def huy(self, user_id, lid):
        lk = self._lay(lid)
        if user_id not in (lk["hoc_sinh_id"], lk["phu_huynh_id"]) or lk["trang_thai"] == "da_huy":
            raise PermissionError("Không huỷ được liên kết này")
        self.db.x("UPDATE lien_ket SET trang_thai='da_huy', huy_luc=?, huy_boi=? WHERE id=?", (bay_gio(), user_id, lid))
        ai = self._ten(user_id)
        for uid in (lk["hoc_sinh_id"], lk["phu_huynh_id"]):
            self.bao(uid, "lien_ket", "Bạn đã huỷ liên kết." if uid == user_id else f"{ai} đã huỷ liên kết.")

    # ------------------------------------------------------------------ doc
    def cua_hoc_sinh(self, hoc_sinh_id):
        return self.db.q("""SELECT l.*, u.ho_ten ten_khac FROM lien_ket l JOIN users u ON u.id=l.phu_huynh_id
                            WHERE l.hoc_sinh_id=? AND l.trang_thai!='da_huy' ORDER BY l.tao_luc""", (hoc_sinh_id,))

    def cua_phu_huynh(self, phu_huynh_id):
        return self.db.q("""SELECT l.*, u.ho_ten ten_khac FROM lien_ket l JOIN users u ON u.id=l.hoc_sinh_id
                            WHERE l.phu_huynh_id=? AND l.trang_thai!='da_huy' ORDER BY l.tao_luc""", (phu_huynh_id,))

    def co_quyen(self, phu_huynh_id, hoc_sinh_id, quyen):
        if quyen not in QUYEN:
            return False
        r = self.db.q1(f"SELECT {quyen} q FROM lien_ket WHERE phu_huynh_id=? AND hoc_sinh_id=? AND trang_thai='hoat_dong'",
                       (phu_huynh_id, hoc_sinh_id))
        return bool(r and r["q"])

    def nguoi_xem(self, hoc_sinh_id, quyen):
        """Phu huynh dang co quyen nay voi hoc sinh (de hien 'dang chia se vi tri voi ...' va gui canh bao)."""
        if quyen not in QUYEN:
            return []
        return self.db.q(f"""SELECT u.id, u.ho_ten FROM lien_ket l JOIN users u ON u.id=l.phu_huynh_id
                             WHERE l.hoc_sinh_id=? AND l.trang_thai='hoat_dong' AND l.{quyen}=1""", (hoc_sinh_id,))
