# nguon — báo chìa khoá, giữ nguồn, tắt Pi an toàn

Biết khi nào bật/rút chìa khoá xe. Giữ nguồn cho Orange Pi sau khi rút chìa để các module kịp lưu dữ liệu, sau đó tắt Pi an toàn rồi mới nhả nguồn.
Người phụ trách: (điền)

> **Hợp đồng ở đây là BẢN NHÁP.** Chủ module chốt rồi xoá dòng này. Số chân GPIO đọc từ sơ đồ đấu nối (ảnh độ phân giải thấp), **phải xác nhận lại**.

## Phần cứng (theo sơ đồ đấu nối khối nguồn)

- **Ắc quy 12 V** → cầu chì 3 A → tiếp điểm rơ-le → mạch hạ áp LM2596 (chỉnh ra 5,1 V) → cáp USB-C (chỉ nối VBUS và GND) → Orange Pi.
- **ACC (sau ổ khoá)** → cầu chì 3 A → diode 1N5822 → cũng vào LM2596. Bật chìa là Pi có điện ngay, chưa cần rơ-le.
- **Báo chìa:** ACC → 1N4007 → điện trở 2,2 kΩ → opto PC817 (cách ly 12 V) → GPIO "báo chìa". **Chân: chưa đọc được trên sơ đồ.** PC817 dẫn khi có ACC, kéo GPIO xuống thấp, nên phải bật điện trở kéo lên (cần xác nhận mức logic).
- **Giữ nguồn:** module rơ-le 5 V SRD-05VDC (opto cách ly, jumper chọn mức kích H). Chân IN nối GPIO "giữ nguồn", **chân 12** (đọc từ sơ đồ, cần xác nhận).

## Cách chạy (dự kiến)

1. Bật chìa: ACC cấp điện, Pi khởi động. Module `nguon` bật GPIO giữ nguồn để rơ-le đóng; từ đây ắc quy cấp điện qua rơ-le.
2. Rút chìa: ACC mất, `chia_khoa_bat: false`. Module đặt `sap_tat: true` và đếm ngược `giay_con_lai` (thời gian chủ module chốt).
3. Hết giờ đếm ngược: chạy `shutdown`. Pi tắt, rơ-le nhả, mạch không còn ăn điện ắc quy.
4. Cắm lại chìa trong lúc đang đếm ngược thì huỷ, không tắt.

**Rủi ro phải thử:** sau khi `shutdown`, chip của Pi có thể vẫn giữ GPIO ở mức cao. Khi đó rơ-le không nhả và mạch ăn hết ắc quy. Phải đo thực tế. Nếu bị như vậy thì cần cơ chế nhả nguồn khi Pi tắt hẳn (overlay `gpio-poweroff` hoặc mạch trễ phần cứng).

## Đầu ra (hợp đồng, khớp `hop_dong.py`)

- **Luồng `nguon`, cổng 5605.** Gửi đều **5 gói/giây**.
- **Bên nhận:** quá **1,0 s** không có gói thì coi là mất luồng.
- **Module nào có dữ liệu cần lưu (ví dụ `nhat_ky`) phải nghe luồng này.** Thấy `sap_tat: true` thì ghi xong dữ liệu ngay.

```json
{"v":1,"src":"nguon","seq":3,"t":120.400,"ok":true,"chia_khoa_bat":false,"sap_tat":true,"giay_con_lai":12.0}
```

| Trường | Kiểu | Đơn vị | Ý nghĩa | Khi nào `null` |
|---|---|---|---|---|
| `ok` | bool | | `false` khi không đọc được GPIO báo chìa | |
| `chia_khoa_bat` | bool | | ACC có điện | `ok: false` |
| `sap_tat` | bool | | Đã rút chìa, đang đếm ngược để tắt Pi | |
| `giay_con_lai` | số | s | Còn bao lâu thì tắt | `sap_tat: false` |

## Đầu vào

Không.

## Đã thử / còn thiếu

Chưa có code. Cần làm:
- Xác nhận số chân GPIO và mức logic.
- Chốt thời gian đếm ngược.
- Thử thật việc rơ-le có nhả sau khi `shutdown` không.
- Chạy `shutdown` cần quyền: cấu hình `sudoers` riêng cho đúng lệnh này.
