# Hướng dẫn mở và test app "Học từ đường"

Dành cho thành viên nhóm. Mất khoảng 15 phút. Test xong thì báo lỗi theo mục 8.

## 1. Cần gì

- Điện thoại hoặc laptop bắt **cùng Wi-Fi với Pi** (`BK-AUTO IoT`). Không cùng mạng thì dùng cách SSH ở mục 4.
- Vào được Pi bằng SSH (VS Code Remote-SSH hoặc terminal), tài khoản `orangepi` như mọi khi.

## 2. Bật app trên Pi

Kiểm tra app đã chạy chưa:

```bash
curl -s -o /dev/null -w "%{http_code}\n" localhost:8000/
```

Ra `200` là đang chạy, sang mục 3. Không ra `200` thì bật:

```bash
cd ~/ATGT2026/MAIN
nohup ./app/chay_xe.sh > data/app.log 2>&1 &
```

## 3. Bật dữ liệu demo

Ngồi bàn không có xe thì phát lại đoạn ghi sẵn trên video Sài Gòn, GPS giả lập một đoạn phố ở TP.HCM:

```bash
cd ~/ATGT2026/MAIN
nohup .venv/bin/python -m app.phat_lai phat saigon --gps-gia --lap > data/phat_lai.log 2>&1 &
```

App sẽ hiện nhãn **Phát lại** để không ai nhầm với dữ liệu thật.

**Đang chạy module thật (vision, gps, ...) thì KHÔNG bật phát lại**: hai nguồn sẽ gửi trộn lẫn. Muốn thử module của mình cùng app thì bỏ qua mục này.

## 4. Mở app

| Bạn ở đâu | Mở địa chỉ |
|---|---|
| Cùng Wi-Fi với Pi | `http://<IP của Pi>:8000`. Xem IP: chạy `hostname -I` trên Pi, lấy số đầu (ngày 28/11 là `10.58.50.146`) |
| Laptop ở chỗ khác, SSH được vào Pi | Chạy trên laptop: `ssh -N -L 18000:127.0.0.1:8000 atgt-pi` (để nguyên cửa sổ đó), rồi mở `http://127.0.0.1:18000` |

Trên điện thoại: Chrome → menu ⋮ → **Thêm vào màn hình chính** để có icon như app.

Mở thẳng một trang: thêm `#chuyen`, `#hoc`, `#thiet-bi`, `#tai-khoan` vào cuối địa chỉ.

## 5. Tài khoản

Có sẵn 3 tài khoản demo. Mật khẩu xem trên Pi:

```bash
cat ~/ATGT2026/MAIN/data/tai_khoan_demo.txt
```

| Tên đăng nhập | Vai trò |
|---|---|
| `an` | Học sinh, chủ xe ATGT-01 |
| `me_an` | Phụ huynh của An |
| `quantri` | Quản trị |

Không gửi mật khẩu ra ngoài nhóm. Muốn tài khoản riêng thì đăng nhập `quantri` → Người dùng → Thêm tài khoản.

## 6. Việc cần bấm và kết quả đúng

Test liên kết cần **hai trình duyệt** cùng lúc, ví dụ điện thoại đăng nhập `an`, laptop đăng nhập `me_an` (hoặc một tab ẩn danh).

### Học sinh (`an`)

| Bấm | Phải thấy |
|---|---|
| Radar | Hai cột Trái / Phải đổi số 0–3 theo xe trên video; dòng chữ trên cùng đổi theo ("An toàn", "Bên phải xe tải · 2,1 s"...); khung tối vẽ xe lớn và vùng mù. Tốc độ ~22 km/h (GPS giả lập) |
| Thiết bị | Danh sách thiết bị, chấm xanh / vàng / xám. Chạm vào một dòng thấy chi tiết và lỗi nằm ở phần cảm biến hay phần gửi gói |
| Chuyến đi | Có chuyến "đang đi", nhãn "phát lại", "GPS giả lập". Mở ra: bản đồ có đường xanh; thẻ "Sát đuôi xe tải" kèm ảnh, bấm ảnh để phóng to |
| Ôn tập | Câu hỏi có ảnh từ chuyến đi và câu hỏi chung; trả lời xong hiện giải thích, điểm tăng |
| Tài khoản → Tạo mã liên kết | Mã 6 số, đếm ngược 10 phút |

### Phụ huynh (`me_an`)

| Bấm | Phải thấy |
|---|---|
| (Nếu chưa liên kết) Tài khoản → nhập mã An vừa tạo | "Đã gửi. Chờ con đồng ý." Bên An: chuông có thông báo, Tài khoản có thẻ "muốn liên kết" với 4 công tắc → An bấm Đồng ý |
| Tổng quan | Thẻ "Nguyễn Văn An · Đang đi"; bản đồ có đường đi và chấm vị trí di chuyển, cập nhật 5 giây một lần |
| Hành trình | Danh sách chuyến của An, mở xem bản đồ |
| Cảnh báo | Các lần đi sát xe lớn có ảnh; lọc "Sát xe lớn" / "Lái xe" |
| Học tập | Số câu, % đúng, biểu đồ 7 ngày (sau khi An làm vài câu) |

### Thử quyền riêng tư

| Bấm | Phải thấy |
|---|---|
| An: Tài khoản → tắt "Vị trí khi đang đi" | Phụ huynh: chuông báo "đã tắt quyền xem vị trí"; Tổng quan không còn bản đồ |
| An: tắt "Kết quả ôn tập" | Phụ huynh: trang Học tập ghi "chưa cho xem mục này" |
| An hoặc phụ huynh: Huỷ liên kết | Bên kia nhận thông báo; phụ huynh không xem được gì nữa |
| Đăng nhập `quantri` | Chỉ có Thiết bị, Người dùng, Tài khoản; không có Chuyến đi, Radar |

## 7. Test module của mình với app

Bật module của bạn như bình thường (ví dụ `./gps/chay_xe.sh`), **tắt phát lại** ở mục 3, rồi:

1. Mở trang **Thiết bị** (đăng nhập `an` hoặc `quantri`). Module của bạn phải có chấm xanh, "Đang hoạt động · N lần/giây".
2. Rút cảm biến ra: phải đổi sang chấm vàng, "… · phần cảm biến". Module vẫn phải gửi đều.
3. Tắt chương trình (Ctrl+C): phải đổi sang chấm xám "Mất tín hiệu · phần gửi gói". Các thiết bị khác không được đổi theo.
4. Kiểm bằng lệnh như `quytac.md` mục 8: `python3 -m common.bus kiem_tra <luồng> 30` phải ra **DAT**.

Kiểm cả hệ (chỉ chạy khi không có module thật nào đang chạy):

```bash
cd ~/ATGT2026/MAIN
.venv/bin/python -m app.tools.thu_api      # 36 kịch bản đăng nhập, quyền, liên kết
.venv/bin/python -m app.tools.thu_co_lap   # giết từng module, kiểm chỉ module đó báo lỗi
```

## 8. Báo lỗi

Gửi vào nhóm, mỗi lỗi gồm:

- tài khoản đang dùng và trang đang mở;
- bấm gì, mong thấy gì, thấy gì;
- ảnh chụp màn hình;
- máy gì, trình duyệt gì (ví dụ Android, Chrome);
- giờ xảy ra (để dò log trên Pi: `data/app.log`).

## 9. Test xong

Tắt phát lại để không trộn với module thật:

```bash
pkill -u orangepi -f 'app\.phat_lai'
```

App có thể để chạy tiếp. Muốn tắt: `pkill -u orangepi -f 'app\.app'`.
