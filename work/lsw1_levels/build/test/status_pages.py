"""Status screen pages of LSW1 chapters (lsw1_diner_info.c lsw1_pages_post): warp into a chapter, set the save records, warp to its status area.
args: scenario names; env SHOTDIR, LIST=1 (print level areas)"""
import os, sys, time, struct
import emuclock as time   # game-time waits (see emuclock.py)
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, '..', '..', 'tools')); sys.path.insert(0, HERE)
import clean_save, check_level_end as C, wincap
lt = C.lt; D = os.environ.get('SHOTDIR', '.')
if os.environ.get('LIST'): print([(v['id'], k) for k, v in C.AREA.items() if 'status' in k or k.endswith('_a')]); raise SystemExit
S = {l.split()[1]: int(l.split()[0], 16) for l in open(os.path.join(C.ROOT, 'work', 'inject', 'out_lsw1', 'blob_symbols.txt')) if len(l.split()) == 2}
REC = lambda l: S['lsw1_save_levels'] + 12 * (l - 32) if l >= 32 else 0x36ea20 + 12 * l
CH = [32, 33, 34, 35, 36, 50, 37, 38, 39, 40, 51, 41, 42, 43, 44, 45, 52]
def setrec(f, l, story, tj, kits=0): f.write(REC(l), bytes([1, story, tj, tj, 0, kits]))
# name: (area, status area, level, {levels with story}, {levels with TJ}, TJ in this run, pages wanted at the start)
SC = {
 'first':  ('negotiations_a', 'negotiations_status', 32, [], [], 0, [7]),
 'episode': ('gungan_a', 'gungan_status', 33, [32, 34, 35, 36, 50], [], 0, [8]),
 'bonus':  ('negotiations_a', 'negotiations_status', 32, CH, [l for l in CH if l != 32], 1, [1, 8]),
 'plain':  ('negotiations_a', 'negotiations_status', 32, CH, [], 0, []),
}
R = {}
for name in sys.argv[1:] or list(SC):
    A, ST, lvl, st, tj, now, want = SC[name]; f = C.start()
    f.write_u32(lt.NEXT_LEVEL, C.AREA[A]['id']); ok = lt.wait_area(f, C.AREA[A]['id'], 150, presses_max=0); t0 = time.time()
    while time.time() - t0 < 60 and f.read_u32(lt.NEXT_LEVEL) != 0xffffffff: time.sleep(.5)
    f.wait_frames(120)
    for l in CH: setrec(f, l, l in st, l in tj)
    bricks = f.read(0x36ec52, 1)[0]
    if now: f.write_u32(0x25e0e8, 1)
    f.write_u32(lt.NEXT_LEVEL, C.AREA[ST]['id']); t0 = time.time(); seen = []
    while time.time() - t0 < 60 and lt.area(f) != C.AREA[ST]['id']: time.sleep(.2)
    t0 = time.time(); lst = None; k = 0; txt = []
    while time.time() - t0 < 45:
        n = f.read(0x253b29, 1)[0]; i = f.read(0x253b2a, 1)[0]; p = list(f.read(0x253b44, 24)); cur = p[i] if i < 24 else None
        if n and lst is None: lst = p[:n]; print(name, 'pages', lst, 'args', list(f.read(0x253b64, n)), 'lvl', f.read(0x253b84, 1)[0], flush=True)
        if cur is not None and (not seen or seen[-1] != cur): seen.append(cur); t1 = time.time()
        if cur in (1, 7, 8) and time.time() - t1 > 1.2 and k != (i, cur): wincap.grab(os.path.join(D, 'st_%s_%d.png' % (name, cur)), 0.6); k = (i, cur)
        if cur == 9: break
        time.sleep(.25)
    R[name] = bool(lst) and lst[:len(want)] == want and 16 not in lst and 22 not in lst and f.read(0x36ec52, 1)[0] == bricks and seen[-1] == 9
    print(name, 'seen', seen, 'PASS' if R[name] else 'FAIL', flush=True)
__import__('killmine').killmine(); print('RESULT', 'PASS' if all(R.values()) else 'FAIL', R)
