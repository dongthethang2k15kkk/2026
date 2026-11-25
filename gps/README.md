# gps — tốc độ và vị trí xe máy

Đọc GPS NEO-6M qua UART, gửi tốc độ và vị trí. Những module có thể cần: vision (chốt trạng thái điểm mù, đặc tả 0.2 mục 6), output (hiện tốc độ lên OLED, cảnh báo quá tốc độ), nhat_ky (hành trình, gắn biển báo với vị trí).
Người phụ trách: (điền)

## Phần cứng

- NEO-6M (GY-GPS6MV2, anten gốm rời, có pin dự phòng), ốp ở đầu xe cạnh màn hình.
- Nối UART7 của Pi: chân 8 (TX), chân 10 (RX); cổng `/dev/ttyS7`, 9600 baud.
- Người chạy cần quyền đọc cổng (nhóm `dialout`).
- NEO-6M mặc định cập nhật 1 lần/giây.

## Đầu ra (hợp đồng, khớp `hop_dong.py`)

- **Cổng 5602.** Gửi đều **5 gói/giây**, kể cả khi chưa có fix (lúc đó `ok: false`).
- **Bên nhận:** quá **1,0 s** không có gói thì coi là mất GPS.
- GPS chỉ có dữ liệu mới 1 lần/giây. Các gói ở giữa gửi lại giá trị cũ kèm `tuoi_fix_s` tăng dần, để bên nhận biết dữ liệu đã cũ bao lâu.

```json
{"v":1,"src":"gps","seq":120,"t":8553.541,"ok":true,"lat":21.030012,"lng":105.850345,"toc_do_kmh":32.5,"tuoi_fix_s":0.4}
```

| Trường | Kiểu | Đơn vị | Ý nghĩa | Khi nào `null` |
|---|---|---|---|---|
| `ok` | bool | | `true` khi có fix hợp lệ (RMC trạng thái `A`) **và** fix chưa cũ quá 3 s | |
| `lat`, `lng` | số | độ thập phân | Vị trí fix gần nhất. Khi `ok: false` vẫn giữ vị trí cuối, nếu đã từng có | Chưa từng có fix |
| `toc_do_kmh` | số | km/h | Tốc độ; dưới 2 km/h thì ghi 0 (lọc nhiễu khi đứng yên) | `ok: false` |
| `tuoi_fix_s` | số | giây | Thời gian từ câu RMC hợp lệ gần nhất | Chưa từng có fix |

## Đầu vào

Không có.

## Chạy

- **Đọc GPS, chưa gửi gói:** `cd ~/ATGT2026/MAIN && python3 -m gps.gps`. Lệnh này in ra màn hình, là phần thử sẵn có trong `gps.py`.
- **Thử trên bàn, không cần GPS:** cho `GPSWorker` đọc từ file NMEA ghi sẵn thay cho cổng UART (chưa có).

## Đã thử / còn thiếu

- Đã có `GPSWorker`: đọc RMC ở luồng riêng, kiểm checksum, tự mở lại cổng khi lỗi, đánh dấu dữ liệu cũ sau 3 s.
- **Còn thiếu:**
  - Vòng gửi gói 5 lần/giây bằng `common.bus.Publisher("gps")`. Lấy từ `get_latest_data()`: `valid` → `ok`, `current_speed` → `toc_do_kmh`, `tuoi_fix_s` = `time.monotonic() - last_update`.
  - Đổi `print` sang `logging`.
  - `chay_xe.sh`, `gps.service`.
  - Chạy `python3 -m common.bus kiem_tra gps 30` cho tới khi **DAT**, thử cả lúc rút dây GPS.
