# output — quyết định cảnh báo, điều khiển LED, còi, OLED

Nghe các luồng cảm biến, quyết định cảnh báo gì, rồi bật LED, còi và hiện lên OLED cho người lái.
Người phụ trách: Thăng

> Code: `output.py`. **Đã làm:** LED trái/phải theo mức điểm mù, còi mức 2–3, còi nhắc cài quai, báo lỗi khi mất vision, luồng `output`. **Chưa làm:** OLED, quá tốc độ, cảnh báo IMU ra đèn/còi.

## Phần cứng (theo danh mục linh kiện)

| Linh kiện | Vị trí | Dùng cho | Điều khiển |
|---|---|---|---|
| 2 đèn LED 12 V, 3–5 W, màu đỏ | Chân gương chiếu hậu trái và phải | Điểm mù và hành vi nguy hiểm, **theo bên trái/phải** | Mỗi đèn một module MOSFET AOD4184 (kích được bằng 3,3 V) |
| Còi buzzer KY-012, 5 V | Sau mặt nạ xe | Quá tốc độ, chưa cài quai, giảm tốc đột ngột | MOSFET AOD4184 thứ 3 |
| OLED SSD1306 / SH1106 0,96"–1,3", I2C | Giữa ghi-đông | Tốc độ và biểu tượng cảnh báo | I2C |

Chân GPIO ghi trong `chay_xe.sh` (số sysfs, PLn = 352 + n). Hiện chỉ biết **chân 7 = PL4 = GPIO 356** (`vision/tools/mofset/mofset.py`: LED đỏ + còi KY-012 chung một MOSFET), đang dùng làm còi. **LED trái, LED phải: chưa có số chân** (để -1: chỉ ghi log). Không cần `sudo`: `/sys/class/gpio/export` thuộc nhóm `dialout`.

## Cảnh báo phải làm

| Cảnh báo | Lấy từ luồng | Xuất ra |
|---|---|---|
| Điểm mù xe lớn, mức 0–3 mỗi bên (đặc tả 0.2 mục 6) | `vision`: `muc_trai`, `muc_phai` | LED bên tương ứng (nháy chậm / nháy nhanh / sáng liên tục), còi ở mức 2–3 |
| Quá tốc độ | `gps`: `toc_do_kmh` + tốc độ giới hạn từ biển báo (`vision_bien_bao`, chưa có) | Còi, OLED |
| Chưa đội mũ / chưa cài quai trước khi khởi hành | `helmet`: `ok`, `cai_quai` | Còi, OLED |
| Phanh gấp, bứt tốc, đánh võng, ngã | `imu` | LED, còi, OLED (chủ module chốt) |
| Tốc độ hiện tại | `gps`: `toc_do_kmh` | OLED |
| Sắp tắt máy | `nguon`: `sap_tat`, `giay_con_lai` | OLED |
| **Mất cảm biến / mất luồng** | `ok: false` hoặc `sub.mat(msg)` ở bất kỳ luồng nào | Biểu tượng lỗi trên OLED, **không được coi là an toàn** |

## Đầu vào

Nghe các luồng `vision`, `gps`, `helmet`, `imu`, `nguon`. Thời hạn và ý nghĩa các trường xem trong README của từng module.

Nghe nhiều luồng cùng lúc: tạo mỗi luồng một `Subscriber`, rồi trong vòng lặp gọi `recv(timeout=0)` cho từng cái.

**Bắt buộc:**

- Mỗi đầu vào có ba trạng thái phải xử lý khác nhau:
  - **có dữ liệu** (`ok: true`, gói chưa quá hạn);
  - **mất cảm biến** (`ok: false`);
  - **mất luồng** (`sub.mat(msg)`: quá hạn không có gói).

  Hai trường hợp sau phải **báo lỗi cho người lái**, **không được coi là an toàn / mức 0**.
- `muc_trai` / `muc_phai` là `null` nghĩa là vision **chưa tính được**, không phải mức 0.
- Chống nhấp nháy (lên 0,3 s, xuống 1 s) **đã làm ở vision**: output bật đèn thẳng theo `muc_trai` / `muc_phai`.

| Mức | LED bên đó | Còi |
|---|---|---|
| 0 | tắt | im |
| 1 | nháy chậm (1 Hz) | im |
| 2 | nháy nhanh (4 Hz) | bíp 0,15 s mỗi 0,5 s |
| 3 | sáng liên tục | kêu liên tục |
| mất vision / `ok: false` | cả hai đèn chớp ngắn 0,1 s mỗi giây (báo lỗi) | im |
| chưa cài quai (`helmet` ok) và xe chạy ≥ 5 km/h (`gps` ok) | | bíp 0,1 s mỗi 3 s |

## Đầu ra (hợp đồng, khớp `hop_dong.py`)

- **Luồng `output`, cổng 5606.** Gửi đều **5 gói/giây**. **Bên nhận:** quá **1,0 s** không có gói thì coi là mất.
- Dùng cho app (trang Tình trạng, chip "Đèn / còi") và để biết đèn/còi đang làm gì khi soi lỗi.

```json
{"v":1,"src":"output","seq":40,"t":512.3,"ok":true,"den_trai":2,"den_phai":0,"coi":"muc2",
 "chan_thieu":["led_trai","led_phai"],"luong_loi":["imu: ok=false","nguon: mat luong"]}
```

| Trường | Kiểu | Ý nghĩa |
|---|---|---|
| `ok` | bool | `false` khi có chân GPIO đã khai báo mà ghi không được |
| `den_trai`, `den_phai` | số nguyên | Đèn đang bật theo mức nào: 0–3, `-1` = đang báo lỗi (mất vision) |
| `coi` | chuỗi hoặc `null` | `muc2`, `muc3`, `cai_quai`, `null` = im |
| `chan_thieu` | danh sách chuỗi | Đèn/còi chưa khai báo chân (chỉ ghi log) |
| `luong_loi` | danh sách chuỗi | Luồng đang mất hoặc `ok: false` |

## Chạy

- Trên xe: `./output/chay_xe.sh` (sửa `LED_TRAI`, `LED_PHAI`, `COI` ở đầu file) hoặc systemd `output.service`.
- Thử trên bàn, không bật chân nào: `./output/chay_xe.sh --coi -1`.

## Đã thử (28/11/2026)

- Chạy `--coi -1` cùng vision trên video Sài Gòn: `kiem_tra output 12` **DAT** (5,0 gói/s). Đèn đi đúng theo mức vision: `-1` lúc chưa có vision → 0 → 1 → 3 (còi `muc3`) → 2 → 0, rồi `-1` khi tắt vision.
- **Chưa thử bật chân thật** (lúc thử là nửa đêm, không cho còi kêu).

## Còn phải chốt

- Số chân GPIO của LED trái, LED phải; OLED (loại, địa chỉ I2C). Code mũ của Minh dùng màn ST7789 SPI, còn danh mục linh kiện ghi OLED SSD1306 I2C: chốt dùng màn nào. Pi hiện chưa bật SPI.
- "Khoá đề" khi chưa cài quai: có làm không.