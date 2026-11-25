# BAN NHAP, chu module IMU chot. Giai thich: imu/README.md, muc "Dau ra".
# Hop dong goi tin imu -> output. Sua truong nao thi sua ca README, cung commit.
HOP_DONG = {
    "src": "imu",
    "v": 1,
    "cong": 5604,
    "tan_so_hz": 20,
    "het_han_s": 0.5,
    "truong": {
        "ok": bool,                 # false: khong doc duoc MPU-6050 (I2C loi, chua hieu chuan)
        "nga": bool,                # xe dang nga
        "danh_lai": bool,           # dang danh lai gap (lac qua lai >= 3 lan)
        "ax_mps2": (float, None),   # gia toc doc than xe, +X huong truoc; null khi ok = false
    },
}
