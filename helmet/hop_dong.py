# BAN NHAP, chu module mu chot. Giai thich: helmet/README.md, muc "Dau ra".
# Day la goi phia Pi (helmet_receiver) gui cho output, KHONG phai goi BLE 4 byte cua ESP32.
# Sua truong nao thi sua ca README, cung commit.
HOP_DONG = {
    "src": "helmet",
    "v": 1,
    "cong": 5603,
    "tan_so_hz": 5,
    "het_han_s": 1.0,
    "truong": {
        "ok": bool,                     # true: dang ket noi BLE va nhip tim cua mu chua qua 3 s
        "cai_quai": (bool, None),       # null khi ok = false (khong biet)
        "pin_phan_tram": (int, None),   # 0-100, null khi mu chua do duoc pin hoac ok = false
    },
}
