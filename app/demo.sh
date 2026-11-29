#!/bin/sh
# Demo tren ban, MOT LENH:  cd ~/ATGT2026/MAIN && ./app/demo.sh
# Bat phat lai ban ghi (mac dinh 'saigon', GPS gia lap) + app, in link web. Ctrl+C tat ca hai.
# Chay that tren xe (cac module that): ./app/chay_xe.sh
cd "$(dirname "$0")/.."
BAN_GHI="${1:-saigon}"
PHAT=""
APP=""
dung() { kill $APP $PHAT 2>/dev/null; }   # Ctrl+C / tat: tat ca app lan phat lai
trap dung INT TERM HUP

# Module that (vision) dang gui goi thi khong phat lai: goi se tron lan
if .venv/bin/python -c "from common.bus import Subscriber as S; import sys; sys.exit(0 if S('vision').recv(1.0) is None else 1)"; then
    .venv/bin/python -m app.phat_lai phat "$BAN_GHI" --gps-gia --lap > data/phat_lai.log 2>&1 &
    PHAT=$!
    echo "Đang phát lại bản ghi '$BAN_GHI' (log: data/phat_lai.log)"
else
    echo "Vision thật đang chạy: không phát lại, app hiện dữ liệu thật."
fi
.venv/bin/python -u -m app.app &
APP=$!
wait $APP     # Ctrl+C: trap chay, wait tra ve
dung          # app tu dung (vd. cong 8000 da co nguoi dung): tat ca phat lai
wait 2>/dev/null