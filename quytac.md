# Quy tắc dự án ATGT 2026 (đọc trước khi viết code)

Mọi quy tắc của dự án đều nằm trong file này. Nhờ AI viết code (Claude, ChatGPT, Copilot, Cursor…) thì **đưa cho AI file này và README của module mình trước**, xem mục 9.

## 1. Ý tưởng chính

**Mỗi người chỉ lo module của mình: đọc cảm biến, rồi gửi gói JSON đúng định dạng đã chốt.** Người khác chỉ dùng đầu ra đó, không cần đọc code của nhau.

- Mỗi module là **một thư mục ở gốc `MAIN/`** và chạy thành **một tiến trình riêng**. Systemd tự bật module khi Pi khởi động và tự chạy lại khi module chết. Module này chết không kéo theo module khác.
- Những gì người khác cần biết về module của bạn nằm trong **thư mục module**:
  - `README.md`, mục **"Đầu ra"**: gửi gì, bao nhiêu lần mỗi giây, ý nghĩa từng trường. Viết cho người đọc.
  - `hop_dong.py`: cùng nội dung đó, viết cho máy kiểm. Gói gửi sai sẽ bị chặn lại.
- **Không import code của module khác, không đọc file của nhau.** Chỉ dùng gói tin.

**Được tự do, không cần xin phép:**
- tạo module mới;
- tạo thêm luồng tin mới trong module của mình (một module gửi được nhiều luồng);
- **nghe bất kỳ luồng nào**: bao nhiêu chương trình cùng nghe một luồng cũng được.

**Ràng buộc duy nhất:** luồng mình gửi phải **khai báo trong `hop_dong.py` của module mình** (mục 4a). Không khai báo thì người khác không biết luồng đó có gì để dùng, và `bus.py` cũng không cho gửi.

## 2. Cây thư mục

```
MAIN/
├── quytac.md              # file này
├── README.md              # sơ đồ hệ thống, bảng module
├── common/                # dùng chung: bus.py (gửi/nhận), hop_dong.py (kiểm gói)
├── config/                # cấu hình của xe: camera.ini, params.ini, ...
├── docs/                  # đặc tả thuật toán, đấu nối phần cứng
├── vision/                # camera + AI (C++), module làm đầy đủ nhất, xem làm mẫu
├── gps/  imu/  helmet/  output/  nguon/  nhat_ky/  ...  # thêm module mới thoải mái
├── requirements.txt       # thư viện Python cài bằng pip (mục 2b)
├── .venv/                 # môi trường Python chung (không lên git)
├── logs/                  # log khi chạy (không lên git)
└── npu-yolo26/            # SDK + model NPU (không lên git, chép riêng)
```

Một module gồm:

```
<module>/
├── README.md              # theo mẫu ở mục 6
├── hop_dong.py            # nếu module gửi gói tin
├── <code>                 # Python: <module>.py; C++: src/<khối>/ + Makefile
├── chay_xe.sh             # một lệnh chạy trên xe, đủ tham số
├── <module>.service       # systemd, chép từ vision/vision.service rồi sửa
└── tools/                 # script thử, phân tích log
```

Tham số (IP, cổng UART, MAC, ngưỡng…) **không viết cứng trong code**: để trong `config/<module>.ini` hoặc ở đầu file, có chú thích. Mật khẩu để trong `.env` (không lên git).

## 2a. Đặt tên

Mọi tên file, thư mục, trường JSON, khoá cấu hình đều **chữ thường, không dấu, nối bằng `_`**. Không dùng dấu cách hay chữ hoa, trừ tên lớp C++.

| Thứ | Quy tắc | Ví dụ |
|---|---|---|
| Thư mục module | Ngắn, không trùng module khác | `gps`, `imu`, `nguon`, `nhat_ky` |
| Luồng tin (`src`) | Luồng chính: **trùng tên thư mục**. Luồng thêm: `<thư_mục>_<tên>` | `vision`, `vision_bien_bao` |
| File Python chính | `<module>.py`; module có nhiều phần thì `<module>_<vai_trò>.py` | `gps/gps.py`, `helmet/helmet_receiver.py` |
| File Python khác | `snake_case.py`, tên nói nó làm gì | `imu/hieu_chuan.py`, `tools/doc_log.py` |
| C++ | File `snake_case.cpp/.hpp`; lớp `PascalCase`; hàm, biến `snake_case` | `camera_source.cpp`, `CameraSource` |
| Hợp đồng | Luôn là `<module>/hop_dong.py` | |
| Trường JSON | Tiếng Việt không dấu, `snake_case`. **Có đơn vị thì ghi ở cuối** (`_kmh`, `_s`, `_ms`, `_mps2`, `_m`, `_phan_tram`). Trường bool viết như câu khẳng định | `toc_do_kmh`, `tuoi_fix_s`, `cai_quai`, `nga` |
| Cấu hình | `config/<module>.ini`; khoá bắt đầu bằng tên thiết bị hoặc module | `camera_url`, `gps_port` |
| Chạy trên xe | `<module>/chay_xe.sh`; systemd `<module>/<module>.service`, cài thành `atgt-<module>` | `atgt-gps` |
| Script thử | Trong `<module>/tools/`, tên bắt đầu bằng động từ | `tools/thu_gui_gia.py`, `tools/track_stats.py` |
| Log | `logs/<luồng>.log` (`common/bus.py` tự tạo) | `logs/gps.log` |
| Nhánh git | `<module>-<viec>` | `gps-gui-goi`, `imu-hieu-chuan` |

Tài liệu `.md` viết tiếng Việt có dấu. Nội dung commit viết không dấu.

## 2b. Môi trường Python

Cả dự án dùng **một venv chung `MAIN/.venv`**. **Không tự tạo venv riêng** (như `~/mpu-venv`): người khác và systemd sẽ không biết venv đó tồn tại.

```bash
cd ~/ATGT2026/MAIN
source .venv/bin/activate          # mỗi lần mở terminal mới
python3 -m gps.gps                 # chạy module từ thư mục MAIN
```

- Venv được tạo với `--system-site-packages`, nên dùng luôn `cv2`, `numpy`, `serial` cài qua `apt`. **Không `pip install opencv`**: nặng, và lệch với OpenCV mà vision C++ đang dùng.
- Cần thư viện mới: `pip install <tên>`, rồi **thêm một dòng vào `requirements.txt`** (ghi module nào dùng), commit cùng code.
- Chưa có venv (máy mới, hoặc lỡ xoá):

  ```bash
  python3 -m venv --system-site-packages .venv && .venv/bin/pip install -r requirements.txt
  ```

- File `.service` của module Python chạy bằng `/home/orangepi/ATGT2026/MAIN/.venv/bin/python -m <module>.<file>`, với `WorkingDirectory=/home/orangepi/ATGT2026/MAIN`.

## 3. Gói tin

- Mỗi **luồng tin** có một cổng riêng. Mỗi gói là **một dòng JSON**, gửi multicast nội bộ (`239.255.0.1:<cổng>`, chỉ trong Pi, không ra Wi-Fi). Cách này chạy được giữa C++ và Python mà không cần cài thêm gì.
- **Nhiều chương trình cùng nghe một luồng được**, mỗi bên đều nhận đủ gói. Đo trên Pi: 3 bên nghe cùng lúc, mỗi bên nhận 2000/2000 gói, trễ khoảng 0,03 ms. Ai cần thì cứ tạo `Subscriber`, không làm ảnh hưởng ai.
- Mỗi gói có 4 trường chung (Python thì `common/bus.py` tự thêm):

  | Trường | Ý nghĩa |
  |---|---|
  | `v` | Phiên bản hợp đồng |
  | `src` | Tên luồng (mục 2a) |
  | `seq` | Số thứ tự, tăng 1 mỗi gói |
  | `t` | Thời điểm gửi, giây, đồng hồ `CLOCK_MONOTONIC` (Python `time.monotonic()`, C++ `steady_clock`) |

- **Mọi luồng có trường `ok`** (bool). `true` nghĩa là cảm biến đang cho dữ liệu tin được. Cảm biến lỗi, chưa sẵn sàng hay mất kết nối thì gửi `ok: false`, còn các trường giá trị để `null`.
- **Gửi đều theo `tan_so_hz` trong hợp đồng, kể cả khi không có gì mới**, kể cả khi cảm biến hỏng (lúc đó gửi `ok: false`). Gửi đều chính là nhịp tim của module.
- **Mỗi gói là trạng thái đầy đủ, không phải sự kiện.** Mất một gói không sao, gói sau thay thế. Bên nhận chỉ cần gói mới nhất.
- **Bên nhận** phải coi là **mất luồng** (báo lỗi, không coi là an toàn) khi một trong hai điều sau xảy ra:
  - quá `het_han_s` không có gói mới;
  - nhận được `ok: false`.

  Python có sẵn `sub.mat(msg)` để kiểm việc này.

## 4. Các luồng hiện có

Danh sách đúng nhất luôn là bảng in ra từ lệnh `python3 -m common.bus bang`, vì lệnh này đọc trực tiếp từ các `hop_dong.py`. Lệnh cũng in luôn cổng còn trống. Bảng dưới đây chỉ để tham khảo nhanh:

| Luồng | Cổng | Gửi ≥ (lần/s) | Hết hạn (s) | Trạng thái |
|---|---|---|---|---|
| vision | 5601 | 5 (thường ~20) | 0,5 | Đang chạy |
| gps | 5602 | 5 | 1,0 | Đang gửi |
| helmet | 5603 | 5 | 1,0 | Đang gửi |
| imu | 5604 | 20 | 0,5 | Đang gửi |
| nguon | 5605 | 5 | 1,0 | Hợp đồng **nháp** |
| output | 5606 | 5 | 1,0 | Đang gửi |
| app_phat_lai | 5607 | 2 | 2,0 | Chỉ khi phát lại |

Ai đang nghe luồng nào: xem mục "Đầu vào" trong README của từng module.

## 4a. Thêm luồng hoặc module mới (không cần xin phép)

1. Module mới: tạo thư mục `MAIN/<tên>/` (đặt tên theo mục 2a), có README theo mẫu ở mục 6.
2. Thêm luồng vào `<module>/hop_dong.py` của mình:
   - Cổng: lấy cổng trống do `python3 -m common.bus bang` in ra.
   - Một module gửi nhiều luồng thì `HOP_DONG = [ {...}, {...} ]`. Mẫu khai báo xem đầu file `common/hop_dong.py`.
   - Luồng nào cũng phải có `ok`, `tan_so_hz`, `het_han_s`.
3. Viết mục "Đầu ra" trong README: tần số, thời hạn, bảng trường, ví dụ gói.
4. Commit, rồi nhắn nhóm một câu: "có luồng mới `<tên>`, cổng `<số>`, xem `<module>/README.md`".

Muốn **nghe** luồng của người khác: cứ tạo `Subscriber("<luồng>")`, rồi ghi tên luồng đó vào mục "Đầu vào" trong README của mình. Nhờ vậy chủ luồng biết ai đang dùng trước khi sửa gì.

## 5. Viết code module

**Python** (bật `.venv`, chạy từ thư mục `MAIN`: `python3 -m <module>.<file>`, xem mục 2b):

```python
from common.bus import Publisher, Subscriber

pub = Publisher("gps")          # cổng, phiên bản lấy từ gps/hop_dong.py
pub.send({"ok": True, "lat": 21.03, "lng": 105.85, "toc_do_kmh": 32.5, "tuoi_fix_s": 0.4})

sub = Subscriber("vision")
msg = sub.recv(timeout=0.2)     # timeout=0: không chờ (nghe nhiều luồng cùng lúc)
if sub.mat(msg) or not msg["ok"]:
    ...                         # không biết tình hình -> báo lỗi
```

**C++:** xem `vision/src/io/udp_publisher.hpp` và `vision/src/io/vision_message.cpp`.

Ba yêu cầu bắt buộc về nhịp gửi:

- **Đọc cảm biến không được chặn vòng gửi.** Cảm biến chậm hay treo (UART, BLE, I2C) thì đọc ở luồng riêng (như `GPSWorker`) hoặc đặt timeout. Vòng chính vẫn phải gửi đúng nhịp.
- **Lỗi cảm biến thì không thoát:** gửi `ok: false` rồi thử lại. Chỉ thoát khi cấu hình sai (sai tên cổng, sai file).
- Giữ nhịp bằng `time.monotonic()`, không cộng dồn `sleep` (sẽ trôi dần).

**Lỗi và log:** khi chạy trên xe, không ai nhìn terminal.

- Gói sai hợp đồng **không được gửi đi**. `bus.py` tự ghi lỗi vào **`logs/<luồng>.log`** và stderr; khi chạy bằng systemd thì xem bằng `journalctl -u atgt-<module>`. Bên nhận thấy module im lặng nên sẽ báo lỗi trên xe, nhờ vậy lỗi không bị lờ đi.
- Log của module thì dùng `logging` (ghi file), không dùng `print`.
- Lúc đang viết code thì chạy với `ATGT_STRICT=1`: gói sai sẽ báo lỗi ngay tại dòng gửi.

## 5a. Lỗi ở module nào, phần nào

Trang Thiết bị của app ghi lỗi ở module nào và ở phần nào của module đó. Ai lo module đó thì sửa.

| Trạng thái app thấy | Nghĩa | Sửa ở |
|---|---|---|
| `ok: false` | Module chạy, gửi đều, nhưng báo cảm biến không đọc được (chưa cắm, hỏng, chưa có fix) | Phần cảm biến: dây nối, đọc cảm biến |
| Mất luồng | Quá `het_han_s` không có gói: chương trình chết hoặc chưa chạy | Phần gửi gói |
| Sai hợp đồng, gửi chậm | Gói không khớp `hop_dong.py`, hoặc ít hơn `tan_so_hz` | Phần gửi gói |

Một module mất thì các module khác vẫn chạy bình thường: không ai import code của ai, bên nhận coi mất luồng là "không biết" chứ không chết theo.
## 6. Mẫu README của module

```markdown
# <module> — <làm gì, 1 câu>
Người phụ trách: ...

## Phần cứng
Linh kiện, chân nối, nguồn, quyền truy cập (nhóm i2c/dialout...).

## Đầu ra (hợp đồng, khớp hop_dong.py)
Mỗi luồng gửi đi một mục:
- Luồng: ...   Cổng: ...   Gửi đều: ... lần/s   Bên nhận coi là mất luồng sau: ... s
- Ví dụ gói: { ... }
- Bảng trường: tên | kiểu | đơn vị | ý nghĩa | khi nào null

## Đầu vào
Nghe những luồng nào, dùng trường gì. Không nghe gì thì ghi "không".

## Chạy
- Trên xe: ./chay_xe.sh hoặc systemd
- Thử trên bàn, không cần xe: ...

## Đã thử / còn thiếu
Thử trên gì, kết quả (có số liệu), còn gì chưa làm.
```

## 7. Đổi hợp đồng

- Sửa **cả** `hop_dong.py`, mục "Đầu ra" trong README, và code gửi, **trong cùng một commit**.
- **Thêm luồng mới, hoặc thêm trường vào luồng của mình:** tự làm, không cần duyệt. Bên nhận cũ vẫn chạy được (bỏ qua trường lạ). Báo nhóm một câu.
- **Đổi nghĩa, đổi kiểu hay xoá trường** của một luồng đang có người nghe: tăng `v` và **hỏi những người đó trước**. Ai đang nghe thì xem mục "Đầu vào" trong README các module.
- Gửi một trường chưa có trong `hop_dong.py` cũng là sai hợp đồng: phải khai báo trước rồi mới gửi.

## 8. Trước khi gộp code vào `main`

1. Chạy module, rồi ở cửa sổ khác chạy `python3 -m common.bus kiem_tra <luồng> 30` cho từng luồng mình gửi. Phải ra **DAT** (đúng định dạng, đủ tần số, không có khoảng trống quá hạn).
2. Thử cả lúc **rút cảm biến**: module vẫn phải gửi đều với `ok: false`, và `kiem_tra` vẫn **DAT**.
3. README có mục "Đã thử" với số liệu.
4. Sửa thuật toán thì so trước/sau trên cùng dữ liệu và ghi số liệu vào commit. Ví dụ vision: 3000 khung video Sài Gòn với `-v`, `diff` các dòng `khung ...`.

**Git:**

- Mỗi việc một nhánh: `git switch -c <module>-<viec>`.
- Nội dung commit viết không dấu, dạng `<module>: <làm gì>`.
- **Không đưa lên git** model (`.nb`, `.onnx`), video, ảnh thử, `build/`, `logs/`, `.env`.

## 9. Dùng AI viết code

Đưa cho AI **file này + README và `hop_dong.py` của module mình**, rồi yêu cầu nó làm theo. Nếu bạn là AI đang đọc file này, bạn phải tuân thủ:

1. Chỉ sửa trong thư mục module đang làm (được tạo module mới nếu người dùng yêu cầu). Cần sửa `common/`, `config/` của module khác, hay thư mục module khác thì **dừng lại và hỏi người dùng**.
2. Gói gửi đi phải đúng `<module>/hop_dong.py`. Python thì dùng `common.bus.Publisher`, không tự viết socket.
3. Được thêm luồng mới, hoặc thêm trường vào luồng của module mình, theo mục 4a: khai báo trong `hop_dong.py` và README **trước khi** gửi. **Không** đổi nghĩa, đổi kiểu hay xoá trường của luồng đã có người nghe. Việc đó phải để người dùng hỏi nhóm (mục 7).
4. Giữ đúng nhịp gửi; cảm biến lỗi thì gửi `ok: false`, không thoát, không bỏ nhịp (mục 5).
5. Không viết cứng tham số; không dùng `print` cho lỗi khi chạy trên xe, dùng `logging`. Đặt tên theo mục 2a. Thư viện mới thì thêm vào `requirements.txt` (mục 2b), không tạo venv riêng.
6. Không import code của module khác. Cần dữ liệu của module khác thì nhận gói qua `common.bus.Subscriber`.
7. Xong việc thì chạy `python3 -m common.bus kiem_tra <luồng>` cho từng luồng mình gửi, và báo kết quả thật, kể cả khi không đạt.
