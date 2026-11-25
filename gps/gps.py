import threading
import time
from typing import Optional, Tuple, TypedDict

import serial


class GPSData(TypedDict):
    valid: bool
    lat: Optional[float]
    lng: Optional[float]
    current_speed: Optional[float]  # km/h, None nếu chưa có fix / dữ liệu cũ
    last_update: float              # time.monotonic() của lần cập nhật hợp lệ cuối


class GPSWorker:
    """
    Đọc GPS NEO-6M qua UART bằng pyserial, chạy ở thread nền.
    Chỉ dùng câu $GPRMC/$GNRMC (đã đủ vị trí + tốc độ + trạng thái fix).
    """

    KNOTS_TO_KMH = 1.852

    def __init__(
        self,
        port: str = "/dev/ttyS7", # UART7: Pin 8 (TX) & Pin 10 (RX)
        baudrate: int = 9600,
        min_speed_kmh: float = 2.0,    # dưới ngưỡng này coi như đứng yên (lọc nhiễu)
        max_age: float = 3.0,          # quá số giây này không có dữ liệu mới -> stale
        reconnect_delay: float = 2.0,
    ) -> None:
        self.port = port
        self.baudrate = baudrate
        self.min_speed_kmh = min_speed_kmh
        self.max_age = max_age
        self.reconnect_delay = reconnect_delay

        self._lock = threading.Lock()
        self._data: GPSData = {
            "valid": False,
            "lat": None,
            "lng": None,
            "current_speed": None,
            "last_update": 0.0,
        }

        self._running = False
        self._thread: Optional[threading.Thread] = None
        self._ser: Optional[serial.Serial] = None

    # ------------------------------------------------------------------ parsing
    @staticmethod
    def _verify_checksum(sentence: str) -> bool:
        """Kiểm tra checksum NMEA (*XX) để lọc gói rác/cắt dở."""
        if not sentence.startswith("$") or "*" not in sentence:
            return False
        body, _, checksum_hex = sentence[1:].partition("*")
        if len(checksum_hex) < 2:
            return False
        calc = 0
        for ch in body:
            calc ^= ord(ch)
        try:
            return calc == int(checksum_hex[:2], 16)
        except ValueError:
            return False

    @staticmethod
    def _nmea_to_decimal(coord_str: str, direction: str) -> Optional[float]:
        """DDMM.MMMM (hoặc DDDMM.MMMM) -> độ thập phân."""
        if not coord_str or direction not in ("N", "S", "E", "W"):
            return None
        try:
            raw = float(coord_str)
        except ValueError:
            return None
        degrees = int(raw // 100)
        minutes = raw - degrees * 100
        decimal = degrees + minutes / 60.0
        if direction in ("S", "W"):
            decimal = -decimal
        return round(decimal, 6)

    def _handle_sentence(self, line: str) -> None:
        if not self._verify_checksum(line):
            return
        fields = line.split("*", 1)[0].split(",")
        if fields[0] not in ("$GPRMC", "$GNRMC") or len(fields) < 8:
            return

        # fields[2]: A = fix hợp lệ, V = chưa fix
        if fields[2] != "A":
            self._invalidate()
            return

        lat = self._nmea_to_decimal(fields[3], fields[4])
        lng = self._nmea_to_decimal(fields[5], fields[6])
        if lat is None or lng is None:
            self._invalidate()
            return

        try:
            speed_kmh = float(fields[7]) * self.KNOTS_TO_KMH
        except ValueError:
            return  # gói thiếu tốc độ: bỏ qua, không ghi đè dữ liệu cũ
        if speed_kmh < self.min_speed_kmh:
            speed_kmh = 0.0

        with self._lock:
            self._data["valid"] = True
            self._data["lat"] = lat
            self._data["lng"] = lng
            self._data["current_speed"] = round(speed_kmh, 2)
            self._data["last_update"] = time.monotonic()

    def _invalidate(self) -> None:
        with self._lock:
            self._data["valid"] = False
            self._data["current_speed"] = None

    # ------------------------------------------------------------------ serial
    def _open_port(self) -> None:
        self._ser = serial.Serial(self.port, self.baudrate, timeout=1.0)
        self._ser.reset_input_buffer()  # bỏ rác lúc mới mở cổng

    def _close_port(self) -> None:
        try:
            if self._ser and self._ser.is_open:
                self._ser.close()
        except (serial.SerialException, OSError):
            pass
        self._ser = None

    def _read_loop(self) -> None:
        while self._running:
            try:
                if self._ser is None or not self._ser.is_open:
                    self._open_port()
                    print(f"[GPS] Đã mở {self.port} ({self.baudrate} baud).")

                raw = self._ser.readline()  # chờ tối đa timeout=1s
                if not raw:
                    continue
                line = raw.decode("ascii", errors="ignore").strip()
                self._handle_sentence(line)

            except (serial.SerialException, OSError) as e:
                print(f"[GPS ERROR] Lỗi UART: {e} -> thử kết nối lại sau {self.reconnect_delay}s")
                self._invalidate()
                self._close_port()
                time.sleep(self.reconnect_delay)
            except Exception as e:
                print(f"[GPS ERROR] Lỗi không mong đợi: {e}")
                time.sleep(0.2)

    # ------------------------------------------------------------------ public
    def start(self) -> bool:
        """Mở cổng và chạy thread nền. Trả False nếu không mở được cổng."""
        if self._thread and self._thread.is_alive():
            return True
        try:
            self._open_port()
        except (serial.SerialException, OSError) as e:
            print(f"[GPS ERROR] Không mở được {self.port}: {e}")
            return False
        self._running = True
        self._thread = threading.Thread(target=self._read_loop, daemon=True)
        self._thread.start()
        print(f"[GPS] Đã khởi động luồng đọc trên {self.port} ({self.baudrate} baud).")
        return True

    def get_latest_data(self) -> GPSData:
        """Bản sao dữ liệu mới nhất; tự đánh dấu invalid nếu dữ liệu đã cũ."""
        with self._lock:
            data = self._data.copy()
        if data["valid"] and (time.monotonic() - data["last_update"]) > self.max_age:
            data["valid"] = False
            data["current_speed"] = None
        return data

    def get_fix(self) -> Optional[Tuple[float, float, float]]:
        """Trả (lat, lng, current_speed_kmh) hoặc None nếu chưa có fix hợp lệ."""
        data = self.get_latest_data()
        if not data["valid"]:
            return None
        return data["lat"], data["lng"], data["current_speed"]  # type: ignore[return-value]

    def stop(self) -> None:
        self._running = False
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=2.0)
        self._close_port()
        print("[GPS] Đã dừng luồng GPS và đóng cổng UART.")


if __name__ == "__main__":
    gps = GPSWorker(port="/dev/ttyS7", baudrate=9600)
    if not gps.start():
        raise SystemExit(1)

    speed_limit: Optional[float] = 50.0  # sau này lấy từ Camera AI (có thể là None)

    try:
        while True:
            fix = gps.get_fix()
            if fix is None:
                print("[GPS] Đang dò vệ tinh ngoài trời (chưa fix / mất tín hiệu)...")
            else:
                lat, lng, speed = fix
                if speed_limit is None:
                    status = "Chưa biết giới hạn tốc độ"
                elif speed > speed_limit:
                    status = "CẢNH BÁO QUÁ TỐC ĐỘ!"
                else:
                    status = "An toàn"
                print(f"({lat}, {lng}) | {speed} km/h | Giới hạn: {speed_limit} -> {status}")
            time.sleep(0.5)
    except KeyboardInterrupt:
        print("\nĐang thoát...")
    finally:
        gps.stop()
