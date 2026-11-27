"""App "Hoc tu duong" chay tren Pi: nghe bus, ghi nhat ky chuyen di, phuc vu trang web cho dien thoai.

Chay o thu muc MAIN, da bat .venv:
    python3 -m app.app                  # mo http://<ip Pi>:8000 tren dien thoai / laptop cung mang
Tren xe: app/chay_xe.sh (systemd: app/app.service).

Chi dung thu vien chuan Python (khong can pip install). Trang web: app/web/ (Leaflet de san trong web/vendor/).

Duong dan:
  /                       trang app
  /api/truc_tiep          Server-Sent Events: goi moi nhat cua moi luong + suc khoe, 10 lan/giay
  /api/suc_khoe           suc khoe cac luong (JSON)
  /api/chuyen             danh sach chuyen di;  /api/chuyen/<id>: duong di, su kien, luong loi
  /anh/<file>.jpg         anh vision chup luc len muc 2+ (thu muc --anh)
  /ban_do/<z>/<x>/<y>.png ban do offline (thu muc --ban-do, tai bang app/tools/tai_ban_do.py)
"""
import argparse
import json
import logging
import mimetypes
import os
import re
import signal
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from app.nhat_ky import NhatKy
from app.theo_doi_bus import TheoDoiBus
from common import hop_dong

log = logging.getLogger("atgt.app")
WEB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "web")


def tao_handler(bus, nk, thu_muc_anh, thu_muc_ban_do):
    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, fmt, *args):  # khong in moi request ra log
            pass

        def _gui(self, code, body, kieu="application/json; charset=utf-8", cache=False):
            if isinstance(body, (dict, list)):
                body = json.dumps(body, ensure_ascii=False).encode("utf-8")
            elif isinstance(body, str):
                body = body.encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", kieu)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "max-age=86400" if cache else "no-store")
            self.end_headers()
            self.wfile.write(body)

        def _file(self, duong, cache=False):
            try:
                with open(duong, "rb") as f:
                    data = f.read()
            except OSError:
                return self._gui(404, {"loi": "khong co"})
            kieu = mimetypes.guess_type(duong)[0] or "application/octet-stream"
            if kieu.startswith("text/") or kieu in ("application/javascript", "application/json"):
                kieu += "; charset=utf-8"
            self._gui(200, data, kieu, cache)

        def do_GET(self):
            p = self.path.split("?", 1)[0]
            try:
                if p in ("/", "/index.html"):
                    return self._file(os.path.join(WEB, "index.html"))
                m = re.fullmatch(r"/web/([A-Za-z0-9_./-]+)", p)
                if m and ".." not in m.group(1):
                    return self._file(os.path.join(WEB, m.group(1)), cache="vendor/" in p)
                if p == "/api/truc_tiep":
                    return self._sse()
                if p == "/api/suc_khoe":
                    return self._gui(200, bus.anh_chup()["suc_khoe"])
                if p == "/api/chuyen":
                    return self._gui(200, nk.danh_sach())
                m = re.fullmatch(r"/api/chuyen/([0-9_]+)", p)
                if m:
                    ct = nk.chi_tiet(m.group(1))
                    return self._gui(200, ct) if ct else self._gui(404, {"loi": "khong co chuyen nay"})
                m = re.fullmatch(r"/anh/([0-9A-Za-z_]+\.jpg)", p)
                if m:
                    return self._file(os.path.join(thu_muc_anh, m.group(1)), cache=True)
                m = re.fullmatch(r"/ban_do/(\d+)/(\d+)/(\d+)\.png", p)
                if m:
                    return self._file(os.path.join(thu_muc_ban_do, *m.groups()) + ".png", cache=True)
                if p == "/api/thong_tin":
                    return self._gui(200, {"ban_do_offline": os.path.isdir(thu_muc_ban_do),
                                           "luong": sorted(hop_dong.tat_ca())})
                return self._gui(404, {"loi": "khong co duong dan nay"})
            except (BrokenPipeError, ConnectionResetError):
                pass

        def _sse(self):
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Connection", "keep-alive")
            self.end_headers()
            try:
                while True:
                    snap = bus.anh_chup()
                    snap["tg"] = time.time()
                    snap["chuyen"] = nk.chuyen
                    data = json.dumps(snap, ensure_ascii=False, separators=(",", ":"))
                    self.wfile.write(f"data: {data}\n\n".encode("utf-8"))
                    self.wfile.flush()
                    time.sleep(0.1)
            except (BrokenPipeError, ConnectionResetError, OSError):
                pass

    return Handler


def main():
    ap = argparse.ArgumentParser(description="App Hoc tu duong tren Pi")
    ap.add_argument("--cong", type=int, default=8000, help="cong web")
    ap.add_argument("--nghe", default="0.0.0.0", help="dia chi nghe (0.0.0.0: dien thoai trong cung mang vao duoc)")
    ap.add_argument("--nhat-ky", default="data/nhat_ky", help="thu muc nhat ky chuyen di")
    ap.add_argument("--anh", default="data/anh", help="thu muc anh vision chup (vision chay_xe.sh: ../data/anh)")
    ap.add_argument("--ban-do", default="data/ban_do", help="thu muc ban do offline")
    args = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

    nk = NhatKy(args.nhat_ky)
    bus = TheoDoiBus(on_goi=nk.on_goi)
    bus.start()
    nk.mo_chuyen()

    def suc_khoe_dinh_ky():
        while True:
            time.sleep(1.0)
            nk.cap_nhat_suc_khoe(bus.anh_chup()["suc_khoe"])

    threading.Thread(target=suc_khoe_dinh_ky, daemon=True).start()

    srv = ThreadingHTTPServer((args.nghe, args.cong), tao_handler(bus, nk, args.anh, args.ban_do))
    srv.daemon_threads = True

    def dung(*_):
        threading.Thread(target=srv.shutdown, daemon=True).start()

    signal.signal(signal.SIGTERM, dung)
    log.info("App: http://%s:%d  (nhat ky %s, anh %s)", args.nghe, args.cong, args.nhat_ky, args.anh)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        nk.dong_chuyen()
        bus.dung()


if __name__ == "__main__":
    main()
