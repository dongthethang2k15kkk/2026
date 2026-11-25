# BAN NHAP, chu module nguon chot. Giai thich: nguon/README.md, muc "Dau ra".
# Sua truong nao thi sua ca README, cung commit.
HOP_DONG = {
    "src": "nguon",
    "v": 1,
    "cong": 5605,
    "tan_so_hz": 5,
    "het_han_s": 1.0,
    "truong": {
        "ok": bool,                     # false: khong doc duoc GPIO bao chia
        "chia_khoa_bat": (bool, None),  # ACC co dien (da bat chia); null khi ok = false
        "sap_tat": bool,                # da rut chia, dang dem nguoc de tat Pi: module khac luu du lieu ngay
        "giay_con_lai": (float, None),  # con bao nhieu giay thi tat; null khi sap_tat = false
    },
}
