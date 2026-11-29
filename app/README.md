# app — "Học từ đường": radar trực tiếp, nhật ký chuyến đi, học từ ảnh thật

Chạy trên Pi, phục vụ trang web cho điện thoại (cổng 8000). Không cần server ngoài, không cần Internet.
Người phụ trách: Thăng

## Làm gì

| Trang | Nội dung | Dùng luồng |
|---|---|---|
| Radar | Xe máy nhìn từ trên xuống, xe lớn và vùng mù P/T/S, mức trái/phải, xe sát hông, xe đã khuất mà còn giữ cảnh báo, τ; tốc độ, mũ, camera, đèn/còi | `vision`, `gps`, `helmet`, `output`, `imu` |
| Chuyến đi | Mỗi lần bật xe là một chuyến: đường đi trên bản đồ, mỗi lần kè xe lớn có ảnh thật + mô tả + bài học, điểm an toàn (thử nghiệm), module nào lỗi lúc nào | nhật ký (bên dưới) |
| Học | Câu hỏi từ ảnh thật của chuyến đi ("bạn đang ở đâu so với xe tải?", "tài xế có thấy bạn không?", "nên làm gì?") xen câu hỏi chung; điểm, chuỗi đúng lưu trên điện thoại | nhật ký |
| Thiết bị | Danh bạ thiết bị kiểu Messenger: đang chạy / báo lỗi / mất, chạm vào xem lý do, lỗi ở phần cảm biến hay phần gửi gói | mọi luồng |

**App không đoán và không vá dữ liệu.** Mỗi gói được kiểm bằng `common.hop_dong.kiem` theo hợp đồng của chính module gửi. App trống hay sai ở phần nào thì trang Tình trạng chỉ ra luồng nào hỏng, do module nào và vì sao. Nhật ký cũng ghi lại lúc nào luồng nào hỏng trong chuyến.

## Chạy

- **Demo trên bàn, một lệnh:** `cd ~/ATGT2026/MAIN && ./app/demo.sh`. Phát lại bản ghi `saigon` và bật app, in link web ra màn hình. Ctrl+C tắt cả hai. Hướng dẫn cho nhóm: [docs/huong_dan_test_app.md](../docs/huong_dan_test_app.md).
- **Trên xe** (module thật): `./app/chay_xe.sh` hoặc systemd `app.service`. Cũng in link khi khởi động.
- Máy mở app phải cùng mạng lab với Pi hoặc vào qua NetBird. Mở thẳng một trang: thêm `#chuyen`, `#hoc`, `#thiet-bi`, `#tai-khoan` sau link.
- Cài lên điện thoại: Chrome → menu → "Thêm vào màn hình chính".
## Trình diễn không cần chạy xe: ghi và phát lại

```bash
# Ghi (vision chạy trên video, hoặc chạy xe thật với mọi module):
python3 -m app.phat_lai ghi saigon --giay 70
# Phát lại (TẮT các module thật trước, nếu không gói sẽ trộn lẫn):
python3 -m app.phat_lai phat saigon --lap --gps-gia
python3 -m app.phat_lai danh_sach
```

- Gói phát lại đi qua `common.bus.Publisher`, nên cũng bị kiểm hợp đồng như gói thật.
- Trong lúc phát, app hiện **PHÁT LẠI** (và **GPS giả lập** nếu dùng `--gps-gia`). Chuyến ghi được trong lúc đó cũng bị gắn nhãn này, để không ai nhầm với đi thật.
- `--gps-gia`: bỏ GPS trong bản ghi, cho điểm chạy đều 22 km/h dọc một đoạn phố ở TP.HCM (`TUYEN_GIA` trong `phat_lai.py`).
- Bản ghi `saigon` (70 s, video Sài Gòn từ giây 45): có 1 lần mức 3 (sát đuôi xe tải) kèm ảnh. Bản ghi nằm trong `data/ban_ghi/`, ảnh trong `data/anh/` (không lên git).

## Tài khoản và phân quyền

Database SQLite trên Pi: `data/hoc_tu_duong.db` (không lên git). Bảng ghi ở đầu `csdl.py`. Lần chạy đầu tạo 3 tài khoản demo, mật khẩu ngẫu nhiên trong `data/tai_khoan_demo.txt`.

| Vai trò | Thấy gì |
|---|---|
| Học sinh (chủ kit) | Radar, Thiết bị, Chuyến đi, Ôn tập; quản lý liên kết và quyền; thấy ai đang xem dữ liệu gì |
| Phụ huynh | Chỉ dữ liệu của con đã liên kết, và chỉ phần con cho phép: vị trí khi đang đi, lịch sử chuyến, cảnh báo (kèm ảnh), kết quả ôn tập |
| Quản trị | Thiết bị, tài khoản (tạo, khoá, đặt mật khẩu), gắn kit. Không xem vị trí, chuyến đi, ảnh của học sinh |

- Liên kết: học sinh tạo mã 6 số (10 phút, dùng một lần) → phụ huynh nhập → học sinh chọn quyền và đồng ý. Học sinh bật/tắt từng quyền hoặc huỷ lúc nào cũng được; phụ huynh huỷ được. Mỗi thay đổi đều có thông báo cho cả hai bên.
- Phụ huynh có quyền cảnh báo nhận thông báo ngay khi con đi sát xe lớn ở mức 3 hoặc ngã xe (mỗi loại tối đa 2 phút một lần). Mức thấp hơn chỉ nằm trong trang Cảnh báo.
- Server kiểm quyền ở từng API (`app.py`). Mật khẩu băm scrypt; phiên là cookie HttpOnly, database chỉ giữ bản băm của token; sai mật khẩu 5 lần trong 5 phút thì tạm khoá tên đó; POST phải có header `X-HTD` (chống trang khác giả yêu cầu).
- Đang chạy HTTP trong mạng nội bộ (Wi-Fi của Pi), chưa có TLS.
- Quản lý bằng dòng lệnh: `python3 -m app.tai_khoan danh_sach | tao <ten> <vai_tro> "<Ho ten>" | dat_mat_khau <ten>`.
- Kiểm thử: `python3 -m app.tools.thu_api` (chạy app với database tạm, 36 kịch bản đăng nhập / quyền / liên kết).

## Nhật ký chuyến đi (`nhat_ky.py`)

Ghi vào database: `chuyen`, `diem_gps` (mỗi giây), `su_kien` (`ke_xe_lon` mỗi lần mức ≥ 2: bên, loại xe, vùng, nán lại, ảnh, vị trí; `imu`; `mu`), `su_co` (trạng thái luồng đổi), `thong_ke`.
Chuyến mở khi app khởi động, hoặc khi luồng `nguon` báo bật chìa lại; đóng khi `nguon` báo `sap_tat` hoặc app dừng. File JSONL của bản cũ (`data/nhat_ky/`) được nhập vào database ở lần chạy đầu.

Giờ trong nhật ký là giờ hệ thống của Pi. Pi không có mạng thì giờ có thể sai (chưa lấy giờ từ GPS).
## Đầu ra (hợp đồng, khớp `hop_dong.py`)

- **Luồng `app_phat_lai`, cổng 5607**, chỉ gửi trong lúc phát lại, 2 gói/giây. Không phát lại thì im (app hiểu là "không phát lại", không phải lỗi).

```json
{"v":1,"src":"app_phat_lai","seq":58,"t":113943.8,"ok":true,"ban_ghi":"saigon","tien_do":0.427,"gps_gia":true}
```

| Trường | Kiểu | Ý nghĩa |
|---|---|---|
| `ban_ghi` | chuỗi | Tên bản ghi đang phát |
| `tien_do` | 0–1 | Đã phát bao nhiêu phần |
| `gps_gia` | bool | Vị trí GPS là giả lập |

## Đầu vào

Nghe mọi luồng khai báo trong các `hop_dong.py`: `vision`, `gps`, `helmet`, `imu`, `output`, `nguon`, `app_phat_lai`.

## Bản đồ offline

Leaflet để sẵn trong `web/vendor/`. Nền bản đồ: nếu có thư mục `data/ban_do/<z>/<x>/<y>.png` thì dùng, không thì lấy từ OpenStreetMap (cần điện thoại có Internet). Chưa có công cụ tải sẵn nền bản đồ.

## Đã thử (28/11/2026)

- Trên Pi: vision chạy video → app ghi chuyến (2 lần kè xe lớn, 1 lần mức 3 có ảnh); phát lại `saigon --gps-gia` → chuyến có đường đi 42 điểm, nhãn phát lại / GPS giả lập. Trang Tình trạng đúng: vision tốt 23 gói/s, gps tốt (giả lập), các module chưa chạy báo "mất".
- Các đường dẫn web, ảnh, API trả 200. **Chưa xem giao diện trên điện thoại thật.**
