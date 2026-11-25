"""Danh gia nhanh bo theo doi tu log chay voi -v (chi dung thu vien chuan).

Cach dung:  python3 tools/track_stats.py run.log

In ra: so ID, so ID co ve la manh noi tiep cua mot xe vua mat dau (ID moi xuat hien
gan cho ID cu bien mat, trong vong 1,5 s), va dac diem cac ID song duoi 1 s.
Day la uoc luong tho, khong thay duoc viec xem bang mat.
"""
import re
import sys

PAT_FRAME = re.compile(r'khung (\d+) \(([\d.]+) s\)')
# Khung cao tu muc nay tro len coi la xe o gan (trong pham vi canh bao) - uoc luong cho video 1080p
NEAR_PX = 100
PAT_TRACK = re.compile(r'#(\d+) (\w+) (\d+)% \[(-?\d+),(-?\d+),(-?\d+),(-?\d+)\]')


def iou(a, b):
    ix = max(0, min(a[2], b[2]) - max(a[0], b[0]))
    iy = max(0, min(a[3], b[3]) - max(a[1], b[1]))
    inter = ix * iy
    union = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter
    return inter / union if union > 0 else 0.0


def main(path):
    first, last = {}, {}
    with open(path, encoding='utf-8', errors='replace') as f:
        for line in f:
            m = PAT_FRAME.match(line)
            if not m:
                continue
            t = float(m.group(2))
            for g in PAT_TRACK.finditer(line):
                tid = int(g.group(1))
                box = tuple(int(v) for v in g.groups()[3:])
                first.setdefault(tid, (t, box))
                last[tid] = (t, box)

    ids = sorted(first)
    if not ids:
        print('Khong co xe nao trong log (nho chay voi -v)')
        return
    frags = []
    for j in ids:
        tj, bj = first[j]
        for i in ids:
            if i == j:
                continue
            ti, bi = last[i]
            if 0 < tj - ti <= 1.5 and iou(bi, bj) > 0.1:
                frags.append((i, j, round(tj - ti, 2), bi[3] - bi[1]))
                break

    life = sorted(last[i][0] - first[i][0] for i in ids)
    short = [i for i in ids if last[i][0] - first[i][0] < 1.0]
    heights = sorted(first[i][1][3] - first[i][1][1] for i in short)
    print(f'So ID: {len(ids)} | thoi gian song trung vi {life[len(life) // 2]:.1f} s, dai nhat {life[-1]:.1f} s')
    print(f'ID co ve la manh noi tiep (cach <= 1,5 s, IoU > 0,1): {len(frags)} ({100 * len(frags) / len(ids):.0f}%)')
    near = [x for x in frags if x[3] >= NEAR_PX]
    print(f'   trong do xe gan (khung cao >= {NEAR_PX} px): {len(near)}')
    for i, j, gap, h in frags[:12]:
        print(f'   #{i} -> #{j} sau {gap} s, khung cao {h} px')
    n_near = sum(1 for i in ids if max(first[i][1][3] - first[i][1][1], last[i][1][3] - last[i][1][1]) >= NEAR_PX)
    print(f'So ID tung co khung cao >= {NEAR_PX} px: {n_near}')
    if short:
        print(f'ID song duoi 1 s: {len(short)} | chieu cao khung trung vi {heights[len(heights) // 2]} px')


if __name__ == '__main__':
    main(sys.argv[1])
