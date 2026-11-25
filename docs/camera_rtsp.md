    # BÁO CÁO CHI TIẾT: CẤU HÌNH VÀ KẾT NỐI CAMERA IP QUA LUỒNG RTSP TRÊN ORANGE PI

Báo cáo này tổng hợp chi tiết toàn bộ quá trình thiết lập phần cứng, cấu hình mạng, sử dụng công cụ dò tìm và triển khai mã nguồn Python để kết nối thành công luồng dữ liệu hình ảnh (RTSP) từ Camera IP về bo mạch nhúng Orange Pi 4 Pro.

---

## 1. SƠ ĐỒ KẾT NỐI PHẦN CỨNG 


* **Kết nối Camera - Orange Pi:** Sử dụng dây cáp mạng LAN (RJ45) cắm trực tiếp từ cổng Ethernet của Camera vào cổng Ethernet của Orange Pi. Camera được cấp nguồn riêng bằng nguồn DC 12V (Qua một bộ chuyển đổi gồm Adapter 5V và mạch Buck-Boost).
* **Kết nối Máy tính - Orange Pi:** Máy tính kết nối vào mạng Wi-Fi cục bộ (BK-AUTO) do Orange Pi phát (hoặc cùng lớp mạng) để thực hiện điều khiển từ xa qua giao thức SSH bằng phần mềm VS Code (IP Wi-Fi của Orange Pi trong quá trình thực hiện là `192.168.1.135`).

---

## 2. PHẦN MỀM SỬ DỤNG

Để thực hiện cấu hình thiết bị và xử lý luồng dữ liệu, các công cụ sau đã được sử dụng:

### A. Công cụ cấu hình IP: HiToolsDelivery (Phần mềm của Hikvision, phiên bản nâng cấp của SADP tool)
* **Chức năng:** Quét tìm các thiết bị Camera IP trong mạng LAN, cho phép chỉnh sửa cấu hình mạng (IP, Gateway, Subnet Mask) của camera từ xa mà không cần truy cập Web Browser.
* **Cách tải:** Đây là công cụ quản lý thiết bị chuyên dụng của hãng. Tải trực tiếp từ web [Hikvision](hikvision.com)

### B. Bộ công cụ xử lý đa phương tiện: FFmpeg
* **Chức năng:** Thực hiện kiểm tra, gỡ lỗi kết nối và chụp thử khung hình từ luồng RTSP của Camera qua Terminal để xác định nhanh tính đúng đắn của URL trước khi viết code.
* **Cách cài đặt trên Orange Pi:**
  ```bash
  sudo apt update
  sudo apt install ffmpeg -y
  ```

---

## 3. CẤU HÌNH ĐỊA CHỈ MẠNG IP

Do kết nối trực tiếp bằng dây LAN và không có router cấp DHCP tự động, hệ thống bắt buộc phải cấu hình IP tĩnh cho cả Orange Pi và Camera cùng nằm trong một lớp mạng (10.10.10.X) Ở đây dùng Orange Pi(10.10.10.10), Camera (10.10.10.20)

### 1. Bước 1: Đặt IP tĩnh cho cổng Ethernet trên Orange Pi
* **1** Kiểm tra tên kết nối Ethernet hiện tại bằng lệnh:
```bash
nmcli connection show
```
Kết quả xác định tên cổng mạng dây là: "Ethernet connection 1"

* **2** Tiến hành đặt IP tĩnh là 10.10.10.10 với Subnet mask 255.255.255.0  
```bash
sudo nmcli connection modify "Ethernet connection 1" ipv4.addresses 10.10.10.10/24 ipv4.method manual
```

* **3** Khởi động lại cấu hình mạng mạng dây để áp dụng thay đổi:
```bash
sudo nmcli connection up "Ethernet connection 1"
```
### 2. Bước 2: Đổi IP tĩnh cho Camera bằng phần mềm HiToolsDelivery
* **1** Mở phần mềm trên máy tính. Phần mềm tự động quét và tìm thấy Camera đang kết nối(Camera được cắm vào laptop qua cổng LAN để dò).

* **2** Chọn thiết bị và tiến hành đổi các thông số mạng tại tab chỉnh sửa thông số:

IPv4 Address: 10.10.10.20 (Đặt camera nằm cùng dải mạng với Orange Pi)

IPv4 Subnet Mask: 255.255.255.0

IPv4 Gateway: 10.10.10.1 (Trỏ cổng kết nối về IP của Orange Pi)

* **3** Nhập mật khẩu quản trị của camera để xác nhận và nhấn lưu lại.(Khi đăng nhập web thì để trống mật khẩu, còn dùng tool này nhập mật khẩu `admin` để hoàn tất)

### 3. Bước 3: Bước 3: Kiểm tra thông suốt đường truyền
Từ Terminal của Orange Pi, gõ lệnh Ping tới IP mới của Camera để kiểm tra:
```bash
ping 10.10.10.20
```
Kết quả phản hồi thành công: `0% packet loss` chứng minh kết nối vật lý và định tuyến IP hoàn toàn chính xác.

---

## 4. TEST CAMERA LẤY LUỒNG HÌNH ẢNH
Để tích hợp việc lấy luồng camera vào ứng dụng OpenCV, mã nguồn Python (testcam.py) được thiết kế đồng bộ.
```bash
import cv2
import os

# Đường dẫn RTSP chuẩn Xiongmai đã được xác minh qua FFmpeg
rtsp_url = "rtsp://10.10.10.20:554/user=admin&password=&channel=1&stream=0.sdp"

print(f" Đang thử kết nối tới luồng: {rtsp_url}")

# Khởi tạo đối tượng Capture kết nối luồng video từ Camera
cap = cv2.VideoCapture(rtsp_url)

if not cap.isOpened():
    print(" LỖI: Không thể kết nối tới luồng RTSP của camera. Hãy kiểm tra lại dây cáp hoặc IP!")
else:
    print(" Đã kết nối thông suốt! Đang tiến hành chụp 1 khung hình...")
    ret, frame = cap.read()

    if ret:
        # Tự động lấy đường dẫn tuyệt đối của thư mục chứa file testcam.py hiện tại
        current_dir = os.path.dirname(os.path.abspath(__file__))
        filename = os.path.join(current_dir, "camera_test.jpg")
        
        # Tiến hành ghi dữ liệu ma trận ảnh ra file
        cv2.imwrite(filename, frame)
        print(f" XUẤT SẮC! File ảnh đã được lưu chính xác tại: {filename}")
    else:
        print(" LỖI: Đã bắt được luồng cấu trúc RTSP nhưng luồng dữ liệu hình ảnh rỗng.")

# Giải phóng bộ nhớ và đóng luồng kết nối camera
cap.release()
``` 

---
---
*Báo cáo được viết bởi **Văn Tiến Dũng**.*  
*ngày: 27/05/2026*
