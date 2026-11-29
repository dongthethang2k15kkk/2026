"""App "Hoc tu duong" chay tren Pi: nghe bus, ghi nhat ky vao SQLite, tai khoan + phan quyen, phuc vu web.

Chay o thu muc MAIN, da bat .venv:
    python3 -m app.app                  # mo http://<ip Pi>:8000
Tren xe: app/chay_xe.sh (systemd: app/app.service). Chi dung thu vien chuan Python.

Vai tro va quyen (kiem o tung API, xem QUYEN_API ben duoi va app/README.md):
  hoc_sinh   chu kit: radar truc tiep, chuyen di, on tap, thiet bi cua xe minh, quan ly lien ket va quyen
  phu_huynh  chi xem du lieu cua con da lien ket VA dung quyen con cap (vi tri / lich su / canh bao / hoc tap)
  quan_tri   thiet bi, tai khoan, kit; KHONG xem vi tri, chuyen di, anh cua hoc sinh
"""
import argparse
import json
import logging
import mimetypes
import os
import re
import signal
import sys
import threading
import time
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from app.csdl import CSDL
from app.lien_ket import QUYEN, LienKet
from app.nhat_ky import NhatKy
from app.tai_khoan import KIT_ID, PHIEN_S, TaiKhoan
from app.theo_doi_bus import TheoDoiBus
from common import hop_dong

log = logging.getLogger("atgt.app")
WEB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "web")
COOKIE = "htd_phien"


def link_mo_app(cong):
    """Cac dia chi dien thoai / laptop mo duoc: IP cua Pi tren tung mang (Wi-Fi, LAN), bo loopback va docker."""
    import subprocess
    out = []
    try:
        dong = subprocess.run(["ip", "-4", "-o", "addr", "show"], capture_output=True, text=True, timeout=2).stdout.splitlines()
    except (OSError, subprocess.SubprocessError):
        dong = []
    for d in dong:
        m = re.match(r"\d+:\s+(\S+)\s+inet\s+([\d.]+)/", d)
        if m and m.group(1) != "lo" and not m.group(1).startswith(("docker", "br-", "veth")):
            out.append((m.group(1), f"http://{m.group(2)}:{cong}"))
    return out


class LoiQuyen(Exception):
    pass


class UngDung:
    """Toan bo trang thai cua app; Handler chi goi vao day."""

    def __init__(self, args):
        self.args = args
        self.db = CSDL(args.csdl)
        self.tk = TaiKhoan(self.db)
        self.lk = LienKet(self.db)
        demo = self.tk.tao_demo(os.path.dirname(os.path.abspath(args.csdl)))
        if demo:
            log.warning("Da tao tai khoan demo, mat khau trong %s", demo)
        self.nk = NhatKy(self.db, KIT_ID, khi_su_kien=self.bao_phu_huynh)
        n = self.nk.nhap_jsonl(args.nhat_ky)
        if n:
            log.info("Da nhap %d chuyen tu file JSONL cu", n)
        self.bus = TheoDoiBus(on_goi=self.nk.on_goi)
        self._bao_cuoi = {}  # (phu_huynh, loai) -> thoi diem bao cuoi (2 phut moi loai mot lan)
        self._tai_o = threading.Semaphore(2)   # OSM: toi da 2 ket noi cung luc
        self._o_loi = {}                       # o ban do tai loi -> thoi diem (60 s moi thu lai)

    # ------------------------------------------------------------------ ban do: Pi tai ho va luu lai
    def o_ban_do(self, z, x, y):
        """Duong dan file o ban do. Chua co thi tai tu OpenStreetMap (Pi co mang) va luu vao --ban-do,
        de dien thoai khong can Internet va lan sau (ke ca luc demo khong mang) van co. None neu khong co."""
        if not (0 <= z <= 19 and 0 <= x < 2 ** z and 0 <= y < 2 ** z):
            return None
        duong = os.path.join(self.args.ban_do, str(z), str(x), f"{y}.png")
        if os.path.exists(duong):
            return duong
        khoa = (z, x, y)
        if time.time() - self._o_loi.get(khoa, 0) < 60:
            return None
        import urllib.request
        with self._tai_o:
            if os.path.exists(duong):
                return duong
            try:
                req = urllib.request.Request(f"https://tile.openstreetmap.org/{z}/{x}/{y}.png",
                                             headers={"User-Agent": "HocTuDuong-ATGT2026/1.0 (bo kit an toan giao thong; bo nho dem tren Pi)"})
                with urllib.request.urlopen(req, timeout=6) as r:
                    data = r.read()
                if not data.startswith(b"\x89PNG"):
                    raise ValueError("khong phai PNG")
                os.makedirs(os.path.dirname(duong), exist_ok=True)
                tam = duong + ".tam"
                with open(tam, "wb") as f:
                    f.write(data)
                os.replace(tam, duong)  # ghi xong moi doi ten: khong de lai file do dang
                return duong
            except (OSError, ValueError) as e:
                self._o_loi[khoa] = time.time()
                log.warning("Khong tai duoc o ban do %s/%s/%s: %s", z, x, y, e)
                return None

    # ------------------------------------------------------------------ canh bao cho phu huynh
    def bao_phu_huynh(self, chuyen_id, sk):
        """Muc cao (sat xe lon muc 3, nga) bao ngay; muc thap chi nam trong danh sach Canh bao (ke hoach muc 6)."""
        cao = (sk["loai"] == "ke_xe_lon" and (sk.get("muc_max") or 0) >= 3) or (sk["loai"] == "imu" and sk.get("su_kien") == "nga")
        hs = self.tk.chu_kit()
        if not cao or not hs:
            return
        ten = self.tk.lay(hs)["ho_ten"]
        if sk["loai"] == "imu":
            loai, nd = "nga", f"{ten} có thể vừa ngã xe."
        else:
            xe = {"truck": "xe tải", "bus": "xe buýt"}.get(sk.get("lop"), "xe lớn")
            loai, nd = "ke_xe_lon", f"{ten} vừa đi rất sát {xe} (mức 3)."
        now = time.time()
        for ph in self.lk.nguoi_xem(hs, "q_canh_bao"):
            if now - self._bao_cuoi.get((ph["id"], loai), 0) >= 120:
                self._bao_cuoi[(ph["id"], loai)] = now
                self.lk.bao(ph["id"], "canh_bao", nd)

    # ------------------------------------------------------------------ quyen
    def la_chu_kit(self, u):
        return u["vai_tro"] == "hoc_sinh" and self.tk.chu_kit() == u["id"]

    def hoc_sinh_duoc_xem(self, u, hs_id, quyen):
        """Tra id hoc sinh neu u duoc xem du lieu `quyen` cua hs_id (chinh minh, hoac phu huynh co quyen)."""
        if u["vai_tro"] == "hoc_sinh" and (hs_id is None or hs_id == u["id"]):
            return u["id"]
        if u["vai_tro"] == "phu_huynh" and hs_id is not None and self.lk.co_quyen(u["id"], hs_id, quyen):
            return hs_id
        raise LoiQuyen("Bạn không có quyền xem dữ liệu này")

    def kit_cua(self, hs_id):
        """Du lieu kit (chuyen, anh) chi thuoc hoc sinh so huu kit."""
        if self.tk.chu_kit() != hs_id:
            raise LoiQuyen("Học sinh này chưa gắn kit")

    # ------------------------------------------------------------------ hoc tap
    def thong_ke_hoc(self, hs_id):
        rows = self.db.q("SELECT cau, nhom, dung, tg FROM tra_loi WHERE user_id=? ORDER BY tg", (hs_id,))
        chuoi = 0
        for r in reversed(rows):
            if not r["dung"]:
                break
            chuoi += 1
        nhom = {}
        for r in rows:
            n = nhom.setdefault(r["nhom"], [0, 0])
            n[0] += 1
            n[1] += r["dung"]
        now = time.time()
        ngay = []
        for i in range(6, -1, -1):
            t0 = time.mktime(time.localtime(now - i * 86400)[:3] + (0, 0, 0, 0, 0, -1))
            trong = [r for r in rows if t0 <= r["tg"] < t0 + 86400]
            ngay.append({"ngay": t0, "so_cau": len(trong), "dung": sum(r["dung"] for r in trong)})
        yeu = sorted([(k, v) for k, v in nhom.items() if v[0] >= 3], key=lambda kv: kv[1][1] / kv[1][0])
        return {"tong": len(rows), "dung": sum(r["dung"] for r in rows), "diem": 10 * sum(r["dung"] for r in rows),
                "chuoi": chuoi, "nhom": {k: {"so_cau": v[0], "dung": v[1]} for k, v in nhom.items()},
                "bay_ngay": ngay, "nhom_yeu": [k for k, v in yeu[:2] if v[1] / v[0] < 0.8],
                "lan_cuoi": rows[-1]["tg"] if rows else None}


def tao_handler(ud: UngDung):
    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, fmt, *args):
            pass

        # ---------------------------------------------------------- tra ve
        def _gui(self, code, body, kieu="application/json; charset=utf-8", cache=False, cookie=None):
            if isinstance(body, (dict, list)):
                body = json.dumps(body, ensure_ascii=False).encode("utf-8")
            elif isinstance(body, str):
                body = body.encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", kieu)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "max-age=86400" if cache else "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Referrer-Policy", "no-referrer")
            if cookie is not None:
                self.send_header("Set-Cookie", cookie)
            self.end_headers()
            self.wfile.write(body)

        def _file(self, duong, cache=False):
            try:
                with open(duong, "rb") as f:
                    data = f.read()
            except OSError:
                return self._gui(404, {"loi": "Không có"})
            kieu = mimetypes.guess_type(duong)[0] or "application/octet-stream"
            if kieu.startswith("text/") or kieu in ("application/javascript", "application/json"):
                kieu += "; charset=utf-8"
            self._gui(200, data, kieu, cache)

        # ---------------------------------------------------------- phien
        def _token(self):
            c = SimpleCookie(self.headers.get("Cookie", ""))
            return c[COOKIE].value if COOKIE in c else None

        def _nguoi(self):
            return ud.tk.tu_token(self._token())

        def _body(self):
            n = int(self.headers.get("Content-Length") or 0)
            if n > 65536:
                raise ValueError("Dữ liệu quá lớn")
            try:
                return json.loads(self.rfile.read(n) or b"{}")
            except ValueError:
                raise ValueError("Dữ liệu không phải JSON")

        # ---------------------------------------------------------- GET
        def do_GET(self):
            p, _, qs = self.path.partition("?")
            q = dict(kv.split("=", 1) for kv in qs.split("&") if "=" in kv)
            try:
                if p in ("/", "/index.html"):
                    return self._file(os.path.join(WEB, "index.html"))
                m = re.fullmatch(r"/web/([A-Za-z0-9_./-]+)", p)
                if m and ".." not in m.group(1):
                    return self._file(os.path.join(WEB, m.group(1)), cache="vendor/" in p)
                m = re.fullmatch(r"/ban_do/(\d{1,2})/(\d{1,7})/(\d{1,7})\.png", p)
                if m:
                    duong = ud.o_ban_do(*map(int, m.groups()))
                    return self._file(duong, cache=True) if duong else self._gui(404, {"loi": "Không có ô bản đồ này"})
                u = self._nguoi()
                if not u:
                    return self._gui(401, {"loi": "Chưa đăng nhập"})
                return self._get(u, p, q)
            except LoiQuyen as e:
                return self._gui(403, {"loi": str(e)})
            except ValueError as e:
                return self._gui(400, {"loi": str(e)})
            except (BrokenPipeError, ConnectionResetError):
                pass

        def _get(self, u, p, q):
            vt = u["vai_tro"]
            hs_q = int(q["hs"]) if q.get("hs", "").isdigit() else None
            if p == "/api/toi":
                return self._gui(200, self._toi(u))
            if p == "/api/thong_bao":
                return self._gui(200, ud.lk.thong_bao(u["id"]))
            if p == "/api/lien_ket":
                if vt == "hoc_sinh":
                    return self._gui(200, ud.lk.cua_hoc_sinh(u["id"]))
                if vt == "phu_huynh":
                    return self._gui(200, ud.lk.cua_phu_huynh(u["id"]))
                raise LoiQuyen("Quản trị không có liên kết")
            if p == "/api/truc_tiep":
                if not ud.la_chu_kit(u):
                    raise LoiQuyen("Chỉ học sinh chủ xe xem được radar trực tiếp")
                return self._sse(u)
            if p == "/api/suc_khoe":
                if not (vt == "quan_tri" or ud.la_chu_kit(u)):
                    raise LoiQuyen("Chỉ chủ xe hoặc quản trị xem được thiết bị")
                return self._gui(200, ud.bus.anh_chup()["suc_khoe"])
            if p == "/api/chuyen":
                hs = ud.hoc_sinh_duoc_xem(u, hs_q, "q_lich_su")
                ud.kit_cua(hs)
                return self._gui(200, ud.nk.danh_sach())
            m = re.fullmatch(r"/api/chuyen/([0-9_b]+)", p)
            if m:
                hs = ud.hoc_sinh_duoc_xem(u, hs_q, "q_lich_su")
                ud.kit_cua(hs)
                la_hs = vt == "hoc_sinh"
                ct = ud.nk.chi_tiet(m.group(1), xem_su_kien=la_hs or ud.lk.co_quyen(u["id"], hs, "q_canh_bao"), xem_su_co=la_hs)
                return self._gui(200, ct) if ct else self._gui(404, {"loi": "Không có chuyến này"})
            m = re.fullmatch(r"/anh/([0-9A-Za-z_]+\.jpg)", p)
            if m:
                chu = ud.tk.chu_kit()
                if not (ud.la_chu_kit(u) or (vt == "phu_huynh" and chu and ud.lk.co_quyen(u["id"], chu, "q_canh_bao"))):
                    raise LoiQuyen("Không có quyền xem ảnh")
                return self._file(os.path.join(ud.args.anh, m.group(1)), cache=True)
            if p == "/api/hoc/thong_ke":
                hs = ud.hoc_sinh_duoc_xem(u, hs_q, "q_hoc_tap")
                return self._gui(200, ud.thong_ke_hoc(hs))
            if p == "/api/ph/con":
                if vt != "phu_huynh":
                    raise LoiQuyen("Chỉ dành cho phụ huynh")
                return self._gui(200, self._con(u))
            if p == "/api/ph/vi_tri":
                hs = ud.hoc_sinh_duoc_xem(u, hs_q, "q_vi_tri") if vt == "phu_huynh" else None
                if hs is None:
                    raise LoiQuyen("Chỉ dành cho phụ huynh")
                ud.kit_cua(hs)
                vi = ud.nk.vi_tri_truc_tiep()
                if vi and vi["chuyen"]:
                    vi["duong_di"] = [[r["lat"], r["lng"]] for r in ud.db.q(
                        "SELECT lat, lng FROM diem_gps WHERE chuyen_id=? ORDER BY tg DESC LIMIT 600", (vi["chuyen"],))][::-1]
                    if ud.lk.co_quyen(u["id"], hs, "q_canh_bao"):
                        v = ud.bus.anh_chup()["goi"].get("vision")
                        vi["muc"] = max(v["muc_trai"], v["muc_phai"]) if v and v.get("ok") and v.get("muc_trai") is not None else None
                return self._gui(200, {"dang_di": bool(vi), **(vi or {})})
            if p == "/api/ph/canh_bao":
                hs = ud.hoc_sinh_duoc_xem(u, hs_q, "q_canh_bao") if vt == "phu_huynh" else None
                if hs is None:
                    raise LoiQuyen("Chỉ dành cho phụ huynh")
                ud.kit_cua(hs)
                return self._gui(200, ud.nk.su_kien_gan_day())
            if p == "/api/qt/nguoi_dung":
                self._chi_quan_tri(u)
                k = ud.tk.kit()
                return self._gui(200, {"nguoi_dung": ud.tk.danh_sach(), "kit": {"id": KIT_ID, "hoc_sinh_id": k["hoc_sinh_id"] if k else None},
                                       "lien_ket": ud.db.q("""SELECT l.id, l.trang_thai, l.tao_luc, a.ho_ten phu_huynh, b.ho_ten hoc_sinh
                                                              FROM lien_ket l JOIN users a ON a.id=l.phu_huynh_id JOIN users b ON b.id=l.hoc_sinh_id
                                                              ORDER BY l.tao_luc DESC""")})
            return self._gui(404, {"loi": "Không có đường dẫn này"})

        def _toi(self, u):
            out = {"nguoi": u, "chu_kit": ud.la_chu_kit(u), "kit": KIT_ID, "chua_doc": ud.lk.so_chua_doc(u["id"])}
            if u["vai_tro"] == "hoc_sinh":
                # Minh bach chia se (HS-07): ai dang co quyen gi; dang chia se vi tri khi co chuyen
                out["nguoi_xem"] = {k: [r["ho_ten"] for r in ud.lk.nguoi_xem(u["id"], k)] for k in QUYEN}
                out["dang_chia_se_vi_tri"] = bool(ud.la_chu_kit(u) and ud.nk.chuyen and out["nguoi_xem"]["q_vi_tri"])
            return out

        def _con(self, u):
            out = []
            for l in ud.lk.cua_phu_huynh(u["id"]):
                c = {"lien_ket_id": l["id"], "hoc_sinh_id": l["hoc_sinh_id"], "ho_ten": l["ten_khac"], "trang_thai": l["trang_thai"],
                     "quyen": {k: bool(l[k]) for k in QUYEN}, "co_kit": ud.tk.chu_kit() == l["hoc_sinh_id"]}
                if l["trang_thai"] == "hoat_dong" and c["co_kit"] and l["q_vi_tri"]:
                    c["dang_di"] = ud.nk.chuyen is not None
                out.append(c)
            return out

        def _chi_quan_tri(self, u):
            if u["vai_tro"] != "quan_tri":
                raise LoiQuyen("Chỉ quản trị")

        def _sse(self, u):
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Connection", "keep-alive")
            self.end_headers()
            try:
                while ud.tk.tu_token(self._token()):  # dang xuat / bi khoa thi ngat luong
                    snap = ud.bus.anh_chup()
                    snap["tg"] = time.time()
                    snap["chuyen"] = ud.nk.chuyen
                    for _ in range(10):
                        data = json.dumps(snap if _ == 0 else dict(ud.bus.anh_chup(), tg=time.time(), chuyen=ud.nk.chuyen),
                                          ensure_ascii=False, separators=(",", ":"))
                        self.wfile.write(f"data: {data}\n\n".encode("utf-8"))
                        self.wfile.flush()
                        time.sleep(0.1)
            except (BrokenPipeError, ConnectionResetError, OSError):
                pass

        # ---------------------------------------------------------- POST
        def do_POST(self):
            p = self.path.split("?", 1)[0]
            try:
                # Chong gia mao tu trang khac (CSRF): fetch cua app luon gui header nay; form tu trang khac khong gui duoc
                if self.headers.get("X-HTD") != "1":
                    raise LoiQuyen("Thiếu header X-HTD")
                b = self._body()
                if p == "/api/dang_nhap":
                    token, u = ud.tk.dang_nhap(str(b.get("ten", "")), str(b.get("mat_khau", "")))
                    return self._gui(200, {"nguoi": u}, cookie=f"{COOKIE}={token}; Path=/; HttpOnly; SameSite=Strict; Max-Age={PHIEN_S}")
                if p == "/api/dang_xuat":
                    ud.tk.dang_xuat(self._token())
                    return self._gui(200, {"ok": True}, cookie=f"{COOKIE}=; Path=/; HttpOnly; SameSite=Strict; Max-Age=0")
                u = self._nguoi()
                if not u:
                    return self._gui(401, {"loi": "Chưa đăng nhập"})
                return self._post(u, p, b)
            except LoiQuyen as e:
                return self._gui(403, {"loi": str(e)})
            except PermissionError as e:
                return self._gui(403, {"loi": str(e)})
            except ValueError as e:
                return self._gui(400, {"loi": str(e)})
            except (BrokenPipeError, ConnectionResetError):
                pass

        def _post(self, u, p, b):
            vt = u["vai_tro"]
            if p == "/api/thong_bao/da_doc":
                ud.lk.da_doc_het(u["id"])
                return self._gui(200, {"ok": True})
            if p == "/api/doi_mat_khau":
                from app.tai_khoan import dung_mat_khau
                luu = ud.db.q1("SELECT mat_khau FROM users WHERE id=?", (u["id"],))["mat_khau"]
                if not dung_mat_khau(str(b.get("cu", "")), luu):
                    raise ValueError("Mật khẩu cũ không đúng")
                ud.tk.dat_mat_khau(u["id"], str(b.get("moi", "")))
                return self._gui(200, {"ok": True}, cookie=f"{COOKIE}=; Path=/; HttpOnly; SameSite=Strict; Max-Age=0")
            if p == "/api/lien_ket/ma":
                if vt != "hoc_sinh":
                    raise LoiQuyen("Chỉ học sinh tạo mã")
                return self._gui(200, ud.lk.tao_ma(u["id"]))
            if p == "/api/lien_ket/nhap_ma":
                if vt != "phu_huynh":
                    raise LoiQuyen("Chỉ phụ huynh nhập mã")
                return self._gui(200, {"id": ud.lk.nhap_ma(u["id"], str(b.get("ma", "")))})
            m = re.fullmatch(r"/api/lien_ket/(\d+)/(dong_y|quyen|huy)", p)
            if m:
                lid, viec = int(m.group(1)), m.group(2)
                if viec == "huy":
                    ud.lk.huy(u["id"], lid)
                elif vt != "hoc_sinh":
                    raise LoiQuyen("Chỉ học sinh quyết định quyền")
                elif viec == "dong_y":
                    ud.lk.dong_y(u["id"], lid, {k: bool(v) for k, v in (b.get("quyen") or {}).items()})
                else:
                    ud.lk.doi_quyen(u["id"], lid, str(b.get("quyen")), bool(b.get("bat")))
                return self._gui(200, {"ok": True})
            if p == "/api/hoc/tra_loi":
                if vt != "hoc_sinh":
                    raise LoiQuyen("Chỉ học sinh làm bài")
                cau, nhom = str(b.get("cau", ""))[:64], str(b.get("nhom", "chung"))[:32]
                if not cau:
                    raise ValueError("Thiếu câu")
                ud.db.x("INSERT INTO tra_loi(user_id, cau, nhom, dung, tg, chuyen_id) VALUES (?,?,?,?,?,?)",
                        (u["id"], cau, nhom, 1 if b.get("dung") else 0, time.time(), b.get("chuyen_id")))
                return self._gui(200, ud.thong_ke_hoc(u["id"]))
            # ------------------------------------------------------ quan tri
            if p == "/api/qt/nguoi_dung":
                self._chi_quan_tri(u)
                uid = ud.tk.tao(str(b.get("ten", "")).strip().lower(), str(b.get("vai_tro", "")), str(b.get("ho_ten", "")),
                                str(b.get("mat_khau", "")))
                return self._gui(200, {"id": uid})
            m = re.fullmatch(r"/api/qt/nguoi_dung/(\d+)/(khoa|mat_khau)", p)
            if m:
                self._chi_quan_tri(u)
                uid = int(m.group(1))
                if uid == u["id"] and m.group(2) == "khoa":
                    raise ValueError("Không tự khoá chính mình")
                if m.group(2) == "khoa":
                    ud.tk.khoa(uid, bool(b.get("khoa")))
                else:
                    ud.tk.dat_mat_khau(uid, str(b.get("mat_khau", "")))
                return self._gui(200, {"ok": True})
            if p == "/api/qt/kit":
                self._chi_quan_tri(u)
                ud.tk.gan_kit(int(b.get("hoc_sinh_id", 0)))
                return self._gui(200, {"ok": True})
            return self._gui(404, {"loi": "Không có đường dẫn này"})

    return Handler


def main():
    ap = argparse.ArgumentParser(description="App Hoc tu duong tren Pi")
    ap.add_argument("--cong", type=int, default=8000, help="cong web")
    ap.add_argument("--nghe", default="0.0.0.0", help="dia chi nghe (0.0.0.0: dien thoai trong cung mang vao duoc)")
    ap.add_argument("--csdl", default="data/hoc_tu_duong.db", help="file SQLite")
    ap.add_argument("--nhat-ky", default="data/nhat_ky", help="thu muc nhat ky JSONL cu (nhap mot lan vao CSDL)")
    ap.add_argument("--anh", default="data/anh", help="thu muc anh vision chup (vision chay_xe.sh: ../data/anh)")
    ap.add_argument("--ban-do", default="data/ban_do", help="thu muc ban do offline")
    args = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

    try:
        srv = ThreadingHTTPServer((args.nghe, args.cong), BaseHTTPRequestHandler)  # giu cong truoc, gan xu ly sau
    except OSError:
        print(f"\nCổng {args.cong} đang có chương trình khác (có thể app đã chạy rồi). Mở thử:")
        for _, url in link_mo_app(args.cong):
            print(f"  {url}")
        sys.exit(1)

    ud = UngDung(args)
    ud.bus.start()
    ud.nk.mo_chuyen()

    def suc_khoe_dinh_ky():
        while True:
            time.sleep(1.0)
            ud.nk.cap_nhat_suc_khoe(ud.bus.anh_chup()["suc_khoe"])

    threading.Thread(target=suc_khoe_dinh_ky, daemon=True).start()
    srv.RequestHandlerClass = tao_handler(ud)
    srv.daemon_threads = True
    signal.signal(signal.SIGTERM, lambda *_: threading.Thread(target=srv.shutdown, daemon=True).start())
    log.info("App: http://%s:%d  (CSDL %s, anh %s, luong %s)", args.nghe, args.cong, args.csdl, args.anh,
             ", ".join(sorted(hop_dong.tat_ca())))
    # In link de mo app (stdout, de nhin thay ngay trong terminal)
    links = link_mo_app(args.cong) if args.nghe == "0.0.0.0" else [("", f"http://{args.nghe}:{args.cong}")]
    print("\n" + "=" * 56)
    print(" App Học từ đường đang chạy. Mở link (cùng mạng lab hoặc NetBird):\n")
    for _, url in links or [("", f"http://localhost:{args.cong}")]:
        print(f"     {url}")
    print(f"\n Tài khoản demo: cat {os.path.join(os.path.dirname(args.csdl), 'tai_khoan_demo.txt')}")
    print(" Tắt: Ctrl+C")
    print("=" * 56 + "\n", flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        ud.nk.dong_chuyen()
        ud.bus.dung()


if __name__ == "__main__":
    main()
