"""Doc va kiem hop dong goi tin cua cac module.

Moi module gui goi tin co file <module>/hop_dong.py khai bao:

    HOP_DONG = {
        "src": "gps",          # trung ten thu muc
        "v": 1,                # phien ban, doi nghia/xoa truong thi tang
        "cong": 5602,          # cong UDP 127.0.0.1, moi module mot cong
        "tan_so_hz": 5,        # gui DEU it nhat bay nhieu goi/giay, ke ca khi khong co gi moi
        "het_han_s": 1.0,      # ben nhan: qua bay nhieu giay khong co goi moi = mat module
        "truong": {            # cac truong rieng (v, src, seq, t do bus.py tu them)
            "ok": bool,
            "lat": (float, None),          # tuple: mot trong cac kieu
            "xe": [{"id": int}],           # list: moi phan tu theo mau ben trong
            "anh": [int],
        },
    }

Kieu: bool, int, float (nhan ca so nguyen), str, None, [mau], {ten: kieu}.
Moi truong khai bao deu BAT BUOC co mat (co the la None neu kieu cho phep).
"""
import importlib.util
import os

MAIN = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TRUONG_CHUNG = {"v": int, "src": str, "seq": int, "t": float}

_cache = {}


def doc(src):
    """Hop dong cua module src (dict). Khong co thi KeyError."""
    if src not in _cache:
        path = os.path.join(MAIN, src, "hop_dong.py")
        if not os.path.isfile(path):
            raise KeyError(f"module '{src}' chua co {src}/hop_dong.py")
        spec = importlib.util.spec_from_file_location(f"_hop_dong_{src}", path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        hd = mod.HOP_DONG
        if hd.get("src") != src:
            raise ValueError(f"{path}: HOP_DONG['src'] phai la '{src}'")
        for k in ("v", "cong", "tan_so_hz", "het_han_s", "truong"):
            if k not in hd:
                raise ValueError(f"{path}: thieu '{k}'")
        _cache[src] = hd
    return _cache[src]


def tat_ca():
    """{src: hop dong} cua moi thu muc trong MAIN co hop_dong.py. Kiem cong khong trung."""
    out = {}
    for name in sorted(os.listdir(MAIN)):
        if name != "common" and os.path.isfile(os.path.join(MAIN, name, "hop_dong.py")):
            out[name] = doc(name)
    cong = {}
    for src, hd in out.items():
        if hd["cong"] in cong:
            raise ValueError(f"cong {hd['cong']} bi trung: {cong[hd['cong']]} va {src}")
        cong[hd["cong"]] = src
    return out


def _ten_kieu(k):
    if k is None:
        return "null"
    if isinstance(k, tuple):
        return " hoac ".join(_ten_kieu(x) for x in k)
    if isinstance(k, list):
        return "list"
    if isinstance(k, dict):
        return "object"
    return {bool: "bool", int: "so nguyen", float: "so", str: "chuoi"}.get(k, str(k))


def _kiem_gia_tri(val, kieu, duong, loi):
    if isinstance(kieu, tuple):
        for k in kieu:
            sai_k = []
            _kiem_gia_tri(val, k, duong, sai_k)
            if not sai_k:
                return
        loi.append(f"{duong}: can {_ten_kieu(kieu)}, gap {val!r}"[:200])
        return
    if kieu is None:
        if val is not None:
            loi.append(f"{duong}: can null, gap {val!r}"[:200])
    elif kieu is bool:
        if not isinstance(val, bool):
            loi.append(f"{duong}: can bool, gap {val!r}"[:200])
    elif kieu is int:
        if isinstance(val, bool) or not isinstance(val, int):
            loi.append(f"{duong}: can so nguyen, gap {val!r}"[:200])
    elif kieu is float:
        if isinstance(val, bool) or not isinstance(val, (int, float)):
            loi.append(f"{duong}: can so, gap {val!r}"[:200])
    elif kieu is str:
        if not isinstance(val, str):
            loi.append(f"{duong}: can chuoi, gap {val!r}"[:200])
    elif isinstance(kieu, list):
        if not isinstance(val, list):
            loi.append(f"{duong}: can list, gap {val!r}"[:200])
        elif kieu:
            for i, x in enumerate(val):
                _kiem_gia_tri(x, kieu[0], f"{duong}[{i}]", loi)
    elif isinstance(kieu, dict):
        if not isinstance(val, dict):
            loi.append(f"{duong}: can object, gap {val!r}"[:200])
        else:
            _kiem_object(val, kieu, duong, loi)
    else:
        loi.append(f"{duong}: kieu khai bao la ({kieu!r}) trong hop_dong.py")


def _kiem_object(obj, mau, duong, loi):
    for ten, kieu in mau.items():
        p = f"{duong}.{ten}" if duong else ten
        if ten not in obj:
            loi.append(f"thieu truong '{p}'")
        else:
            _kiem_gia_tri(obj[ten], kieu, p, loi)
    for ten in obj:
        if ten not in mau:
            p = f"{duong}.{ten}" if duong else ten
            loi.append(f"truong '{p}' khong co trong hop dong (them vao hop_dong.py va README truoc)")


def kiem(src, msg):
    """Danh sach loi cua goi msg (dict) so voi hop dong cua src. Rong = dung."""
    hd = doc(src)
    loi = []
    if not isinstance(msg, dict):
        return [f"goi tin phai la JSON object, gap {type(msg).__name__}"]
    mau = dict(TRUONG_CHUNG)
    mau.update(hd["truong"])
    _kiem_object(msg, mau, "", loi)
    if msg.get("src") != src:
        loi.append(f"src phai la '{src}', gap {msg.get('src')!r}")
    if msg.get("v") != hd["v"]:
        loi.append(f"v phai la {hd['v']}, gap {msg.get('v')!r}")
    return loi
