# vision — camera + AI

Đọc camera IP trên xe, nhận diện xe lớn bằng YOLO26s trên NPU A733, theo dõi từng xe (ID, τ), dựng vùng mù. Kết quả gửi qua UDP cổng 5601, định dạng ở mục **Đầu ra** bên dưới.
Thuật toán: [đặc tả 0.2](../docs/dac_ta_thuat_toan_0.2.md).

## Phần cứng

Camera gắn giữa mặt nạ trước, dưới chóa đèn pha, nhìn về phía trước.

**Camera IP** (Xiongmai, RTSP), đã đọc được bằng `testcam`. Cáp LAN cắm thẳng vào Pi, nguồn 12 V riêng. Pi `10.10.10.10`, camera `10.10.10.20`. Cách đặt IP: [camera_rtsp.md](../docs/camera_rtsp.md).

## Đầu ra (hợp đồng, khớp `hop_dong.py`)

- **Cổng 5601.** Mỗi khung hình đã xử lý gửi một gói, khoảng 20 gói/giây.
- Khi không có khung mới (camera rớt) thì cứ **200 ms gửi một gói** với `ok: false`. Hợp đồng ghi tối thiểu 5 gói/giây.
- **Bên nhận:** quá **0,5 s** không có gói thì coi là mất vision (chương trình chết hoặc đang khởi động lại).
- Code dựng gói: `src/io/vision_message.cpp`. Sửa trường nào thì sửa cả `hop_dong.py` và mục này, cùng commit.

```json
{"v":1,"src":"vision","seq":812,"t":7155.659,"ok":true,"fps":22.7,"tre_ms":60,
 "anh":[1920,1080],"muc_trai":3,"muc_phai":1,"giu_trai":false,"giu_phai":false,
 "anh_canh_bao":"20261128_001535_331_trai.jpg",
 "xe":[{"id":101,"lop":"truck","diem":0.78,"khung":[214,23,792,467],"tau":1.0,
        "lon":true,"muc":3,"vung":"S","ben":"trai","nan_lai_s":2.3,"x_m":-1.2,"z_m":4.1,"dai_m":10.0,"rong_m":2.5},
       {"id":107,"lop":"car","diem":0.91,"khung":[0,219,278,495],"tau":0.6,
        "lon":false,"muc":0,"vung":null,"ben":null,"nan_lai_s":null,"x_m":-3.0,"z_m":5.2,"dai_m":4.5,"rong_m":1.8}]}
```

| Trường | Kiểu | Ý nghĩa |
|---|---|---|
| `v`, `src`, `seq`, `t` | | Trường chung, xem `quytac.md` mục 3 |
| `ok` | bool | `false` nghĩa là vision **đang không nhìn thấy gì** (camera rớt hoặc chưa khởi động xong). Khi đó `xe` rỗng nhưng **không có nghĩa là không có xe**. Output phải báo lỗi, không được coi là mức 0 |
| `fps` | số | Tốc độ xử lý hiện tại, cập nhật mỗi 30 khung (0 lúc mới chạy) |
| `tre_ms` | số | Từ lúc khung hình đến tới lúc có kết quả, ms. `-1` khi không đo được |
| `anh` | [rộng, cao] | Kích thước ảnh mà toạ độ `khung` dựa vào |
| `muc_trai`, `muc_phai` | 0–3 hoặc `null` | Mức cảnh báo mỗi bên của xe máy (đặc tả 0.2 mục 6), **đã chống nhấp nháy** (lên mức phải đúng liên tục 0,3 s, xuống mức 1 s), nên bên nhận bật LED/còi thẳng theo số này. `trai` = xe lớn nằm bên trái xe máy. `null` khi `ok: false`: "chưa tính được", không phải 0 |
| `giu_trai`, `giu_phai` | bool | Đang **giữ** cảnh báo vì xe lớn ở mức 2+ vừa biến khỏi mép ảnh (chốt trạng thái, tối đa `latch_max_s`) |
| `anh_canh_bao` | chuỗi hoặc `null` | Tên file ảnh (trong `MAIN/data/anh/` khi chạy bằng `chay_xe.sh`) chụp lúc một bên lên mức 2+, có vẽ khung và mức. Có trong các gói ~2 s sau khi chụp. Mỗi đợt cảnh báo nhiều nhất một ảnh, cách nhau ít nhất 3 s |
| `xe` | danh sách | Các xe đang theo dõi (đã có ID) |
| `xe[].id` | số nguyên | ID cố định của xe trong suốt lúc theo dõi |
| `xe[].lop` | `car` / `bus` / `truck` | Nhãn sau bỏ phiếu theo thời gian (đặc tả mục 2) |
| `xe[].diem` | 0–1 | Điểm của khung khớp gần nhất |
| `xe[].khung` | [x0, y0, x1, y1] | Điểm ảnh, đã lọc Kalman |
| `xe[].tau` | giây hoặc `null` | Thời gian tới va chạm, tính từ độ phình của khung (đặc tả mục 4) |
| `xe[].lon` | bool | Xe lớn (bus/truck theo nhãn; chưa học chiều cao H) |
| `xe[].muc` | 0–3 | Mức của riêng xe này, **chưa** chống nhấp nháy |
| `xe[].vung` | chuỗi hoặc `null` | Xe máy đang ở vùng nào của xe này: `P0`, `P` (bên phải xe lớn), `T` (bên trái), `S` (sau đuôi), `goc` (góc sau ô tô con), `hong` (xe lớn cao chạm mép trái/phải ảnh: đang ở ngay bên hông), `toi` (sắp vào: τ < 3 s) |
| `xe[].ben` | `trai` / `phai` / `giua` hoặc `null` | Xe này nằm bên nào của xe máy (`giua`: ngay trước mặt, tính cho cả hai bên) |
| `xe[].nan_lai_s` | giây hoặc `null` | Đã ở trong vùng mù của xe này bao lâu (lên mức 2 sau `dwell_s`) |
| `xe[].x_m`, `xe[].z_m` | mét hoặc `null` | Vị trí đuôi xe: `x_m` ngang (dương = bên phải), `z_m` khoảng cách. **Thử luồng, mét chưa hiệu chuẩn.** `null` khi không đo được (cạnh dưới bị cắt) |
| `xe[].dai_m`, `xe[].rong_m` | mét hoặc `null` | Kích thước dùng để vẽ (theo nhãn) |

## Đầu vào

Hiện chưa nghe luồng nào. Sẽ nghe `gps` (`toc_do_kmh`) cho quy tắc chốt trạng thái (đặc tả 0.2 mục 6).

## Biên dịch

```bash
cd ~/ATGT2026/MAIN/vision && make
```

Cần sẵn `../npu-yolo26/` (SDK + model NPU, không có trên git).

## Chạy

**Trên xe** (camera thật, theo `config/camera.ini`):

```bash
./chay_xe.sh                 # thêm -http 8080 để xem hình qua trình duyệt, -v để in từng xe
```

Tự chạy khi bật Pi: xem đầu file `vision.service`.

**Kiểm tra camera trước** (chụp 1 ảnh, đo tốc độ luồng):

```bash
cd ~/ATGT2026/MAIN && python3 vision/tools/testcam.py
```

**Thử trên bàn, không cần xe/camera:**

```bash
M=../npu-yolo26/yolo26_demo_linux_a733/model/yolo26s_6_pcq_a733_lb300.nb
SG=../npu-yolo26/test/YTSave.to_YouTube_Media_3r0EEpYJFlw_Vietnam-Traffic-Is-INSANE-POV-Ride-Through-Saigon_001_1080p.mp4

# Đọc từng khung, kết quả lặp lại được (dùng để so trước/sau khi sửa code)
./build/yolo26_video -nb $M -i $SG -c ../config/params.ini -n 3000 -v > run.log
python3 tools/track_stats.py run.log

# Giả lập camera (đúng nhịp 30 fps, chậm thì bỏ khung) + gửi UDP + xem hình
./build/yolo26_video -nb $M -i $SG -c ../config/params.ini -rt -pub 5601 -http 8080 -map
cd .. && python3 -m common.bus kiem_tra vision 30   # cửa sổ khác: kiểm định dạng + tần số ('nghe vision' để xem gói)

# Giả lập camera mạng bị rút dây: phát luồng bằng ffmpeg, Ctrl+C ffmpeg rồi chạy lại
ffmpeg -re -i $SG -c:v copy -an -f mpegts -listen 1 http://127.0.0.1:8554/live.ts
./build/yolo26_video -nb $M -i http://127.0.0.1:8554/live.ts -c ../config/params.ini -pub 5601
```

Mọi tuỳ chọn: chạy `./build/yolo26_video` không có tham số.

## Cấu trúc code

| Thư mục | Lớp | Làm gì |
|---|---|---|
| `src/camera/` | `CameraSource` | Lấy khung từ RTSP, `/dev/video` hoặc file. Camera: luồng đọc riêng, luôn lấy khung mới nhất, rớt thì tự nối lại (chờ tăng dần 0,5 s → 5 s), lúc bật chưa có camera thì cứ thử lại |
| `src/detector/` | `Yolo26Npu` | Co ảnh, chạy NPU, giải mã, NMS, giữ car/bus/truck |
| `src/tracking/` | `ByteTracker` | Gán ID, Kalman, nhãn bỏ phiếu, τ (đặc tả mục 2, 4) |
| `src/blindzone/` | `BlindZoneMap` | Bản đồ nhìn từ trên xuống + vùng P/T/S (thử luồng, mét chưa hiệu chuẩn) |
| `src/risk/` | `RiskScorer` | Mức 0–3 mỗi bên: nán lại, kênh "hông", P0, τ, chốt trạng thái, chống nhấp nháy (đặc tả mục 6) |
| `src/io/` | `Config`, `UdpPublisher`, `vision_message`, `MjpegServer`, `overlay` | Đọc tham số, gửi gói tin, xem hình, vẽ |
| `src/main.cpp` | | Chỉ ghép các khối trên |

Thêm khối mới: tạo `src/<khoi>/<ten>.hpp/.cpp`, Makefile tự biên dịch.

## Tham số

- `config/params.ini`: thuật toán (đặc tả mục 8).
- `config/camera.ini`: URL camera, thời gian chờ, nối lại.
- `config/params_demo_saigon.ini`: chỉ để trình diễn trên video Sài Gòn.

`-c` dùng được nhiều lần. Gõ sai tên tham số thì chương trình báo lỗi và dừng.

## Đã thử (25/11/2026)

- **Tách code không đổi kết quả:** 3000 khung video Sài Gòn với `-v -map`, mọi dòng xe giống hệt bản trước khi tách (111 ID, trung vị 1,1 s). 18 khung/giây khi đọc từng khung.
- **Camera mạng:** thử bằng luồng HTTP giả từ ffmpeg (1080p, 30 fps) trên Pi. Kết quả:
  - bật khi chưa có camera: chờ rồi tự nối;
  - giết luồng: sau 1 s báo `ok: false`;
  - bật lại: tự nối lại.

  `common.bus kiem_tra vision`: **DAT** cả khi có hình (23 gói/s) lẫn khi mất camera (5 gói/s, trống lớn nhất 0,2 s).
  Khi chạy được 22–23 khung/giây, trễ trung bình 60 ms. Bỏ khoảng 30% khung vì camera phát 30 khung/giây, nhanh hơn tốc độ xử lý; đây là chủ ý, vì luôn xử lý khung mới nhất.
- **Chưa thử với camera RTSP thật** (lúc thử chưa cắm camera). Lần đầu cắm: chạy `testcam.py` rồi `./chay_xe.sh -http 8080`.

## Đã thử (28/11/2026): mức cảnh báo 0–3 (bước 3d)

- Video Sài Gòn, `params_demo_saigon.ini`, 3000 khung `-v -map`: theo dõi xe không đổi (111 ID, trung vị 1,1 s). Số khung theo mức (trái/phải): 0/0 là 2297, có mức 1 là 644, có mức 2–3 là 59. Lượt xe trong vùng: S 256, sắp vào (`toi`) 175, P 23, hông 6.
- Có một ca mức 3 (khung 2980): xe tải phía trước bên trái, xe máy sau đuôi 2,3 s, τ 1,0 s; chụp được 1 ảnh, đúng cảnh.
- Lỗi đã sửa: ảnh chụp lúc mức lên 2 nhờ *giữ* (xe lớn đã biến mất) chỉ thấy ô tô con. Giờ mỗi đợt cảnh báo chụp một ảnh, vào lúc còn thấy xe lớn gây cảnh báo.
- `-rt -pub` + `common.bus kiem_tra vision 30`: **DAT** với hợp đồng mới (21,8 gói/s, 0 gói sai, không mất gói). 22,9 khung/giây, trễ trung bình 61 ms, như trước khi thêm bước này.
- Chưa đối chiếu với nhãn người xem; video quay cầm tay, không phải camera gắn xe.

## Còn thiếu

- Bước 1 đặc tả: chỉnh méo fisheye sang ảnh trụ. Sẽ thành khối `src/camera/undistort`, cần hiệu chuẩn bàn cờ với camera thật.
- Mức 3 mới có hai dấu hiệu (P0, vùng S với τ < 1,5 s). Còn thiếu: xi-nhan, gần ngã tư (GPS + bản đồ), xe lớn lấn ngang (cần vận tốc theo mét). Quy tắc dừng đèn đỏ và nhả chốt theo tốc độ GPS cần nghe luồng `gps`.
- Các ngưỡng mức cảnh báo (`dwell_s`, `side_h_frac`, `latch_max_s`...) là giả định, chỉnh khi thử trên xe.
- **Nhận diện biển báo** (bản mô tả sản phẩm: đối chiếu GPS để cảnh báo quá tốc độ, lưu biển theo vị trí cho "Học từ đường"). Camera chỉ mở được một lần, nên phần này là một khối mới trong vision, dùng chung khung hình và NPU. Kết quả gửi qua luồng mới `vision_bien_bao` (khai báo thêm vào `hop_dong.py`, xem `quytac.md` mục 4a). Chưa chọn model và dữ liệu.
- Nhận GPS (cổng 5602) cho quy tắc chốt trạng thái.
- So luồng chính `stream=0` và luồng phụ `stream=1` trên camera thật: luồng phụ nhẹ hơn khi giải mã, nhưng có thể không đủ nét cho bước chỉnh méo.
