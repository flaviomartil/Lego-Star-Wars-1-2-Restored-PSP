"""Podrace, Gunship Cavalry, Battle over Coruscant: one entry in the Diner's chapter menu (LSW1 has no free play there); another chapter: two.
usage: story_only.py DOOR ONLY(1/0) [start]"""
import os, sys, struct, time
import emuclock as time   # game-time waits (see emuclock.py)
DOOR, ONE = sys.argv[1], sys.argv[2] == '1'; START = 'start' in sys.argv; sys.argv = sys.argv[:1]
src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'diner_info.py'), encoding='utf-8').read(); exec(src[:src.index("try:\n    print('save loaded'")])
bad = []; cur = lambda: f.read_u32(0x25e1d4)
def need(n, ok, *m):
    print('  %-40s %s' % (n, 'OK' if ok else 'WRONG'), *m, flush=True); bad.extend([] if ok else [n])
try:
    print('cursor at', hex(0x262868 - 0x4694)); CUR = 0x262868 - 0x4694; cur = lambda: f.read_u32(CUR)
    for l in [32, 33, 34, 35, 36, 50, 37, 38, 39, 40, 51, 41, 42, 43, 44, 45, 52]: f.write(REC(l), bytes([1, 1, 1, 0, 0, 7]))
    enter(); P = door(DOOR); x = sum(p[0] for p in P[:4]) / 4; z = sum(p[2] for p in P[:4]) / 4; xs = [p[0] for p in P[:4]]; zs = [p[2] for p in P[:4]]; ax = max(xs) - min(xs) > max(zs) - min(zs)
    for sg in (-1, 1):
        for d in ((0, 1), (0, -1), (1, 0), (-1, 0)):
            f.teleport(x + (0 if ax else .45 * sg), P[0][1] + .05, z + (.45 * sg if ax else 0), hold=.3); f.wait_frames(50); f.walk(*d, 70); f.wait_frames(60)
            if f.menu_depth(): break
        if f.menu_depth(): break
    need('menu open', f.menu_depth() == 1, 'cursor', cur()); seen = [cur()]
    for b in ('down', 'down', 'up', 'down'): f.press(b); f.wait_frames(20); seen.append(cur())
    need('one entry' if ONE else 'two entries', set(seen) == ({0} if ONE else {0, 1}), seen); shot('so_' + DOOR)
    if START:
        f.press('up'); f.wait_frames(20); f.press('cross'); t = time.time()
        while time.time() - t < 100 and not (lt.area(f) not in (59, -1) and f.read_u32(lt.NEXT_LEVEL) == 0xffffffff and f.player() > 0x08800000): time.sleep(.5)
        time.sleep(4); need('story starts', lt.area(f) not in (59, -1), 'area', lt.area(f), 'free play', f.read_u32(0x25c330), 'grid state', f.read_u32(0x25d788))
    print('RESULT', 'PASS' if not bad else 'FAIL %s' % bad)
except Exception as e: print('EXC', repr(e)[:300])
finally: __import__('killmine').killmine()
