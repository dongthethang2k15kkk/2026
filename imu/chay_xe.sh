#!/bin/sh
# Chay imu tren xe: MPU-6050 -> luong imu (5604). systemd goi file nay (imu.service).
# Chay tay de thu:  ./imu/chay_xe.sh   (tham so them vao sau duoc chuyen tiep, vd. --help)
set -e
cd "$(dirname "$0")/.."   # thu muc MAIN: python -m <module> chay tu day

exec .venv/bin/python -u -m imu.imu --bus 0 --address 0x68 --axes 1 2 3 "$@"