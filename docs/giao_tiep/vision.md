# Hợp đồng: vision → output (UDP 127.0.0.1:5601), phiên bản 1

Code dựng gói tin: `vision/src/io/vision_message.cpp`. Sửa trường nào thì sửa cả file này.

## Khi nào gửi

- **Mỗi khung hình đã xử lý một gói.** Khoảng 20 gói/giây với camera 1080p.
- Khi không có khung mới (camera rớt), cứ **200 ms gửi một gói** với `cam_ok: false`.
- Bên nhận: **quá 0,5 s không có gói** thì coi là mất vision (chương trình chết hoặc đang khởi động lại) và phải báo lỗi cho người lái.

## Gói tin

```json
{"v":1,"src":"vision","seq":812,"t":7155.659,"cam_ok":true,"fps":22.7,"tre_ms":60,
 "anh":[1920,1080],"muc_trai":null,"muc_phai":null,
 "xe":[{"id":3,"lop":"truck","diem":0.87,"khung":[812,300,1290,760],"tau":3.21},
       {"id":5,"lop":"car","diem":0.74,"khung":[1073,49,1143,109],"tau":null}]}
```

| Trường | Kiểu | Ý nghĩa |
|---|---|---|
| `v`, `src`, `seq`, `t` | | Xem [tong_quan.md](tong_quan.md) |
| `cam_ok` | bool | `false` nghĩa là vision **đang không nhìn thấy gì** (camera rớt hoặc chưa khởi động xong). Khi đó `xe` rỗng nhưng **không có nghĩa là không có xe**. Output phải báo lỗi, không được coi là mức 0. |
| `fps` | số | Tốc độ xử lý hiện tại, cập nhật mỗi 30 khung (0 lúc mới chạy) |
| `tre_ms` | số | Từ lúc khung hình đến tới lúc có kết quả. `-1` khi không đo được |
| `anh` | [rộng, cao] | Kích thước ảnh mà toạ độ `khung` dựa vào |
| `muc_trai`, `muc_phai` | 0–3 hoặc `null` | Mức cảnh báo mỗi bên (đặc tả 0.2 mục 6). **Hiện luôn là `null`**: chưa làm (bước 3d). `null` nghĩa là "chưa tính được", không phải 0. Khi làm xong bước 3d sẽ ghi lại ngưỡng ở đây. |
| `xe` | danh sách | Các xe đang theo dõi (đã có ID) |
| `xe[].id` | số nguyên | ID cố định của xe trong suốt lúc theo dõi |
| `xe[].lop` | `car` / `bus` / `truck` | Nhãn sau bỏ phiếu theo thời gian (đặc tả 0.2 mục 2) |
| `xe[].diem` | 0–1 | Điểm của khung khớp gần nhất |
| `xe[].khung` | [x0, y0, x1, y1] | Điểm ảnh, đã lọc Kalman |
| `xe[].tau` | giây hoặc `null` | Thời gian tới va chạm, tính từ độ phình của khung (đặc tả 0.2 mục 4). `null` khi không tính được |

## Ví dụ bên nhận (Python)

```python
from common.bus import Subscriber, CONG

sub = Subscriber(CONG["vision"])
while True:
    msg = sub.recv(timeout=0.5)
    if msg is None or sub.tuoi(msg) > 0.5:
        bao_loi("mat vision")          # chương trình vision chết / treo
    elif not msg["cam_ok"]:
        bao_loi("mat camera")          # vision sống nhưng không thấy gì
    else:
        xu_ly(msg["muc_trai"], msg["muc_phai"], msg["xe"])
```
