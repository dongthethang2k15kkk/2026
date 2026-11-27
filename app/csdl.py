"""Co so du lieu SQLite cua app tren Pi (data/hoc_tu_duong.db). Chi dung thu vien chuan.

Bang (theo App/docs/ke-hoach-phat-trien.md muc 5, rut gon cho ban demo chay tren Pi):
  users          tai khoan: ten dang nhap, ho ten, vai tro (hoc_sinh / phu_huynh / quan_tri), mat khau da bam
  phien          phien dang nhap: ban bam cua token cookie, het han
  kits           kit tren xe (Pi nay la mot kit) va hoc sinh so huu
  lien_ket       phu huynh - hoc sinh: trang thai (cho / hoat_dong / da_huy) + 4 quyen
  ma_lien_ket    ma 6 so hoc sinh tao, het han sau 10 phut
  thong_bao      thong bao trong app (doi quyen, huy lien ket, canh bao nguy hiem)
  chuyen         chuyen di: gio di, gio den, phat lai / GPS gia
  diem_gps       diem GPS moi giay
  su_kien        lan sat xe lon (ke_xe_lon), su kien IMU, doi trang thai mu
  su_co          trang thai luong doi trong chuyen (module nao loi luc nao)
  thong_ke       giay o moi muc canh bao, giay mat vision
  tra_loi        moi lan tra loi cau on tap

Moi thao tac di qua mot ket noi chung + khoa (Pi chi co vai nguoi dung cung luc).
"""
import os
import sqlite3
import threading
import time

LUOC_DO = """
CREATE TABLE IF NOT EXISTS users (
  id INTEGER PRIMARY KEY,
  ten_dang_nhap TEXT NOT NULL UNIQUE,
  ho_ten TEXT NOT NULL,
  vai_tro TEXT NOT NULL CHECK (vai_tro IN ('hoc_sinh','phu_huynh','quan_tri')),
  mat_khau TEXT NOT NULL,
  khoa INTEGER NOT NULL DEFAULT 0,
  tao_luc REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS phien (
  token_bam TEXT PRIMARY KEY,
  user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  het_han REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS kits (
  id TEXT PRIMARY KEY,
  hoc_sinh_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
  loai_xe TEXT NOT NULL DEFAULT 'xe_may'
);
CREATE TABLE IF NOT EXISTS lien_ket (
  id INTEGER PRIMARY KEY,
  phu_huynh_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  hoc_sinh_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  trang_thai TEXT NOT NULL CHECK (trang_thai IN ('cho','hoat_dong','da_huy')),
  q_vi_tri INTEGER NOT NULL DEFAULT 1,
  q_lich_su INTEGER NOT NULL DEFAULT 1,
  q_canh_bao INTEGER NOT NULL DEFAULT 1,
  q_hoc_tap INTEGER NOT NULL DEFAULT 1,
  tao_luc REAL NOT NULL,
  xac_nhan_luc REAL,
  huy_luc REAL,
  huy_boi INTEGER
);
CREATE TABLE IF NOT EXISTS ma_lien_ket (
  ma TEXT PRIMARY KEY,
  hoc_sinh_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  het_han REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS thong_bao (
  id INTEGER PRIMARY KEY,
  user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  loai TEXT NOT NULL,
  noi_dung TEXT NOT NULL,
  tg REAL NOT NULL,
  da_doc INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS chuyen (
  id TEXT PRIMARY KEY,
  kit_id TEXT NOT NULL,
  bat_dau REAL NOT NULL,
  ket_thuc REAL,
  da_ket_thuc INTEGER NOT NULL DEFAULT 0,
  phat_lai INTEGER NOT NULL DEFAULT 0,
  gps_gia INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS diem_gps (
  chuyen_id TEXT NOT NULL REFERENCES chuyen(id) ON DELETE CASCADE,
  tg REAL NOT NULL, lat REAL NOT NULL, lng REAL NOT NULL, kmh REAL
);
CREATE INDEX IF NOT EXISTS ix_gps ON diem_gps(chuyen_id, tg);
CREATE TABLE IF NOT EXISTS su_kien (
  id INTEGER PRIMARY KEY,
  chuyen_id TEXT NOT NULL REFERENCES chuyen(id) ON DELETE CASCADE,
  loai TEXT NOT NULL,
  tg REAL NOT NULL, ket_thuc REAL,
  ben TEXT, muc_max INTEGER, lop TEXT, vung TEXT, nan_lai_s REAL, anh TEXT, giu INTEGER,
  su_kien TEXT, cai_quai INTEGER,
  lat REAL, lng REAL, kmh REAL
);
CREATE INDEX IF NOT EXISTS ix_su_kien ON su_kien(chuyen_id, tg);
CREATE TABLE IF NOT EXISTS su_co (
  chuyen_id TEXT NOT NULL REFERENCES chuyen(id) ON DELETE CASCADE,
  tg REAL NOT NULL, luong TEXT NOT NULL, trang_thai TEXT NOT NULL, ly_do TEXT,
  phan TEXT      -- loi o phan nao cua module: cam_bien / gui_goi (quytac.md muc 5a)
);
CREATE TABLE IF NOT EXISTS thong_ke (
  chuyen_id TEXT PRIMARY KEY REFERENCES chuyen(id) ON DELETE CASCADE,
  giay_muc0 REAL NOT NULL DEFAULT 0, giay_muc1 REAL NOT NULL DEFAULT 0,
  giay_muc2 REAL NOT NULL DEFAULT 0, giay_muc3 REAL NOT NULL DEFAULT 0,
  giay_khong_vision REAL NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS tra_loi (
  id INTEGER PRIMARY KEY,
  user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  cau TEXT NOT NULL, nhom TEXT NOT NULL, dung INTEGER NOT NULL,
  tg REAL NOT NULL, chuyen_id TEXT
);
CREATE INDEX IF NOT EXISTS ix_tra_loi ON tra_loi(user_id, tg);
"""


class CSDL:
    def __init__(self, duong):
        os.makedirs(os.path.dirname(os.path.abspath(duong)), exist_ok=True)
        self.duong = duong
        self._lock = threading.RLock()
        self._c = sqlite3.connect(duong, check_same_thread=False, isolation_level=None)  # tu commit moi cau
        self._c.row_factory = sqlite3.Row
        self._c.execute("PRAGMA journal_mode=WAL")       # doc khong chan ghi; mat dien chi mat giao dich cuoi
        self._c.execute("PRAGMA synchronous=NORMAL")
        self._c.execute("PRAGMA foreign_keys=ON")
        with self._lock:
            self._c.executescript(LUOC_DO)
            # Nang cap CSDL da co tu ban truoc: them cot moi (cot da co thi sqlite bao loi, bo qua)
            for sql in ("ALTER TABLE su_co ADD COLUMN phan TEXT",):
                try:
                    self._c.execute(sql)
                except sqlite3.OperationalError:
                    pass

    def x(self, sql, args=()):
        """Chay mot cau ghi; tra lastrowid."""
        with self._lock:
            return self._c.execute(sql, args).lastrowid

    def q(self, sql, args=()):
        """Danh sach dict."""
        with self._lock:
            return [dict(r) for r in self._c.execute(sql, args).fetchall()]

    def q1(self, sql, args=()):
        """Mot dict hoac None."""
        with self._lock:
            r = self._c.execute(sql, args).fetchone()
            return dict(r) if r else None

    def giao_dich(self):
        """with db.giao_dich(): ... nhieu cau ghi cung luc (nguyen tu)."""
        return _GiaoDich(self)


class _GiaoDich:
    def __init__(self, db):
        self.db = db

    def __enter__(self):
        self.db._lock.acquire()
        self.db._c.execute("BEGIN")
        return self.db

    def __exit__(self, kieu, *_):
        try:
            self.db._c.execute("ROLLBACK" if kieu else "COMMIT")
        finally:
            self.db._lock.release()


def bay_gio():
    return round(time.time(), 3)
