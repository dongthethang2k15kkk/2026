# vision — camera + AI

Đọc camera IP trên xe, nhận diện xe lớn bằng YOLO26s trên NPU A733, theo dõi từng xe (ID, τ), dựng vùng mù. Kết quả gửi qua UDP cổng 5601, định dạng ở mục **Đầu ra** bên dưới.
Thuật toán: [đặc tả 0.2](../docs/dac_ta_thuat_toan_0.2.md).

## Phần cứng

Camera gắn giữa mặt nạ trước, dưới chóa đèn pha, nhìn về phía trước.

**Chưa chốt loại camera:** sơ đồ đấu nối vẽ camera USB, còn camera đã thử là camera IP (Xiongmai, RTSP).
- **Camera IP:** cáp LAN cắm thẳng vào Pi, nguồn 12 V riêng. Pi `10.10.10.10`, camera `10.10.10.20`. Cách đặt IP: [camera_rtsp.md](../docs/camera_rtsp.md).
- **Camera USB:** không phải sửa code, chỉ cần đổi `camera_url = /dev/video0` trong `config/camera.ini`.

## Đầu ra (hợp đồng, khớp `hop_dong.py`)

- **Cổng 5601.** Mỗi khung hình đã xử lý gửi một gói, khoảng 20 gói/giây.
- Khi không có khung mới (camera rớt) thì cứ **200 ms gửi một gói** với `ok: false`. Hợp đồng ghi tối thiểu 5 gói/giây.
- **Bên nhận:** quá **0,5 s** không có gói thì coi là mất vision (chương trình chết hoặc đang khởi động lại).
- Code dựng gói: `src/io/vision_message.cpp`. Sửa trường nào thì sửa cả `hop_dong.py` và mục này, cùng commit.

```json
{"v":1,"src":"vision","seq":812,"t":7155.659,"ok":true,"fps":22.7,"tre_ms":60,
 "anh":[1920,1080],"muc_trai":null,"muc_phai":null,
 "xe":[{"id":3,"lop":"truck","diem":0.87,"khung":[812,300,1290,760],"tau":3.21},
       {"id":5,"lop":"car","diem":0.74,"khung":[1073,49,1143,109],"tau":null}]}
```

| Trường | Kiểu | Ý nghĩa |
|---|---|---|
| `v`, `src`, `seq`, `t` | | Trường chung, xem `quytac.md` mục 3 |
| `ok` | bool | `false` nghĩa là vision **đang không nhìn thấy gì** (camera rớt hoặc chưa khởi động xong). Khi đó `xe` rỗng nhưng **không có nghĩa là không có xe**. Output phải báo lỗi, không được coi là mức 0 |
| `fps` | số | Tốc độ xử lý hiện tại, cập nhật mỗi 30 khung (0 lúc mới chạy) |
| `tre_ms` | số | Từ lúc khung hình đến tới lúc có kết quả, ms. `-1` khi không đo được |
| `anh` | [rộng, cao] | Kích thước ảnh mà toạ độ `khung` dựa vào |
| `muc_trai`, `muc_phai` | 0–3 hoặc `null` | Mức cảnh báo mỗi bên (đặc tả 0.2 mục 6). **Hiện luôn là `null`** vì bước 3d chưa làm. `null` nghĩa là "chưa tính được", không phải 0 |
| `xe` | danh sách | Các xe đang theo dõi (đã có ID) |
| `xe[].id` | số nguyên | ID cố định của xe trong suốt lúc theo dõi |
| `xe[].lop` | `car` / `bus` / `truck` | Nhãn sau bỏ phiếu theo thời gian (đặc tả mục 2) |
| `xe[].diem` | 0–1 | Điểm của khung khớp gần nhất |
| `xe[].khung` | [x0, y0, x1, y1] | Điểm ảnh, đã lọc Kalman |
| `xe[].tau` | giây hoặc `null` | Thời gian tới va chạm, tính từ độ phình của khung (đặc tả mục 4) |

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

## Còn thiếu

- Bước 1 đặc tả: chỉnh méo fisheye sang ảnh trụ. Sẽ thành khối `src/camera/undistort`, cần hiệu chuẩn bàn cờ với camera thật.
- Mức cảnh báo 0–3 (bước 3d), sẽ điền vào `muc_trai` / `muc_phai`.
- **Nhận diện biển báo** (bản mô tả sản phẩm: đối chiếu GPS để cảnh báo quá tốc độ, lưu biển theo vị trí cho "Học từ đường"). Camera chỉ mở được một lần, nên phần này là một khối mới trong vision, dùng chung khung hình và NPU. Kết quả gửi qua luồng mới `vision_bien_bao` (khai báo thêm vào `hop_dong.py`, xem `quytac.md` mục 4a). Chưa chọn model và dữ liệu.
- Nhận GPS (cổng 5602) cho quy tắc chốt trạng thái.
- So luồng chính `stream=0` và luồng phụ `stream=1` trên camera thật: luồng phụ nhẹ hơn khi giải mã, nhưng có thể không đủ nét cho bước chỉnh méo.
