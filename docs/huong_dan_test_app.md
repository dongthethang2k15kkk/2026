# Hướng dẫn test app "Học từ đường"

Máy test (laptop, điện thoại) phải ở cùng mạng lab với Pi, hoặc vào mạng lab qua NetBird.

## 1. Chạy

Mở terminal vào Pi (VS Code hoặc `ssh atgt-pi`), gõ:

```bash
cd ~/ATGT2026/MAIN && ./app/demo.sh
```

Màn hình in ra link, ví dụ `http://10.58.50.146:8000`. Mở link đó trên laptop hoặc điện thoại. Tắt: Ctrl+C.

Lệnh này phát lại đoạn ghi sẵn (video Sài Gòn, GPS giả lập) nên không cần xe. Nếu vision thật đang chạy thì nó không phát lại mà hiện dữ liệu thật. Báo "Cổng 8000 đang có chương trình khác" nghĩa là đã có người bật app rồi: mở luôn link nó in ra.

## 2. Đăng nhập

Tài khoản và mật khẩu: `cat data/tai_khoan_demo.txt`

| Tài khoản | Vai trò |
|---|---|
| `an` | Học sinh, chủ xe |
| `me_an` | Phụ huynh của An |
| `quantri` | Quản trị |

Test liên kết thì mở hai trình duyệt: một bên `an`, một bên `me_an`.

## 3. Bấm thử

| Tài khoản | Bấm | Phải thấy |
|---|---|---|
| `an` | Radar | Hai cột Trái / Phải đổi số 0–3 theo xe trên video, xe lớn và vùng mù vẽ trên khung tối |
| `an` | Chuyến đi → mở một chuyến | Bản đồ có đường đi; thẻ "Sát đuôi xe tải" có ảnh |
| `an` | Ôn tập | Câu hỏi có ảnh từ chuyến đi, trả lời xong có giải thích |
| `an` | Thiết bị | Danh sách thiết bị, chạm vào xem lỗi ở phần cảm biến hay phần gửi gói |
| `an` | Tài khoản → Tạo mã liên kết | Mã 6 số |
| `me_an` | Tài khoản → nhập mã đó; rồi `an` bấm Đồng ý | Hai bên có thông báo ở chuông |
| `me_an` | Tổng quan | Bản đồ vị trí con đang đi, cập nhật 5 giây |
| `me_an` | Cảnh báo, Học tập, Hành trình | Dữ liệu của An |
| `an` | Tài khoản → tắt một quyền | Phụ huynh nhận thông báo, trang tương ứng bị khoá |
| `quantri` | Người dùng | Tạo, khoá tài khoản; không có Radar, Chuyến đi |

## 4. Test module của mình

Tắt `demo.sh`, bật module của bạn và app (`./app/chay_xe.sh`, cũng in link), mở trang **Thiết bị**:

- chạy đúng: chấm xanh, "Đang hoạt động";
- rút cảm biến: chấm vàng, "… · phần cảm biến";
- tắt chương trình: chấm xám, "Mất tín hiệu · phần gửi gói", các thiết bị khác không đổi.

## 5. Báo lỗi

Gửi vào nhóm: tài khoản, trang, bấm gì, thấy gì, ảnh chụp màn hình, giờ xảy ra.
