# ATGT 2026 — cảnh báo điểm mù xe lớn cho xe máy

Bộ kit an toàn giao thông thông minh cho học sinh đi xe hai bánh (chủ đề "Học đường – Học từ đường").
Bộ não là Orange Pi 4 Pro (NPU A733) trong hộp trung tâm trên xe. Các chức năng:
- cảnh báo điểm mù xe lớn;
- nhận diện biển báo, cảnh báo quá tốc độ;
- kiểm tra mũ bảo hiểm và quai;
- phát hiện phanh gấp, bứt tốc, đánh võng, ngã;
- ghi hành trình, đồng bộ lên app "Học từ đường" cho học sinh và phụ huynh.

**Người mới đọc theo thứ tự:** file này → [quytac.md](quytac.md) (**mọi quy tắc**, kể cả khi nhờ AI viết code) → README của module mình làm. Muốn dùng dữ liệu của module khác thì chỉ cần đọc mục **"Đầu ra"** trong README của module đó.

**Test app:** [docs/huong_dan_test_app.md](docs/huong_dan_test_app.md). Tiến độ mới nhất: [docs/bao_cao_28_11_2026.md](docs/bao_cao_28_11_2026.md).

## Sơ đồ

```
Camera ───────────► vision  ─┐  luồng vision (5601)
GPS NEO-6M ───────► gps     ─┤  luồng gps (5602)            ┌─► output  (LED, còi, OLED)
Mũ: ESP32 ~BLE~──► helmet  ─┼─ multicast nội bộ Pi ───────┼─► nhat_ky (hành trình → app)
MPU-6050 ─────────► imu     ─┤  luồng helmet (5603), imu (5604)  └─► vision (nghe gps) ...
Chìa khoá (ACC) ──► nguon   ─┘  luồng nguon (5605)      output (5606), app (web 8000)
```

Mỗi khối là một tiến trình riêng, do systemd chạy. Các khối chỉ nói chuyện qua gói JSON, định dạng cố định ghi trong `<module>/hop_dong.py` (gửi sai thì bị chặn). **Ai cần luồng nào thì tự nghe**, và được tự thêm luồng hay module mới (`quytac.md` mục 4a). Danh sách luồng: `python3 -m common.bus bang`.

## Module

| Thư mục | Làm gì | Ngôn ngữ | Trạng thái |
|---|---|---|---|
| [vision/](vision/README.md) | Camera, YOLO26 trên NPU, theo dõi xe, vùng mù, mức cảnh báo 0–3, chụp ảnh | C++ | Chạy được trên video; chưa thử camera thật |
| [gps/](gps/README.md) | GPS NEO-6M qua UART (tốc độ, vị trí) | Python | Gửi gói, DAT; chưa thử ngoài trời có fix |
| [helmet/](helmet/README.md) | Mũ bảo hiểm: firmware ESP32 + nhận BLE trên Pi | C++ (ESP32) + Python | Gửi gói, DAT; chưa thử với mũ thật |
| [imu/](imu/README.md) | MPU-6050: phanh gấp, bứt tốc, đánh võng, ngã | Python | Gửi gói, DAT; MPU-6050 không trả lời trên i2c-0 |
| [output/](output/README.md) | LED gương trái/phải, còi theo mức cảnh báo | Python | Chạy được (thử không bật chân); thiếu chân LED, OLED |
| [nguon/](nguon/README.md) | Báo chìa, giữ nguồn bằng rơ-le, tắt Pi an toàn | Python | Hợp đồng nháp, chưa có code (thiếu số chân) |
| [app/](app/README.md) | App "Học từ đường": radar, nhật ký chuyến đi, học từ ảnh thật, tình trạng module, phát lại | Python + web | Chạy được trên Pi |
| [nhat_ky/](nhat_ky/README.md) | Ghi hành trình | | Gộp vào `app/` |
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
