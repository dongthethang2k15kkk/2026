# output — quyết định cảnh báo, điều khiển LED, còi, OLED

Nghe các luồng cảm biến, quyết định cảnh báo gì, rồi bật LED, còi và hiện lên OLED cho người lái.
Người phụ trách: (điền)

> Chưa có code. Danh sách cảnh báo dưới đây lấy từ bản mô tả sản phẩm và danh mục linh kiện. Chủ module chốt ngưỡng và cách hiển thị.

## Phần cứng (theo danh mục linh kiện)

| Linh kiện | Vị trí | Dùng cho | Điều khiển |
|---|---|---|---|
| 2 đèn LED 12 V, 3–5 W, màu đỏ | Chân gương chiếu hậu trái và phải | Điểm mù và hành vi nguy hiểm, **theo bên trái/phải** | Mỗi đèn một module MOSFET AOD4184 (kích được bằng 3,3 V) |
| Còi buzzer KY-012, 5 V | Sau mặt nạ xe | Quá tốc độ, chưa cài quai, giảm tốc đột ngột | MOSFET AOD4184 thứ 3 |
| OLED SSD1306 / SH1106 0,96"–1,3", I2C | Giữa ghi-đông | Tốc độ và biểu tượng cảnh báo | I2C |

Chân GPIO: sơ đồ đọc được **chân 7** cho một MOSFET. Các chân còn lại cần xác nhận, rồi ghi vào `config/output.ini`.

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
- Chống nhấp nháy theo đặc tả 0.1: lên mức phải đúng liên tục 0,3 s, xuống mức phải đúng liên tục 1 s.

## Đầu ra

Hiện chưa gửi luồng nào. Nếu module khác cần biết đang cảnh báo gì (ví dụ `nhat_ky` ghi lại, hay gửi lên mũ để rung) thì thêm luồng `output` theo `quytac.md` mục 4a.

## Còn phải chốt

- **"Khoá đề" khi chưa cài quai** (bản mô tả ghi "cảnh báo/khoá đề theo thiết kế"): có làm không? Nếu làm thì cần thêm mạch cắt đề; sơ đồ hiện chưa có.
- Số chân GPIO của 3 MOSFET và địa chỉ I2C của OLED.
