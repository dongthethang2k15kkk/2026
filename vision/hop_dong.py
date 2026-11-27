# Hop dong goi tin vision -> cac module khac. Giai thich tung truong: vision/README.md, muc "Dau ra".
# Code C++ dung goi: src/io/vision_message.cpp. Sua truong nao thi sua ca 3 cho, cung commit.
HOP_DONG = {
    "src": "vision",
    "v": 1,
    "cong": 5601,
    "tan_so_hz": 5,     # moi khung mot goi (~20/s); mat camera van gui 5 goi/s
    "het_han_s": 0.5,
    "truong": {
        "ok": bool,                 # false: camera rot / chua len -> KHONG thay gi
        "fps": float,
        "tre_ms": float,            # -1 khi khong do
        "anh": [int],               # [rong, cao] cua anh ma "khung" dua vao
        "muc_trai": (int, None),    # 0-3 (da chong nhap nhay), null = chua tinh duoc (ok = false)
        "muc_phai": (int, None),
        "giu_trai": bool,           # dang giu canh bao vi xe lon vua mat dau o ben do (chot trang thai)
        "giu_phai": bool,
        "anh_canh_bao": (str, None),  # ten file anh chup luc vua len muc >= 2 (trong ~2 s sau do), null = khong
        "xe": [{
            "id": int,
            "lop": str,             # car / bus / truck
            "diem": float,
            "khung": [float],       # [x0, y0, x1, y1] diem anh
            "tau": (float, None),   # giay toi va cham, null = khong tinh duoc
            "lon": bool,            # xe lon (bus / truck)
            "muc": int,             # muc tho cua rieng xe nay 0-3 (chua chong nhap nhay)
            "vung": (str, None),    # P0 / P / T / S / goc / hong / toi; null = khong o vung nao
            "ben": (str, None),     # trai / phai / giua; null = khong o vung nao
            "nan_lai_s": (float, None),  # da o trong vung mu bao lau; null = khong o trong vung
            "x_m": (float, None),   # tam duoi xe, met, duong = ben phai (THU LUONG); null = khong do duoc
            "z_m": (float, None),   # khoang cach toi duoi xe, met (THU LUONG)
            "dai_m": (float, None), # chieu dai, rong xe dung de ve (theo nhan)
            "rong_m": (float, None),
        }],
    },
}
