#!/bin/sh
# Chay app tren xe: nghe bus, ghi nhat ky chuyen di (data/nhat_ky), phuc vu web cong 8000.
# systemd goi file nay (app.service). Chay tay de thu:  ./app/chay_xe.sh   roi mo http://<ip Pi>:8000
set -e
cd "$(dirname "$0")/.."   # thu muc MAIN

exec .venv/bin/python -u -m app.app --cong 8000 --nhat-ky data/nhat_ky --anh data/anh --ban-do data/ban_do "$@"