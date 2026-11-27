import glob
import math
import os
import threading
import time


def find_pl4_gpio_num() -> int:
    """Tự động tìm số GPIO của chân PL4 trên Orange Pi 4 Pro qua sysfs."""
    chips = []
    for base_file in sorted(glob.glob("/sys/class/gpio/gpiochip*/base")):
        chip_dir = os.path.dirname(base_file)
        with open(base_file, "r") as f:
            base = int(f.read().strip())
        with open(os.path.join(chip_dir, "ngpio"), "r") as f:
            ngpio = int(f.read().strip())
        chips.append((os.path.basename(chip_dir), base, ngpio))

    print(f"[GPIO Info] Các chip tìm thấy: {chips}")

    # Trên SoC Allwinner, bank PL nằm ở chip thứ 2 (R_PIO có ngpio nhỏ, thường là 64)
    for _, base, ngpio in chips:
        if base > 0 and ngpio <= 64:
            return base + 4  # base + offset 4 (PL4)

    # Trường hợp gộp chung 1 gpiochip duy nhất: ('L' - 'A') * 32 + 4 = 356
    return 356


class MosfetAlert:
    def __init__(self, gpio_num: int | None = None):
        self.gpio_num = str(gpio_num if gpio_num is not None else find_pl4_gpio_num())
        self.gpio_path = f"/sys/class/gpio/gpio{self.gpio_num}"
        self.value_path = f"{self.gpio_path}/value"
        self._lock = threading.Lock()
        self._off_timer: threading.Timer | None = None
        self._setup_gpio()

    def _setup_gpio(self):
        if not os.path.exists(self.gpio_path):
            with open("/sys/class/gpio/export", "w") as f:
                f.write(self.gpio_num)
            for _ in range(30):
                if os.access(f"{self.gpio_path}/direction", os.W_OK):
                    break
                time.sleep(0.01)

        with open(f"{self.gpio_path}/direction", "w") as f:
            f.write("out")

        self._write_pin(0)

    def _write_pin(self, state: int):
        with open(self.value_path, "w") as f:
            f.write("1" if state else "0")

    def _turn_off_callback(self, duration_sec: float):
        with self._lock:
            self._write_pin(0)
            self._off_timer = None
        print(f"[Alert] Đã tắt còi KY-012 & LED đỏ (hoàn thành {duration_sec} giây).")

    def trigger_alert(self, duration_sec: float):
        """
        Kích mức HIGH tại PL4 (Pin 7) cho LED đỏ 5mm và còi KY-012
        trong `duration_sec` giây (chạy ngầm, không chặn luồng chính).
        """
        if duration_sec <= 0:
            return

        with self._lock:
            if self._off_timer is not None:
                self._off_timer.cancel()

            print(f"[Alert] Kích còi KY-012 + LED đỏ trong {duration_sec} giây...")
            self._write_pin(1)  # Digital HIGH (3.3V)
            self._off_timer = threading.Timer(
                duration_sec, self._turn_off_callback, args=(duration_sec,)
            )
            self._off_timer.daemon = True
            self._off_timer.start()

    def stop_now(self):
        with self._lock:
            if self._off_timer is not None:
                self._off_timer.cancel()
                self._off_timer = None
            self._write_pin(0)

    def cleanup(self):
        self.stop_now()
        if os.path.exists(self.gpio_path):
            with open("/sys/class/gpio/unexport", "w") as f:
                f.write(self.gpio_num)


if __name__ == "__main__":
    alert = MosfetAlert(gpio_num=356)
    print(f"Đã khởi tạo PL4 tại GPIO {alert.gpio_num}")

    # Chỉ cần chỉnh thời gian kêu còi/đèn tại đây (tính bằng giây)
    alert_duration = 2.5
    step_interval = 0.5
    # Cho vòng lặp chính chạy dư thêm 0.5s sau khi còi tắt để xem trọn log
    total_steps = math.ceil((alert_duration + 0.5) / step_interval) + 1

    try:
        alert.trigger_alert(alert_duration)

        # Vòng lặp chính vẫn chạy bình thường trong lúc còi kêu
        for i in range(total_steps):
            print(f"Main loop đang chạy... ({i * step_interval:.1f}s)")
            time.sleep(step_interval)
    except KeyboardInterrupt:
        print("\nĐã dừng bằng Ctrl+C.")
    finally:
        alert.cleanup()