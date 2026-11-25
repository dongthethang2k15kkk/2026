# ATGT 2026 — cảnh báo điểm mù xe lớn cho xe máy

Bộ não là Orange Pi 4 Pro (NPU A733) gắn trên xe máy. Camera nhìn phía trước nhận diện xe tải, xe buýt, ô tô; tính vùng mù; cảnh báo người lái.

**Người mới đọc theo thứ tự:** file này → [docs/QUY_UOC.md](docs/QUY_UOC.md) (lối mòn khi làm module) → [docs/giao_tiep/](docs/giao_tiep/tong_quan.md) (các module nói chuyện thế nào) → README của module mình làm.

## Sơ đồ

```
Camera IP ──LAN──► vision (C++) ──UDP 5601──┐
                     ▲                      ▼
          GPS ───────┘ UDP 5602          output (LED, còi, OLED)
    Mũ (ESP32, BLE) ──► helmet ──UDP 5603──►┘
            MPU-6050 ──► imu ────UDP 5604──►┘
```

Mỗi khối là một tiến trình riêng, do systemd chạy. Các khối chỉ nói chuyện qua [hợp đồng](docs/giao_tiep/tong_quan.md): UDP 127.0.0.1, gói JSON.

## Module

| Thư mục | Làm gì | Ngôn ngữ | Trạng thái |
|---|---|---|---|
| [vision/](vision/README.md) | Camera, YOLO26 trên NPU, theo dõi xe, vùng mù | C++ | Chạy được, chưa thử camera thật |
| [gps/](gps/) | GPS NEO-6M qua UART (tốc độ, vị trí) | Python | Có `GPSWorker`, chưa gửi UDP |
| helmet/ | Mũ bảo hiểm: cảm biến quai, BLE | C++ (ESP32) + Python | Kế hoạch (`../KE_HOACH_MU_BAO_HIEM.md`) |
| imu/ | MPU-6050: ngã xe, đánh lái | Python | Đang viết (`app/tools/mpu6050.py`, chưa đưa vào cấu trúc) |
| output/ | LED, còi, OLED theo mức cảnh báo | Python | Chưa có |
| [common/](common/bus.py) | Gửi/nhận gói tin cho Python | Python | Xong |
| [config/](config/) | Cấu hình của xe: camera, tham số thuật toán | | |
| [docs/](docs/) | Đặc tả, quy ước, hợp đồng, đấu nối | | |

## Chạy nhanh

```bash
cd ~/ATGT2026/MAIN/vision && make && ./chay_xe.sh -http 8080
# cửa sổ khác:
cd ~/ATGT2026/MAIN && python3 -m common.bus nghe 5601
```

`npu-yolo26/` (SDK, model NPU, video thử) không có trên git, phải chép riêng vào `MAIN/npu-yolo26/`.
