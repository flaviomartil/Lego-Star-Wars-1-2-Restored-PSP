"""Load every LSW1 area once: loads, model table healthy, all requested samples loaded, placed pickups = source file, frame rate."""
import os, sys, time, struct, json, glob
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'tools'))
import check_level_end as C
sys.path.insert(0, os.path.join(C.ROOT, 'LSW1-PSP', 'tools')); import cnsfile
lt = C.lt; fast = lt.fast; TPF = fast.TICKS_PER_FRAME
U = lambda a: f.read_u32(a); F = lambda a: struct.unpack('<f', f.read(a, 4))[0]
OUT = sys.argv[1]; done = {}
if os.path.exists(OUT): done = json.load(open(OUT))
want = {}
for p in glob.glob(os.path.join(C.ROOT, 'LSW1-PSP/work/lsw1/levels/**/*.cns'), recursive=True):
    if os.sep + 'jim' + os.sep not in p: want[os.path.basename(p)[:-4].lower()] = cnsfile.convert(open(p, 'rb').read())[1]
jobs = [(v['id'], k) for k, v in C.AREA.items() if v['id'] >= 197 and 'status' not in k.lower()]; jobs.sort()
if os.environ.get('ONLY'): lo_, hi_ = map(int, os.environ['ONLY'].split('-')); jobs = [j for j in jobs if lo_ <= j[0] <= hi_]
f = None

def ok_all(r):
    ok = r.get('loaded') and not r.get('bad') and r.get('miss') == 0 and r.get('pick') == r.get('want', 0) and r.get('pool', 1) > 0
    if 'fps' in r and r['fps'] is not None: ok = ok and r['fps'] > 50
    return ok

def fps_check():
    # frame rate is only meaningful at normal speed in a windowed run
    if fast.MAC and not os.environ.get('PPSSPP_WINDOW'): return None
    if getattr(f, 'fast_on', False) or getattr(f, 'fast_ok', False): return None
    n0 = U(0x25b104); t = time.time(); time.sleep(2); return round((U(0x25b104) - n0) / max(0.001, time.time() - t))

for aid, name in jobs:
    if str(aid) in done: continue
    r = dict(name=name, want=want.get(name.lower(), want.get(name.lower()[2:], 0) if name.lower().startswith('l1') else 0))
    try:
        if f is None: f = C.start()
        t0 = f.ticks()
        while f.ticks() - t0 < 60 * TPF and not (U(lt.NEXT_LEVEL) == 0xffffffff and abs(F(0x25cf80) + 0.1) < 1e-3): f.wait_frames(24)
        f.write_u32(lt.NEXT_LEVEL, aid); t0 = f.ticks(); r['loaded'] = False
        while f.ticks() - t0 < 100 * TPF:
            if lt.area(f) == aid and U(lt.NEXT_LEVEL) == 0xffffffff: r['loaded'] = True; break
            if lt.area(f) == aid and U(lt.NEXT_LEVEL) != 0xffffffff and f.ticks() - t0 > 10 * TPF: f.press('start', wait=False)   # story crawl / intro waits for START
            if lt.area(f) not in (0, 0xffffffff, aid) and U(lt.NEXT_LEVEL) == 0xffffffff and f.ticks() - t0 > 12 * TPF: r['went'] = lt.area(f); break
            f.wait_frames(24)
        r['secs'] = round((f.ticks() - t0) / TPF, 1); f.wait_frames(300)
        T = U(0x25bec8); lo, hi, tab = U(T + 0xc), U(T + 0x10), U(T + 0x18); base, cur, end = U(0x25c0a0), U(0x25c0a4), U(0x25c0a8); bad = 0
        raw = f.read(tab + lo * 0x54, (hi - lo) * 0x54) if hi > lo else b''
        for i in range(hi - lo):
            m = struct.unpack_from('<I', raw, i * 0x54 + 4)[0]
            if m and not (base <= m < cur and (U(m + 0x10) & 3) == 1): bad += 1
        a = U(lt.CUR_AREA); n = sum(struct.unpack('<10i', f.read(a + 0x1100, 40))); r.update(models=hi - lo, bad=bad, pool=end - cur, pick=n, off=U(a + 0x10cc), mem=U(a + 0x108) - U(a + 0x104))
        mask = f.read(0x2c12bc, 0x76); h = struct.unpack('<930h', f.read(U(0x25d3a4), 1860)); on = [i for i in range(930) if mask[i >> 3] >> (i & 7) & 1]
        r.update(sfx=len(on), miss=sum(1 for i in on if h[i] == -1)); r['fps'] = fps_check(); r['now'] = lt.area(f)
    except Exception as e: r['exc'] = (type(e).__name__ + ' ' + str(e))[:120]; f = None; __import__('killmine').killmine()
    done[str(aid)] = r; json.dump(done, open(OUT, 'w')); print('[%s]' % time.strftime('%H:%M:%S'), aid, 'ok ' if ok_all(r) else 'CHECK', r, flush=True)
bad = [(k, v['name']) for k, v in done.items() if not ok_all(v)]
print('SUMMARY', ' '.join(('%s:%s' % (v['name'], 'PASS' if ok_all(v) else 'CHECK')) for k, v in sorted(done.items(), key=lambda x: int(x[0]))), flush=True)
print('RESULT', 'PASS' if not bad else ('FAIL ' + str(bad)), flush=True)
print('DONE', len(done), 'to check', bad, flush=True); __import__('killmine').killmine()
