#!/bin/sh
# Chay helmet tren xe: BLE mu bao hiem -> luong helmet (5603). systemd goi file nay (helmet.service).
# Chay tay de thu:  ./helmet/chay_xe.sh   (tham so them vao sau duoc chuyen tiep, vd. --help)
set -e
cd "$(dirname "$0")/.."   # thu muc MAIN: python -m <module> chay tu day

# MAC cua mu xe minh: xem bang  python3 -m helmet.tools.quet_ble  roi dien vao day
MAC=""
[ -n "$MAC" ] && set -- --mac "$MAC" "$@"
exec .venv/bin/python -u -m helmet.helmet_receiver  "$@"