# helmet — mũ bảo hiểm đã cài quai chưa

ESP32-C3 trên mũ đọc công tắc quai, phát gói **quảng bá BLE** rồi ngủ sâu (`firmware/`). Trên Pi, `helmet_receiver.py` quét BLE và gửi trạng thái mũ lên bus.
Sản phẩm dùng trạng thái này để kiểm tra mũ và quai trước khi khởi hành, và để bật còi khi chưa cài quai.
Người phụ trách: Minh (firmware mũ), Thăng (nối bus phía Pi)

## Phần cứng

- ESP32-C3 SuperMini (có BLE), gắn trên mũ. Công tắc quai ở GPIO 4, điện trở kéo lên 10 kΩ (xem `firmware/include/config.h`).
- Cảm biến quai: công tắc lưỡi gà (reed switch) MKA14103, thường mở, kèm nam châm neodymium Ø5×2 mm.
- Nguồn: pin LiPo 3,7 V 400–500 mAh + mạch sạc TP4056.
- Pi có Bluetooth (`hci0`). Thư viện `bleak` đã có trong venv chung `MAIN/.venv`.
- **Firmware đang để `TEST_MODE 1`** (phát liên tục, không ngủ). Lắp lên mũ thật thì đổi về 0 rồi nạp lại.

## Đầu ra (hợp đồng, khớp `hop_dong.py`)

Đây là gói phía Pi gửi đi, **không phải** gói BLE của ESP32 (gói BLE: `firmware/include/helmet_protocol.h`).

- **Cổng 5603.** Gửi đều **5 gói/giây**, kể cả khi không biết gì (`ok: false`).
- **Bên nhận:** quá **1,0 s** không có gói thì coi là mất module mũ.

```json
{"v":1,"src":"helmet","seq":15,"t":9100.002,"ok":true,"cai_quai":true,"pin_phan_tram":null,"tuoi_goi_s":42.3}
```

Firmware ngủ sâu nên mũ không gửi đều: đang cài quai thì 10 s một gói (2 phút đầu), sau đó 5 phút một gói; tháo quai thì gửi một gói rồi ngủ hẳn tới khi cài lại. Vì vậy:

| Tình huống | `ok` | `cai_quai` |
|---|---|---|
| Chưa nhận gói nào từ mũ (mới bật, mũ ở xa, hết pin) | `false` | `null` |
| Gói cuối báo đã cài, chưa quá 330 s (`--mat-sau-s`) | `true` | `true` |
| Gói cuối báo đã cài, quá 330 s không có gói mới | `false` | `null` |
| Gói cuối báo chưa cài | `true` | `false` |
| Bluetooth của Pi lỗi, không quét được | `false` | `null` |

| Trường | Kiểu | Ý nghĩa | Khi nào `null` |
|---|---|---|---|
| `ok` | bool | Biết trạng thái mũ (bảng trên) | |
| `cai_quai` | bool | Quai đã cài (bit0 `flags` của gói BLE) | `ok: false` |
| `pin_phan_tram` | số nguyên 0–100 | Pin của mũ | Mũ gửi 255 (firmware chưa đo pin) hoặc `ok: false` |
| `tuoi_goi_s` | số | Bao nhiêu giây từ gói BLE cuối của mũ | Chưa nhận gói nào |

Mất mũ thì output xử lý như "chưa biết", dựa vào `ok: false`. Module mũ không tự đổi thành `cai_quai: false`.

## Đầu vào

Không có.

## Chạy

- Tìm MAC của mũ: `python3 -m helmet.tools.quet_ble`, rồi điền vào `MAC=` trong `chay_xe.sh`.
- Trên xe: `./helmet/chay_xe.sh` hoặc systemd `helmet.service` (cách cài ghi ở đầu file).
- Thử tay: `python3 -m helmet.helmet_receiver --mac AA:BB:CC:DD:EE:FF`.

## Đã thử (28/11/2026)

- Không có mũ ở gần: `kiem_tra helmet 15` **DAT** (5,1 gói/s, 0 gói sai), gửi `ok: false` đều.
- **Chưa thử với mũ thật**: cần bật mũ, thử cài/tháo quai, xem `python3 -m common.bus nghe helmet`.
