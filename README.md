# ATGT 2026 — cảnh báo điểm mù xe lớn cho xe máy

Bộ não là Orange Pi 4 Pro (NPU A733) gắn trên xe máy. Camera nhìn phía trước nhận diện xe tải, xe buýt, ô tô; tính vùng mù; cảnh báo người lái.

**Người mới đọc theo thứ tự:** file này → [quytac.md](quytac.md) (**mọi quy tắc**, kể cả khi nhờ AI viết code) → README của module mình làm. Muốn dùng dữ liệu của module khác thì chỉ cần đọc mục **"Đầu ra"** trong README của module đó.

## Sơ đồ

```
Camera IP ──LAN──► vision (C++) ──UDP 5601──┐
                     ▲                      ▼
          GPS ───────┘ UDP 5602          output (LED, còi, OLED)
    Mũ (ESP32, BLE) ──► helmet ──UDP 5603──►┘
            MPU-6050 ──► imu ────UDP 5604──►┘
```

Mỗi khối là một tiến trình riêng, do systemd chạy. Các khối chỉ nói chuyện qua gói JSON (UDP 127.0.0.1), định dạng cố định ghi trong `<module>/hop_dong.py`, gửi sai thì bị chặn. Bảng cổng: `python3 -m common.bus bang`.

## Module

| Thư mục | Làm gì | Ngôn ngữ | Trạng thái |
|---|---|---|---|
| [vision/](vision/README.md) | Camera, YOLO26 trên NPU, theo dõi xe, vùng mù | C++ | Chạy được, chưa thử camera thật |
| [gps/](gps/README.md) | GPS NEO-6M qua UART (tốc độ, vị trí) | Python | Hợp đồng chốt; có `GPSWorker`, chưa gửi gói |
| [helmet/](helmet/README.md) | Mũ bảo hiểm: cảm biến quai, BLE | C++ (ESP32) + Python | Hợp đồng nháp, chưa có code |
| [imu/](imu/README.md) | MPU-6050: ngã xe, đánh lái | Python | Hợp đồng nháp; code đang viết ở `app/tools/mpu6050.py` |
| [output/](output/README.md) | LED, còi, OLED theo mức cảnh báo | Python | Đã ghi đầu vào, chưa có code |
| [common/](common/bus.py) | Gửi/nhận gói, kiểm hợp đồng (`bang`, `nghe`, `kiem_tra`) | Python | Xong |
| [config/](config/) | Cấu hình của xe: camera, tham số thuật toán | | |
| [docs/](docs/) | Đặc tả thuật toán, đấu nối camera | | |

## Chạy nhanh

```bash
cd ~/ATGT2026/MAIN/vision && make && ./chay_xe.sh -http 8080
# cửa sổ khác:
cd ~/ATGT2026/MAIN && python3 -m common.bus kiem_tra vision 30
```

`npu-yolo26/` (SDK, model NPU, video thử) không có trên git, phải chép riêng vào `MAIN/npu-yolo26/`.
