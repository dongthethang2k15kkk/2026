"""DIEN-01: đọc MPU-6050 và trả về (fall, swerve, ax_mps2).

Gọi read_imu() đều đặn khoảng 100 Hz. Lắp cảm biến sao cho +X hướng
về trước, +Y sang trái và +Z lên trên, hoặc đổi axes khi khởi tạo.
Hiệu chuẩn khi xe đứng yên, dựng thẳng và đặt trên mặt phẳng.
chay: sudo ~/mpu-venv/bin/python -u ~/mpu6050_test.py --bus 0 --address 0x68
"""

import math
import struct
import time
from collections import deque


GRAVITY = 9.80665


class IMUDetector:
    """Xử lý mẫu IMU đã hiệu chuẩn trong hệ trục thân xe."""

    def __init__(self):
        self.gravity = None
        self.last_time = None
        self.ax = 0.0
        self.last_low_g = -math.inf
        self.tilt_since = None
        self.turn_direction = 0
        self.turn_since = None
        self.turn_candidate = 0
        self.last_turn_time = None
        self.reversals = deque()

    def update(self, timestamp, accel, gyro):
        """accel tính bằng m/s², gyro tính bằng độ/s, timestamp tính bằng giây."""
        magnitude = math.hypot(*accel)
        dt = timestamp - self.last_time if self.last_time is not None else 0
        if self.last_time is not None and dt <= 0:
            raise ValueError("Dấu thời gian IMU phải tăng")
        if self.gravity is None or dt > 0.25:
            self.__init__()
            self.gravity = tuple(a / magnitude for a in accel) if (
                0.85 * GRAVITY <= magnitude <= 1.15 * GRAVITY
            ) else (0.0, 0.0, 1.0)
            dt = 0
        self.last_time = timestamp

        # Quay vectơ trọng lực theo hệ trục thân xe rồi hiệu chỉnh chậm bằng accel.
        gx, gy, gz = self.gravity
        wx, wy, wz = map(math.radians, gyro)
        predicted = (
            gx + dt * (gy * wz - gz * wy),
            gy + dt * (gz * wx - gx * wz),
            gz + dt * (gx * wy - gy * wx),
        )
        if 0.85 * GRAVITY <= magnitude <= 1.15 * GRAVITY:
            weight = dt / (0.9 + dt)
            predicted = tuple((1 - weight) * p + weight * a / magnitude
                              for p, a in zip(predicted, accel))
        norm = math.hypot(*predicted)
        self.gravity = gx, gy, gz = tuple(p / norm for p in predicted)
        roll = math.degrees(math.atan2(gy, gz))
        pitch = math.degrees(math.atan2(-gx, math.hypot(gy, gz)))
        longitudinal = accel[0] - GRAVITY * gx
        self.ax += (dt / (0.08 + dt) if dt else 1.0) * (longitudinal - self.ax)

        # Ngưỡng low-g và thời gian giữ là giá trị khởi đầu để hiệu chỉnh từ log.
        if magnitude < 0.60 * GRAVITY:
            self.last_low_g = timestamp
        if max(abs(roll), abs(pitch)) > 60:
            if self.tilt_since is None:
                self.tilt_since = timestamp
        else:
            self.tilt_since = None
        fall = (
            self.tilt_since is not None
            and timestamp - self.tilt_since >= 0.20
            and timestamp - self.last_low_g <= 0.80
        )

        yaw_rate = gyro[2]
        direction = 0
        # Cua trái thường có roll âm và yaw rate dương với hệ trục này.
        if abs(roll) >= 8 and abs(yaw_rate) >= 18 and roll * yaw_rate < 0:
            direction = 1 if roll > 0 else -1
        if direction != self.turn_candidate:
            self.turn_candidate = direction
            self.turn_since = timestamp
        if direction and timestamp - self.turn_since >= 0.12 and not fall:
            if direction != self.turn_direction:
                if (self.last_turn_time is not None
                        and timestamp - self.last_turn_time <= 4.0):
                    self.reversals.append(timestamp)
                self.turn_direction = direction
            self.last_turn_time = timestamp
        while self.reversals and timestamp - self.reversals[0] > 4.0:
            self.reversals.popleft()
        if fall:
            self.reversals.clear()
            self.turn_direction = 0
            self.last_turn_time = None
        return int(fall), int(len(self.reversals) >= 3), self.ax


class MPU6050:
    """Giao tiếp I²C với MPU-6050 trên Linux."""

    def __init__(self, bus_number, address=0x68, axes=(1, 2, 3)):
        if sorted(map(abs, axes)) != [1, 2, 3]:
            raise ValueError("axes phải là hoán vị có dấu của (1, 2, 3)")
        x, y, z = axes
        parity = (-1) ** sum(abs(a) > abs(b) for a, b in ((x, y), (x, z), (y, z)))
        if parity * x * y * z < 0:
            raise ValueError("axes phải tạo hệ trục tay phải")
        from smbus2 import SMBus

        self.bus = SMBus(bus_number)
        self.address = address
        self.axes = tuple(axes)
        self.accel_bias = (0.0, 0.0, 0.0)
        self.gyro_bias = (0.0, 0.0, 0.0)
        self.detector = IMUDetector()
        try:
            if self.bus.read_byte_data(address, 0x75) != 0x68:
                raise OSError("WHO_AM_I không khớp MPU-6050")
            self.bus.write_byte_data(address, 0x6B, 0x01)
            time.sleep(0.10)
            # Bộ lọc khoảng 44 Hz, lấy mẫu 100 Hz, accel ±8 g, gyro ±500 °/s.
            for register, value in ((0x1A, 0x03), (0x19, 9), (0x1C, 0x10), (0x1B, 0x08)):
                self.bus.write_byte_data(address, register, value)
        except Exception:
            self.bus.close()
            raise

    def _read_sample(self):
        data = self.bus.read_i2c_block_data(self.address, 0x3B, 14)
        ax, ay, az, _, gx, gy, gz = struct.unpack(">7h", bytes(data))
        accel = (ax, ay, az)
        gyro = (gx, gy, gz)
        return (
            tuple(math.copysign(1, axis) * accel[abs(axis) - 1] * GRAVITY / 4096
                  for axis in self.axes),
            tuple(math.copysign(1, axis) * gyro[abs(axis) - 1] / 65.5
                  for axis in self.axes),
        )

    def calibrate(self, samples=200):
        """Đo độ lệch khi xe dựng thẳng, đứng yên và tắt động cơ."""
        if samples < 2:
            raise ValueError("Cần ít nhất hai mẫu để hiệu chuẩn")
        readings = []
        for _ in range(samples):
            accel, gyro = self._read_sample()
            readings.append(accel + gyro)
            time.sleep(0.01)
        columns = list(zip(*readings))
        means = [sum(column) / samples for column in columns]
        if (math.hypot(means[0], means[1]) > 0.20 * GRAVITY
                or abs(means[2] - GRAVITY) > 0.20 * GRAVITY
                or any(max(c) - min(c) > 0.15 * GRAVITY for c in columns[:3])
                or any(max(c) - min(c) > 8 for c in columns[3:])):
            raise ValueError("Kiểm tra hệ trục và giữ xe đứng yên, dựng thẳng khi hiệu chuẩn")
        self.accel_bias = (means[0], means[1], means[2] - GRAVITY)
        self.gyro_bias = tuple(means[3:])
        self.detector = IMUDetector()

    def read_imu(self):
        """Trả về (fall: int, swerve: int, ax: float) với ax tính bằng m/s²."""
        accel, gyro = self._read_sample()
        accel = tuple(value - bias for value, bias in zip(accel, self.accel_bias))
        gyro = tuple(value - bias for value, bias in zip(gyro, self.gyro_bias))
        return self.detector.update(time.monotonic(), accel, gyro)

    def close(self):
        self.bus.close()


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Đọc và ghi CSV thử nghiệm DIEN-01")
    parser.add_argument("--bus", required=True, type=int, help="Chỉ số trong /dev/i2c-N")
    parser.add_argument("--address", type=lambda value: int(value, 0), default=0x68)
    parser.add_argument("--axes", type=int, nargs=3, default=(1, 2, 3),
                        help="Hệ trục có dấu, ví dụ 2 -1 3")
    args = parser.parse_args()
    imu = MPU6050(args.bus, args.address, args.axes)
    try:
        imu.calibrate()
        start = time.monotonic()
        deadline = start
        print("time_s,fall,swerve,ax_mps2")
        while True:
            fall, swerve, ax = imu.read_imu()
            print(f"{time.monotonic() - start:.3f},{fall},{swerve},{ax:.4f}")
            deadline = max(deadline + 0.01, time.monotonic())
            time.sleep(max(0, deadline - time.monotonic()))
    except KeyboardInterrupt:
        pass
    finally:
        imu.close()
