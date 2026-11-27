#!/bin/sh
# Chay vision tren xe: camera that (../config/camera.ini), gui ket qua UDP cong 5601.
# systemd goi file nay (vision.service). Chay tay de thu:  ./chay_xe.sh   (them -http 8080 de xem hinh)
# Moi tham so them vao sau se duoc chuyen cho chuong trinh, vd.  ./chay_xe.sh -v
set -e
cd "$(dirname "$0")"

MODEL=../npu-yolo26/yolo26_demo_linux_a733/model/yolo26s_6_pcq_a733_lb300.nb
CONG_VISION=5601   # phai khop "cong" trong hop_dong.py

[ -x build/yolo26_video ] || { echo "Chua bien dich: chay 'make' trong $(pwd)" >&2; exit 1; }

# stdbuf -oL: in log tung dong ngay (journalctl thay lien), khong doi day bo dem
ANH=../data/anh    # anh chup luc len muc >= 2 (app hien len the "khoanh khac nguy hiem"); data/ khong len git

exec stdbuf -oL ./build/yolo26_video -nb "$MODEL" \
    -c ../config/params.ini -c ../config/camera.ini \
    -pub "$CONG_VISION" -anh "$ANH" "$@"
