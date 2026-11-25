# output — LED, còi, OLED

Nhận gói của các module, rồi bật LED, còi và hiện lên OLED cho người lái (đặc tả 0.1 mục 3.9, đặc tả 0.2 mục 6).
Người phụ trách: (điền)

## Phần cứng

LED, còi, OLED: chân GPIO chưa chốt. Ghi vào `config/output.ini` khi chốt.

## Đầu ra

Không gửi gói (chỉ điều khiển phần cứng). Nếu sau này cần báo trạng thái cho module khác thì thêm `hop_dong.py` theo `quytac.md`.

## Đầu vào

Đọc hợp đồng trong thư mục của từng module, mục "Đầu ra".

| Module | Cổng | Dùng trường | Hết hạn |
|---|---|---|---|
| vision | 5601 | `ok`, `muc_trai`, `muc_phai` | 0,5 s |
| helmet | 5603 | `ok`, `cai_quai` | 1,0 s |
| imu | 5604 | `ok`, `nga`, `danh_lai` | 0,5 s |

Nghe nhiều cổng cùng lúc: tạo mỗi module một `Subscriber`, rồi trong vòng lặp gọi `recv(timeout=0)` cho từng cái.

**Bắt buộc:**

- Mỗi đầu vào có ba trạng thái phải xử lý khác nhau:
  - **có dữ liệu** (`ok: true`, gói chưa quá hạn);
  - **mất cảm biến** (`ok: false`);
  - **mất module** (`sub.mat(msg)`: quá hạn không có gói).

  Hai trường hợp sau phải **báo lỗi cho người lái** (ví dụ LED lỗi riêng), **không được coi là an toàn / mức 0**.
- `muc_trai` / `muc_phai` là `null` nghĩa là vision **chưa tính được**, không phải mức 0.
- Chống nhấp nháy theo đặc tả 0.1: lên mức phải đúng liên tục 0,3 s, xuống mức phải đúng liên tục 1 s.

## Đã thử / còn thiếu

Chưa có code.
