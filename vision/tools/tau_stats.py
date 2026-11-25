"""Kiem tra thoi gian toi va cham tau tu log chay voi -v (chi dung thu vien chuan).

Cach dung:  python3 tools/tau_stats.py run.log [do_dai_toi_thieu_s]

Y tuong: neu xe tien lai voi toc do gan khong doi thi tau giam khoang 1 giay moi giay, tuc do doc cua
tau theo thoi gian ~ -1. Voi moi xe co doan tau lien tuc dai tu 'do_dai_toi_thieu_s' (mac dinh 1,5 s),
in do doc hoi quy tuyen tinh cua tau theo thoi gian. Day la phep thu tho: xe doi toc do thi do doc
khac -1 ma khong co nghia la sai.
"""
import re
import sys

PAT_FRAME = re.compile(r'^khung (\d+) \(([\d.]+) s\)')
PAT_TRACK = re.compile(r'#(\d+) (\w+) (\d+)% \[(-?\d+),(-?\d+),(-?\d+),(-?\d+)\](?: tau=([\d.]+))?')
GAP_S = 0.2  # tach doan khi thieu tau qua lau


def slope(pts):
    n = len(pts)
    mt = sum(p[0] for p in pts) / n
    my = sum(p[1] for p in pts) / n
    sxx = sum((p[0] - mt) ** 2 for p in pts)
    return sum((p[0] - mt) * (p[1] - my) for p in pts) / sxx if sxx > 0 else 0.0


def main(path, min_len):
    per = {}
    n_obs = n_tau = 0
    for line in open(path, encoding='utf-8', errors='replace'):
        m = PAT_FRAME.match(line)
        if not m:
            continue
        t = float(m.group(2))
        for g in PAT_TRACK.finditer(line):
            n_obs += 1
            if g.group(8) is not None:
                n_tau += 1
                per.setdefault(int(g.group(1)), []).append((t, float(g.group(8)), int(g.group(7)) - int(g.group(5))))

    print(f'Luot xe: {n_obs} | co tau: {n_tau} ({100 * n_tau / max(n_obs, 1):.0f}%) | so xe tung co tau: {len(per)}')
    rows = []
    for tid, pts in sorted(per.items()):
        seg = [pts[0]]
        segs = []
        for p in pts[1:]:
            if p[0] - seg[-1][0] > GAP_S:
                segs.append(seg)
                seg = []
            seg.append(p)
        segs.append(seg)
        for s in segs:
            if len(s) >= 5 and s[-1][0] - s[0][0] >= min_len:
                rows.append((tid, s[0][0], s[-1][0], s[0][1], s[-1][1], slope([(p[0], p[1]) for p in s]),
                             s[0][2], s[-1][2]))
    print(f'Doan tau lien tuc dai >= {min_len} s: {len(rows)}')
    print('  xe   tu(s)   den(s)  tau dau -> cuoi  do doc  khung cao dau -> cuoi')
    for r in rows:
        print(f'  #{r[0]:<4}{r[1]:7.2f} {r[2]:7.2f}   {r[3]:5.1f} -> {r[4]:5.1f}   {r[5]:6.2f}   {r[6]} -> {r[7]} px')
    if rows:
        sl = sorted(r[5] for r in rows)
        near = [r for r in rows if -1.5 <= r[5] <= -0.5]
        print(f'Do doc trung vi {sl[len(sl) // 2]:.2f} (ly tuong -1) | trong khoang [-1,5; -0,5]: {len(near)}/{len(rows)}')


if __name__ == '__main__':
    main(sys.argv[1], float(sys.argv[2]) if len(sys.argv) > 2 else 1.5)
