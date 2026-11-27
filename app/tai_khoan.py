"""Tai khoan, mat khau, phien dang nhap.

- Mat khau bam bang scrypt (hashlib, thu vien chuan), moi tai khoan mot muoi rieng.
- Phien: token ngau nhien trong cookie HttpOnly; CSDL chi luu ban bam SHA-256 cua token, het han sau 7 ngay.
- Lan chay dau (chua co tai khoan nao): tao 3 tai khoan demo, mat khau ngau nhien ghi vao data/tai_khoan_demo.txt.

Dong lenh (o thu muc MAIN, da bat .venv):
    python3 -m app.tai_khoan danh_sach
    python3 -m app.tai_khoan tao <ten_dang_nhap> <hoc_sinh|phu_huynh|quan_tri> "<Ho ten>"
    python3 -m app.tai_khoan dat_mat_khau <ten_dang_nhap>
"""
import getpass
import hashlib
import hmac
import os
import re
import secrets
import sys
import time

from app.csdl import CSDL, bay_gio

VAI_TRO = ("hoc_sinh", "phu_huynh", "quan_tri")
PHIEN_S = 7 * 24 * 3600
KIT_ID = "ATGT-01"   # Pi nay la mot kit


def bam(mat_khau, muoi=None):
    muoi = muoi or secrets.token_bytes(16)
    h = hashlib.scrypt(mat_khau.encode(), salt=muoi, n=2 ** 14, r=8, p=1, dklen=32)
    return f"scrypt${muoi.hex()}${h.hex()}"


def dung_mat_khau(mat_khau, luu):
    try:
        _, muoi, h = luu.split("$")
    except ValueError:
        return False
    return hmac.compare_digest(bam(mat_khau, bytes.fromhex(muoi)).split("$")[2], h)


def kiem_ten(ten):
    if not re.fullmatch(r"[a-z0-9_.]{3,32}", ten or ""):
        raise ValueError("Tên đăng nhập 3–32 ký tự: chữ thường không dấu, số, dấu _ hoặc .")


def kiem_mat_khau(mk):
    if len(mk or "") < 6:
        raise ValueError("Mật khẩu ít nhất 6 ký tự")


class TaiKhoan:
    def __init__(self, db: CSDL):
        self.db = db
        self._sai = {}  # ten -> [thoi diem sai] de chan doan mat khau

    # ------------------------------------------------------------------ tai khoan
    def tao(self, ten, vai_tro, ho_ten, mat_khau):
        kiem_ten(ten)
        kiem_mat_khau(mat_khau)
        if vai_tro not in VAI_TRO:
            raise ValueError("Vai trò không hợp lệ")
        if not (ho_ten or "").strip():
            raise ValueError("Thiếu họ tên")
        if self.db.q1("SELECT id FROM users WHERE ten_dang_nhap=?", (ten,)):
            raise ValueError("Tên đăng nhập đã có")
        return self.db.x("INSERT INTO users(ten_dang_nhap, ho_ten, vai_tro, mat_khau, tao_luc) VALUES (?,?,?,?,?)",
                         (ten, ho_ten.strip(), vai_tro, bam(mat_khau), bay_gio()))

    def dat_mat_khau(self, user_id, mat_khau):
        kiem_mat_khau(mat_khau)
        self.db.x("UPDATE users SET mat_khau=? WHERE id=?", (bam(mat_khau), user_id))
        self.db.x("DELETE FROM phien WHERE user_id=?", (user_id,))  # dang xuat moi noi

    def khoa(self, user_id, khoa):
        self.db.x("UPDATE users SET khoa=? WHERE id=?", (1 if khoa else 0, user_id))
        if khoa:
            self.db.x("DELETE FROM phien WHERE user_id=?", (user_id,))

    def lay(self, user_id):
        return self.db.q1("SELECT id, ten_dang_nhap, ho_ten, vai_tro, khoa, tao_luc FROM users WHERE id=?", (user_id,))

    def danh_sach(self):
        return self.db.q("SELECT id, ten_dang_nhap, ho_ten, vai_tro, khoa, tao_luc FROM users ORDER BY vai_tro, ho_ten")

    # ------------------------------------------------------------------ phien
    def dang_nhap(self, ten, mat_khau):
        """Tra (token, user) hoac nem ValueError. Sai 5 lan trong 5 phut thi tam khoa ten do."""
        now = time.time()
        sai = [t for t in self._sai.get(ten, []) if now - t < 300]
        if len(sai) >= 5:
            raise ValueError("Sai quá nhiều lần, thử lại sau 5 phút")
        u = self.db.q1("SELECT * FROM users WHERE ten_dang_nhap=?", ((ten or "").strip().lower(),))
        if not u or not dung_mat_khau(mat_khau or "", u["mat_khau"]):
            self._sai[ten] = sai + [now]
            raise ValueError("Sai tên đăng nhập hoặc mật khẩu")
        if u["khoa"]:
            raise ValueError("Tài khoản đang bị khoá")
        self._sai.pop(ten, None)
        token = secrets.token_urlsafe(32)
        self.db.x("INSERT INTO phien(token_bam, user_id, het_han) VALUES (?,?,?)",
                  (hashlib.sha256(token.encode()).hexdigest(), u["id"], now + PHIEN_S))
        self.db.x("DELETE FROM phien WHERE het_han < ?", (now,))
        return token, self.lay(u["id"])

    def tu_token(self, token):
        if not token:
            return None
        r = self.db.q1("SELECT user_id, het_han FROM phien WHERE token_bam=?", (hashlib.sha256(token.encode()).hexdigest(),))
        if not r or r["het_han"] < time.time():
            return None
        u = self.lay(r["user_id"])
        return u if u and not u["khoa"] else None

    def dang_xuat(self, token):
        if token:
            self.db.x("DELETE FROM phien WHERE token_bam=?", (hashlib.sha256(token.encode()).hexdigest(),))

    # ------------------------------------------------------------------ kit
    def kit(self):
        return self.db.q1("SELECT * FROM kits WHERE id=?", (KIT_ID,))

    def gan_kit(self, hoc_sinh_id):
        u = self.lay(hoc_sinh_id)
        if not u or u["vai_tro"] != "hoc_sinh":
            raise ValueError("Kit chỉ gắn được cho tài khoản học sinh")
        self.db.x("INSERT INTO kits(id, hoc_sinh_id) VALUES (?,?) ON CONFLICT(id) DO UPDATE SET hoc_sinh_id=excluded.hoc_sinh_id",
                  (KIT_ID, hoc_sinh_id))

    def chu_kit(self):
        k = self.kit()
        return k["hoc_sinh_id"] if k else None

    # ------------------------------------------------------------------ demo
    def tao_demo(self, thu_muc_data):
        """Chua co tai khoan nao: tao hoc sinh (chu kit), phu huynh, quan tri. Mat khau ngau nhien ghi ra file."""
        if self.db.q1("SELECT id FROM users LIMIT 1"):
            return None
        dong = []
        ids = {}
        for ten, vai, ho_ten in (("an", "hoc_sinh", "Nguyễn Văn An"), ("me_an", "phu_huynh", "Trần Thị Hoa"),
                                 ("quantri", "quan_tri", "Quản trị lab")):
            mk = secrets.token_urlsafe(6)[:8]
            ids[ten] = self.tao(ten, vai, ho_ten, mk)
            dong.append(f"{vai:10} {ten:10} {mk}")
        self.gan_kit(ids["an"])
        duong = os.path.join(thu_muc_data, "tai_khoan_demo.txt")
        with open(duong, "w", encoding="utf-8") as f:
            f.write("# Tai khoan demo tao luc chay app lan dau. Doi mat khau: python3 -m app.tai_khoan dat_mat_khau <ten>\n")
            f.write("\n".join(dong) + "\n")
        os.chmod(duong, 0o600)
        return duong


def main():
    db = CSDL(os.path.join("data", "hoc_tu_duong.db"))
    tk = TaiKhoan(db)
    a = sys.argv[1:]
    if a == ["danh_sach"]:
        for u in tk.danh_sach():
            print(f"{u['id']:3} {u['vai_tro']:10} {u['ten_dang_nhap']:15} {u['ho_ten']}{'  (KHOA)' if u['khoa'] else ''}")
        k = tk.kit()
        print(f"Kit {KIT_ID}: hoc sinh id {k['hoc_sinh_id'] if k else '-'}")
    elif len(a) == 4 and a[0] == "tao":
        mk = getpass.getpass("Mat khau: ")
        print("Da tao id", tk.tao(a[1], a[2], a[3], mk))
    elif len(a) == 2 and a[0] == "dat_mat_khau":
        u = db.q1("SELECT id FROM users WHERE ten_dang_nhap=?", (a[1],))
        if not u:
            raise SystemExit("Khong co tai khoan nay")
        tk.dat_mat_khau(u["id"], getpass.getpass("Mat khau moi: "))
        print("Da doi")
    else:
        print(__doc__)
        sys.exit(1)


if __name__ == "__main__":
    main()
