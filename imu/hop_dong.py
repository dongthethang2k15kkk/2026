# BAN NHAP, chu module IMU chot. Giai thich: imu/README.md, muc "Dau ra".
# Ten truong theo tinh nang trong ban mo ta san pham: phanh gap, but toc, danh vong (lang lach), nga.
# Sua truong nao thi sua ca README, cung commit.
HOP_DONG = {
    "src": "imu",
    "v": 1,
    "cong": 5604,
    "tan_so_hz": 20,
    "het_han_s": 0.5,
    "truong": {
        "ok": bool,                 # false: khong doc duoc MPU-6050 (I2C loi, chua hieu chuan)
        "nga": bool,                # xe dang nga
        "phanh_gap": bool,          # dang giam toc dot ngot
        "but_toc": bool,            # dang tang toc dot ngot
        "danh_vong": bool,          # lang lach: lac qua lai lien tiep
        "ax_mps2": (float, None),   # gia toc doc than xe, +X huong truoc; null khi ok = false
    },
}
