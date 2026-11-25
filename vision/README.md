# vision — camera + AI

Đọc camera IP trên xe, nhận diện xe lớn bằng YOLO26s trên NPU A733, theo dõi từng xe (ID, τ), dựng vùng mù. Kết quả gửi qua UDP cổng 5601 ([hợp đồng](../docs/giao_tiep/vision.md)).
Thuật toán: [đặc tả 0.2](../docs/dac_ta_thuat_toan_0.2.md).

## Phần cứng

Camera IP Xiongmai, cáp LAN cắm thẳng vào Pi, nguồn 12V riêng. Pi `10.10.10.10`, camera `10.10.10.20`.
Cách đặt IP: [camera_rtsp.md](../docs/camera_rtsp.md).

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
cd .. && python3 -m common.bus nghe 5601      # ở cửa sổ khác: xem gói tin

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
  - giết luồng: sau 1 s báo `cam_ok: false`;
  - bật lại: tự nối lại.

  Khi chạy được 22–23 khung/giây, trễ trung bình 60 ms. Bỏ khoảng 30% khung vì camera phát 30 khung/giây, nhanh hơn tốc độ xử lý; đây là chủ ý, vì luôn xử lý khung mới nhất.
- **Chưa thử với camera RTSP thật** (lúc thử chưa cắm camera). Lần đầu cắm: chạy `testcam.py` rồi `./chay_xe.sh -http 8080`.

## Còn thiếu

- Bước 1 đặc tả: chỉnh méo fisheye sang ảnh trụ. Sẽ thành khối `src/camera/undistort`, cần hiệu chuẩn bàn cờ với camera thật.
- Mức cảnh báo 0–3 (bước 3d), sẽ điền vào `muc_trai` / `muc_phai`.
- Nhận GPS (cổng 5602) cho quy tắc chốt trạng thái.
- So luồng chính `stream=0` và luồng phụ `stream=1` trên camera thật: luồng phụ nhẹ hơn khi giải mã, nhưng có thể không đủ nét cho bước chỉnh méo.
