# Hop dong goi tin helmet -> output, nhat_ky. Giai thich: helmet/README.md, muc "Dau ra".
# Day la goi phia Pi (helmet_receiver.py) gui di, KHONG phai goi BLE cua ESP32 (helmet_protocol.h).
# Sua truong nao thi sua ca README, cung commit.
HOP_DONG = {
    "src": "helmet",
    "v": 1,
    "cong": 5603,
    "tan_so_hz": 5,
    "het_han_s": 1.0,
    "truong": {
        "ok": bool,                     # true: biet trang thai mu (xem README: mu ngu sau, goi thua)
        "cai_quai": (bool, None),       # null khi ok = false (khong biet)
        "pin_phan_tram": (int, None),   # 0-100, null khi mu chua do duoc pin hoac ok = false
        "tuoi_goi_s": (float, None),    # bao nhieu giay tu goi BLE cuoi cua mu; null khi chua nhan goi nao
    },
}
