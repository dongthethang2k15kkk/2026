# imu — phanh gấp, bứt tốc, đánh võng, ngã xe (MPU-6050)

Đọc MPU-6050 (6 trục, I2C), phát hiện các hành vi nguy hiểm trong bản mô tả sản phẩm: phanh gấp, bứt tốc, lạng lách/đánh võng, ngã xe. Module nào cần thì nghe (cảnh báo, nhật ký hành trình...).
Người phụ trách: Thăng (nối bus); đọc MPU-6050 (DIEN-01): nhóm

> Code đọc cảm biến: `mpu6050.py` (DIEN-01, chuyển từ `app/tools/`). Gửi gói: `imu.py`.

## Phần cứng

- MPU-6050 (6 trục: gia tốc + gyro), I2C bus 0, địa chỉ `0x68`. Bắt cứng lên khung, trong hộp trung tâm.
- Lắp sao cho +X hướng về trước, +Y sang trái, +Z lên trên; lắp khác thì đổi `axes`.
- Hiệu chuẩn khi xe đứng yên, dựng thẳng, đặt trên mặt phẳng.
- Quyền: cho người chạy vào nhóm `i2c`, thay vì chạy bằng `sudo`.
- Thư viện `smbus2` đã có trong venv chung `MAIN/.venv` (xem `quytac.md` mục 2b). Không dùng `~/mpu-venv` nữa.

## Đầu ra (hợp đồng, khớp `hop_dong.py`)

- **Cổng 5604.** Đọc cảm biến khoảng 100 lần/giây, nhưng **gửi đều 20 gói/giây**.
- **Bên nhận:** quá **0,5 s** không có gói thì coi là mất IMU.

```json
{"v":1,"src":"imu","seq":40,"t":9001.120,"ok":true,"nga":false,"phanh_gap":true,"but_toc":false,"danh_vong":false,"ax_mps2":-6.8}
```

| Trường | Kiểu | Đơn vị | Ý nghĩa | Khi nào `null` |
|---|---|---|---|---|
| `ok` | bool | | `false` khi không đọc được I2C hoặc chưa hiệu chuẩn | |
| `nga` | bool | | Xe đang ngã (`fall` trong `IMUDetector`) | |
| `phanh_gap` | bool | | Đang giảm tốc đột ngột (`ax_mps2` dưới ngưỡng âm, ngưỡng chủ module chốt) | |
| `but_toc` | bool | | Đang tăng tốc đột ngột (`ax_mps2` trên ngưỡng dương) | |
| `danh_vong` | bool | | Lạng lách: lắc qua lại liên tiếp ≥ 3 lần (`swerve`) | |
| `ax_mps2` | số | m/s² | Gia tốc dọc thân xe, dương là tăng tốc về trước | `ok: false` |

Khi `ok: false` thì các trường bool gửi `false`. Bên nhận phải xét `ok` trước.

Các trường bool được **giữ `true` thêm 1 s** sau lần cuối điều kiện đúng (tham số `--giu-s`), nên bên nhận nghe 20 gói/s không lỡ sự kiện. Bên nhận muốn đếm sự kiện thì đếm cạnh lên (`false` → `true`).

## Đầu vào

Không có.

## Chạy

- Trên xe: `./imu/chay_xe.sh` hoặc systemd `imu.service`. Thử tay: `python3 -m imu.imu --bus 0 --address 0x68 --axes 1 2 3`.
- Không cần `sudo` (người chạy trong nhóm `i2c`). Không dùng `~/mpu-venv` nữa.
- Lúc bật: hiệu chuẩn khi xe đứng yên, dựng thẳng; không đạt sau 5 lần (ví dụ xe đang nghiêng trên chân chống) thì chạy với độ lệch 0 và ghi cảnh báo vào log.
- Ngưỡng (đổi bằng tham số): phanh gấp `ax <= -3,5 m/s²`, bứt tốc `ax >= 3,0 m/s²`. **Các cờ bool được giữ `true` thêm 1 s** (`--giu-s`) để bên nhận không lỡ.
- I2C lỗi: gửi `ok: false`, cứ 2 s mở lại. Quá 0,3 s không đọc được mẫu mới cũng báo `ok: false`.

## Đã thử (28/11/2026)

- `kiem_tra imu 15` **DAT** (20,1 gói/s, 0 gói sai).
- **MPU-6050 không trả lời ở `/dev/i2c-0`, địa chỉ 0x68** (`Errno 22`), nên luồng đang gửi `ok: false`. Cần xem lại dây hoặc bus I2C (Pi đã bật overlay `i2c0`).
- Ngưỡng phanh gấp / bứt tốc là giả định, chỉnh từ log khi chạy xe.