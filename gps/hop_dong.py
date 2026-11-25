# Hop dong goi tin gps -> vision. Giai thich tung truong: gps/README.md, muc "Dau ra".
# Sua truong nao thi sua ca README, cung commit.
HOP_DONG = {
    "src": "gps",
    "v": 1,
    "cong": 5602,
    "tan_so_hz": 5,
    "het_han_s": 1.0,
    "truong": {
        "ok": bool,                     # true: co fix hop le va du lieu chua cu (<= 3 s)
        "lat": (float, None),           # do thap phan, null khi chua tung co fix
        "lng": (float, None),
        "toc_do_kmh": (float, None),    # null khi ok = false
        "tuoi_fix_s": (float, None),    # bao nhieu giay tu cau RMC hop le gan nhat, null khi chua co
    },
}
