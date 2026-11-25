# Giao tiếp giữa các module trên Pi — quy ước chung

Mỗi module là **một tiến trình riêng** (C++ hay Python đều được). Các module nói chuyện với nhau **chỉ qua gói tin mô tả trong thư mục này**, không đọc code hay file của nhau.

## Cách gửi

- **UDP tới `127.0.0.1:<cổng>`**, mỗi gói là **một dòng JSON**.
- Lý do chọn: chạy được giữa C++ và Python, không cần cài thêm gì, một module chết không kéo theo module khác. Đo trên Pi (25/11/2026), gói 15 xe mất khoảng **0,1 ms**, so với khoảng 50 ms của một khung hình.
- Python dùng sẵn `common/bus.py`:

  ```python
  from common.bus import Publisher, Subscriber, CONG
  ```

- Muốn xem một cổng đang gửi gì (chạy ở thư mục `MAIN`):

  ```bash
  python3 -m common.bus nghe 5601
  ```

## Bảng cổng

| Cổng | Từ → tới | Hợp đồng | Trạng thái |
|---|---|---|---|
| 5601 | vision → output | [vision.md](vision.md) | Đang chạy |
| 5602 | gps → vision | chưa viết (`gps.md`) | Dự kiến |
| 5603 | mũ bảo hiểm → output | chưa viết (`mu_bao_hiem_ble.md`, theo kế hoạch mũ) | Dự kiến |
| 5604 | IMU → output | chưa viết | Dự kiến |

Bảng này phải khớp với `CONG` trong `common/bus.py`. **Mỗi cổng chỉ một tiến trình nghe.** Nếu hai module cùng cần một luồng tin thì bên gửi gửi tới hai cổng.

## Luật của mọi gói tin

1. Có đủ 4 trường chung:

   | Trường | Ý nghĩa |
   |---|---|
   | `v` | Phiên bản hợp đồng, bắt đầu = 1 |
   | `src` | Tên module gửi |
   | `seq` | Số thứ tự, tăng 1 mỗi gói |
   | `t` | Thời điểm gửi, giây, đồng hồ `CLOCK_MONOTONIC` (Python: `time.monotonic()`, C++: `std::chrono::steady_clock`) |

2. **Mỗi gói là trạng thái đầy đủ, không phải sự kiện.** Mất một gói không sao, gói sau thay thế. Bên nhận chỉ cần gói mới nhất.
3. **Gửi đều đặn, kể cả khi không có gì mới.** Đó chính là nhịp tim của module.
4. **Bên nhận phải tự kiểm tra gói cũ.** Quá thời hạn ghi trong hợp đồng mà không có gói mới thì coi là **mất module**, phải báo lỗi. Không được coi là "an toàn".
5. Thêm trường mới thì bên nhận cũ vẫn chạy được (bỏ qua trường lạ). **Đổi nghĩa hay xoá trường** thì tăng `v` và cả nhóm phải duyệt.
6. Đổi hợp đồng thì sửa file `.md` **cùng commit** với code.
