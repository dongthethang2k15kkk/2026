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
        "muc_trai": (int, None),    # 0-3, null = chua tinh duoc (chua lam buoc 3d)
        "muc_phai": (int, None),
        "xe": [{
            "id": int,
            "lop": str,             # car / bus / truck
            "diem": float,
            "khung": [float],       # [x0, y0, x1, y1] diem anh
            "tau": (float, None),   # giay toi va cham, null = khong tinh duoc
        }],
    },
}
