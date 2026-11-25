# imu — phanh gấp, bứt tốc, đánh võng, ngã xe (MPU-6050)

Đọc MPU-6050 (6 trục, I2C), phát hiện các hành vi nguy hiểm trong bản mô tả sản phẩm: phanh gấp, bứt tốc, lạng lách/đánh võng, ngã xe. Module nào cần thì nghe (cảnh báo, nhật ký hành trình...).
Người phụ trách: (điền)

> **Hợp đồng ở đây là BẢN NHÁP**, dựa trên danh sách tính năng sản phẩm và `app/tools/mpu6050.py` (DIEN-01, đang viết). Chủ module chốt lại tên trường và ngưỡng, rồi xoá dòng này. Muốn thêm trường (ví dụ "chuyển hướng bất thường") thì cứ thêm theo `quytac.md` mục 4a. Khi code xong thì chuyển `mpu6050.py` vào thư mục này.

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

Một chỗ phải chốt: các trường bool chỉ đúng trong một khoảnh khắc. Gửi 20 lần/giây thì không mất, nhưng nếu bên nhận cần thấy lâu hơn thì phải **giữ `true` thêm một khoảng** (bao lâu?) rồi ghi vào đây.

## Đầu vào

Không có.

## Chạy

- Hiện tại: `sudo ~/mpu-venv/bin/python -u app/tools/mpu6050.py --bus 0 --address 0x68` (in CSV ra màn hình). Khi chuyển vào `imu/`: `.venv/bin/python -m imu.imu`.

## Đã thử / còn thiếu

- **Còn thiếu:**
  - Vòng gửi 20 gói/giây bằng `common.bus.Publisher("imu")`, đọc cảm biến 100 lần/giây ở luồng riêng.
  - Gửi `ok: false` khi I2C lỗi, không thoát.
  - `chay_xe.sh`, `imu.service`.
  - `kiem_tra imu` phải **DAT**.
