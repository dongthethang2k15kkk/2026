# Hop dong goi tin output -> nhat_ky, app. Giai thich: output/README.md, muc "Dau ra".
# Sua truong nao thi sua ca README va output/output.py, cung commit.
HOP_DONG = {
    "src": "output",
    "v": 1,
    "cong": 5606,
    "tan_so_hz": 5,
    "het_han_s": 1.0,
    "truong": {
        "ok": bool,                 # false: co chan GPIO da khai bao ma ghi khong duoc
        "den_trai": int,            # dang bat den trai theo muc nao: 0 tat, 1 nhay cham, 2 nhay nhanh, 3 sang; -1 = bao loi
        "den_phai": int,
        "coi": (str, None),         # "muc2" / "muc3" / "cai_quai" / null (im)
        "chan_thieu": [str],        # den / coi chua khai bao chan GPIO (chi ghi log, khong bat duoc)
        "luong_loi": [str],         # luong dang mat hoac ok = false, vd "vision: mat luong", "gps: ok=false"
    },
}
