# helmet — mũ bảo hiểm đã cài quai chưa

ESP32-C3 trên mũ đọc cảm biến quai và gửi qua BLE. Trên Pi, `helmet_receiver` nhận BLE rồi gửi trạng thái mũ cho output.
Sản phẩm dùng trạng thái này để kiểm tra mũ và quai trước khi khởi hành, và để bật còi khi chưa cài quai.
Kế hoạch chi tiết (gói BLE 4 byte, nhịp tim, thứ tự làm): `../KE_HOACH_MU_BAO_HIEM.md`.
Người phụ trách: Minh (theo kế hoạch)

> **Hợp đồng ở đây là BẢN NHÁP.** Chủ module chốt rồi xoá dòng này.
> Kế hoạch mũ ghi thư mục `an_toan_giao_thong_2026/helmet/`. Nhóm đã chốt gốc là `MAIN/`, nên code để ở **`MAIN/helmet/`**: `firmware/` cho ESP32, phần Pi để ở gốc thư mục này.

## Phần cứng

- ESP32-C3 SuperMini (có BLE), gắn trên mũ.
- Cảm biến quai: công tắc lưỡi gà (reed switch) MKA14103, thường mở, kèm nam châm neodymium Ø5×2 mm. Ngậm ở khoá và chốt gài quai; không tốn điện khi chờ.
- Nguồn: pin LiPo 3,7 V 400–500 mAh + mạch sạc TP4056.
- Pi có Bluetooth (`hci0`). Thư viện `bleak` đã có trong venv chung `MAIN/.venv`.

## Đầu ra (hợp đồng, khớp `hop_dong.py`)

Đây là gói phía Pi gửi cho output, **không phải** gói BLE của ESP32.

- **Cổng 5603.** Gửi đều **5 gói/giây**, kể cả khi mất kết nối BLE (lúc đó `ok: false`).
- **Bên nhận:** quá **1,0 s** không có gói thì coi là mất module mũ.

```json
{"v":1,"src":"helmet","seq":15,"t":9100.002,"ok":true,"cai_quai":true,"pin_phan_tram":80}
```

| Trường | Kiểu | Ý nghĩa | Khi nào `null` |
|---|---|---|---|
| `ok` | bool | `true` khi đang kết nối BLE với đúng mũ của xe **và** nhịp tim của mũ chưa quá 3 s | |
| `cai_quai` | bool | Quai đã cài (bit0 `flags` của gói BLE) | `ok: false` (không biết) |
| `pin_phan_tram` | số nguyên 0–100 | Pin của mũ | Mũ gửi 255 (chưa đo được) hoặc `ok: false` |

Theo kế hoạch: mất mũ thì xử lý như "chưa cài". Việc đó do **output** quyết định, dựa vào `ok: false`. Module mũ không tự đổi thành `cai_quai: false`.

## Đầu vào

Không có. Sau này sẽ nhận mức cảnh báo từ vision (cổng 5601) để gửi ngược lên mũ (kế hoạch bước 6).

## Đã thử / còn thiếu

Chưa có code. Làm theo thứ tự trong kế hoạch mũ. Bước cuối: `kiem_tra helmet` phải **DAT**, thử cả lúc tháo pin mũ.
