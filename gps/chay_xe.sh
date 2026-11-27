#!/bin/sh
# Chay gps tren xe: GPS NEO-6M -> luong gps (5602). systemd goi file nay (gps.service).
# Chay tay de thu:  ./gps/chay_xe.sh   (tham so them vao sau duoc chuyen tiep, vd. --help)
set -e
cd "$(dirname "$0")/.."   # thu muc MAIN: python -m <module> chay tu day

exec .venv/bin/python -u -m gps.gps_gui --port /dev/ttyS7 --baud 9600 "$@"