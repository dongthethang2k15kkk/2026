"""Thu camera: chup 1 khung tu camera that va luu ra camera_test.jpg.

Dua tren testcam/testcam.py (Van Tien Dung, 27/05/2026). URL lay tu config/camera.ini
de chi co MOT cho ghi dia chi camera.

Cach dung (o thu muc MAIN):
    python3 vision/tools/testcam.py                 # dung camera_url trong config/camera.ini
    python3 vision/tools/testcam.py rtsp://...      # thu URL khac (vd. stream=1.sdp)

Khong duoc thi kiem tra theo thu tu: ping 10.10.10.20 -> ffprobe <url> -> chay lai script nay.
Cach dat IP: docs/camera_rtsp.md
"""
import os
import sys
import time

# Ep FFmpeg dung TCP de chong vo hinh khi xe di chuyen (phai dat truoc khi import cv2)
os.environ.setdefault("OPENCV_FFMPEG_CAPTURE_OPTIONS", "rtsp_transport;tcp")
import cv2  # noqa: E402

MAIN = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def url_tu_config():
    path = os.path.join(MAIN, "config", "camera.ini")
    with open(path, encoding="utf-8-sig") as f:
        for line in f:
            line = line.split("#", 1)[0].strip()
            if "=" in line:
                k, v = line.split("=", 1)
                if k.strip() == "camera_url":
                    return v.strip()
    sys.exit(f"Khong thay camera_url trong {path}")


def main():
    url = sys.argv[1] if len(sys.argv) > 1 else url_tu_config()
    print(f"Dang thu ket noi toi luong: {url}")
    t0 = time.monotonic()
    cap = cv2.VideoCapture(url, cv2.CAP_FFMPEG)
    cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
    if not cap.isOpened():
        sys.exit("LOI: Khong the ket noi toi luong RTSP cua camera. Kiem tra day cap, IP, nguon 12V!")
    print(f"Da ket noi sau {time.monotonic() - t0:.1f} s. {int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))}x"
          f"{int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))}, {cap.get(cv2.CAP_PROP_FPS):.1f} fps")

    # Doc bo 5 khung dau de camera kip can bang sang (Auto Exposure)
    ok, frame = False, None
    for _ in range(5):
        ok, frame = cap.read()
    if not ok or frame is None:
        cap.release()
        sys.exit("LOI: Da bat duoc luong RTSP nhung du lieu hinh anh rong.")

    # Do nhanh toc do luong: 60 khung
    t1 = time.monotonic()
    n = sum(1 for _ in range(60) if cap.read()[0])
    print(f"Toc do doc: {n / (time.monotonic() - t1):.1f} khung/giay")

    out = os.path.join(os.getcwd(), "camera_test.jpg")
    cv2.imwrite(out, frame)
    print(f"Da luu anh: {out}")
    cap.release()


if __name__ == "__main__":
    main()
