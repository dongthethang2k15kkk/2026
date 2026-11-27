#!/bin/sh
# Chay output tren xe: LED guong trai/phai + coi theo muc canh bao. systemd goi file nay (output.service).
# Chay tay de thu:  ./output/chay_xe.sh        Thu tren ban, khong bat chan nao:  ./output/chay_xe.sh --coi -1
set -e
cd "$(dirname "$0")/.."   # thu muc MAIN

# So GPIO sysfs (PLn = 352 + n). -1 = chua dau, chi ghi log. Coi: PL4 = chan 7 (theo vision/tools/mofset/mofset.py)
LED_TRAI=-1
LED_PHAI=-1
COI=356

exec .venv/bin/python -u -m output.output --led-trai "$LED_TRAI" --led-phai "$LED_PHAI" --coi "$COI" "$@"