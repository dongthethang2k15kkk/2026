# Quy ước làm việc — "lối mòn" cho mọi module

Ai thêm phần mới (GPS, mũ, IMU, LED/còi…) thì làm theo đúng các bước dưới đây. Module `vision/` là mẫu đã làm theo đầy đủ, có gì chưa rõ thì xem nó.

## 1. Năm nguyên tắc

1. **Mỗi module là một thư mục ở gốc `MAIN/` và chạy thành một tiến trình riêng.** Systemd tự bật module khi Pi khởi động và tự chạy lại khi module chết. Module này chết không kéo theo module khác.
2. **Các module chỉ nói chuyện qua hợp đồng** trong `docs/giao_tiep/` (UDP + JSON, xem [tong_quan.md](giao_tiep/tong_quan.md)). Không import code của module khác, không đọc file của nhau.
3. **Không viết cứng tham số trong code.** IP, cổng UART, MAC, ngưỡng… để trong `config/<module>.ini` hoặc file cấu hình của module. Mật khẩu để trong `.env` (không lên git).
4. **Module nào cũng thử được trên bàn, không cần xe**: video thay camera, file NMEA thay GPS, script giả thay mũ. Ghi cách thử vào README của module.
5. **Mất dữ liệu không có nghĩa là an toàn.** Module nào mất cảm biến cũng phải nói ra (ví dụ `cam_ok: false`). Bên nhận không có tin thì phải báo lỗi, không được coi là mức 0.

## 2. Cây thư mục

```
MAIN/
├── README.md              # sơ đồ hệ thống, bảng module, chạy cả xe thế nào
├── docs/
│   ├── QUY_UOC.md         # file này
│   ├── dac_ta_thuat_toan_0.2.md
│   ├── camera_rtsp.md     # đấu nối, đặt IP camera
│   └── giao_tiep/         # HỢP ĐỒNG giữa các module
├── config/                # cấu hình của xe, gom một chỗ
├── common/                # thư viện Python dùng chung (bus.py)
├── vision/                # camera + AI (C++), module mẫu
├── gps/                   # GPS (Python)
├── <module mới>/
└── npu-yolo26/            # SDK + model NPU, KHÔNG lên git (tải riêng)
```

## 3. Một module mới gồm những gì

```
<ten_module>/
├── README.md              # theo mẫu ở mục 4
├── <code>                 # Python: <ten_module>.py (+ thư mục con nếu lớn); C++: src/<khối>/ + Makefile
├── chay_xe.sh             # một lệnh chạy trên xe, đủ tham số
├── <ten_module>.service   # systemd, copy từ vision/vision.service rồi sửa tên/đường dẫn
└── tools/                 # script thử, phân tích log
```

Thêm vào `config/`: `<ten_module>.ini` (nếu có tham số).
Thêm vào `docs/giao_tiep/`: `<ten_module>.md` (nếu module gửi gói tin), và một dòng trong bảng cổng của `tong_quan.md` và `common/bus.py`.

**Python:** chạy từ thư mục `MAIN` để `from common.bus import ...` dùng được:

```bash
cd ~/ATGT2026/MAIN && python3 -m gps.gps
```

Code chính viết thành **class/hàm dùng lại được** (như `GPSWorker` trong `gps/gps.py`). Phần gửi UDP để trong `if __name__ == "__main__":`. Nhờ vậy thử riêng được mà không cần mạng.

**C++:** chia `src/` thành thư mục theo khối, mỗi khối một cặp `.hpp/.cpp`. `main.cpp` chỉ ghép các khối, không chứa thuật toán. Makefile tự biên dịch mọi `.cpp` trong `src/`.

## 4. Mẫu README của module

```markdown
# <Tên module>
Làm gì (1–2 câu). Người phụ trách.

## Phần cứng
Linh kiện, chân nối, nguồn.

## Chạy
- Trên xe: ./chay_xe.sh (hoặc systemd: ...)
- Thử trên bàn, không cần xe: ...

## Nhận / gửi
- Gửi: cổng ..., hợp đồng docs/giao_tiep/<...>.md
- Nhận: ...

## Tham số
File config/<...>.ini, ý nghĩa từng tham số quan trọng.

## Đã thử / còn thiếu
Thử trên gì, kết quả ra sao (có số liệu), còn gì chưa làm.
```

## 5. Git

- Repo này là `MAIN`. Mỗi việc làm trên **một nhánh riêng** (`git switch -c <module>-<viec>`), xong thì gộp vào `main`.
- Mỗi commit làm một việc, nội dung commit viết **không dấu** (theo lịch sử repo), dạng `<module>: <làm gì>`.
- **Không đưa lên git:** model `.nb/.onnx`, video, ảnh thử, `build/`, `.env`. Xem `.gitignore`.
- Sửa thuật toán thì **so trước/sau trên cùng dữ liệu** và ghi số liệu vào commit. Ví dụ vision: chạy 3000 khung video Sài Gòn với `-v`, rồi `diff` các dòng `khung ...`.
