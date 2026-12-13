"""Yoda's hover: jump -> hover state, height, the actions LSW1 uses and whether their animations are loaded; jump again ends it.
usage: yoda_hover.py AREA..   (an LSW2 area: must stay an ordinary jump)"""
import os, sys, struct, time
import emuclock as time   # game-time waits (see emuclock.py)
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, '..', '..', 'tools')); sys.path.insert(0, HERE)
import check_level_end as C
lt = C.lt; f = C.start()
B = 0x08804000
HOVER = dict(up=0x4a, down=0x4b, land=0x4c, fly=0x25, idle=0xf, force=0x7c)
ok = lambda p: 0x08800000 < p < 0x0c000000
s16 = lambda a: struct.unpack('<h', f.read(a, 2))[0]
txt = lambda a: f.read(a, 24).split(bytes(1))[0].decode('latin1') if ok(a) else hex(a)
def ch(c):      # one read of +0x4a..+0xd7d per sample: the fields of one moment, and one debugger round trip (a frame on PPSSPP 2.x)
    b = f.read(c + 0x4a, 0xd7e - 0x4a); g = lambda o, fmt: struct.unpack_from(fmt, b, o - 0x4a)[0]
    return dict(st=g(0xd7d, '<b'), hov=g(0xd69, '<B'), act=g(0x4e, '<h'), cur=g(0x4c, '<h'), play=g(0x4a, '<h'), y=round(g(0x70, '<f'), 3), ground=g(0x291, '<B'))
# PPSSPP 2.x runs the game on between debugger requests, so at full speed the host's time between two samples (more under
# load) let the 1-2 frame landing action slip between them. There the samples are taken with the game held: each read
# while it stands, then exactly the frames wait_frames(3) waits (cpu.runUntilTime). 1.20.4: as before, the game runs on.
EXACT = 'us' in f.call('cpu.status')
def hold_game(on):
    # 2.0 drops a cpu.stepping that arrives while the core is between frames or in the GPU (Core_Break only stops it in the
    # CPU-running state, with no answer either way), so the request is repeated until cpu.status says it stands
    if not EXACT: return
    f.pausing = on      # the stop is expected (fast.py's crash checks)
    end = time.wall.time() + 10; again = 0
    while bool(f.call('cpu.status').get('stepping')) != on:
        if time.wall.time() > end: raise RuntimeError('the CPU did not ' + ('stop' if on else 'run on'))
        if time.wall.time() >= again: f._send('cpu.stepping' if on else 'cpu.resume', {}); again = time.wall.time() + 0.05
        time.wall.sleep(0.005)
    f._last_tick = None
def frames(n):
    if not EXACT: return f.wait_frames(n)
    st = f.call('cpu.status'); target = f.call('cpu.runUntilTime', relativeUs=n * lt.fast.TICKS_PER_FRAME / st['clockHz'] * 1e6)['targetUs']
    end = time.wall.time() + 30
    while not ((st := f.call('cpu.status')).get('stepping') and st['us'] >= target):
        if not f.alive() or f.crashed or time.wall.time() > end: raise RuntimeError('frames(%d): no stop at %d us (%s)' % (n, target, f.crashed))
def tap(b):     # a 6-frame press, not waited for (2.x answers it when released, i.e. only once the held game runs on)
    if EXACT: f._send('input.buttons.press', dict(button=b, duration=6))
    else: f.press(b, wait=False)
def trace(c, n):
    out = []
    for _ in range(n):
        v = ch(c)
        if not out or any(out[-1][k] != v[k] for k in ('st', 'hov', 'act', 'play')): out.append(v)
        frames(3)
    return out
verdicts = []
try:
    for a in [int(x) for x in sys.argv[1:]]:
        f.write_u32(lt.NEXT_LEVEL, a); t0 = time.time()
        while time.time() - t0 < 60 and not (lt.area(f) == a and f.read_u32(lt.NEXT_LEVEL) == 0xffffffff): time.sleep(.4)
        time.sleep(8); ids = []
        for i in range(8):
            c = f.read_u32(B + 0x2498dc + 4 * i)
            if c: ids.append((i, s16(c + 0xf22), s16(c + 0xf64), struct.unpack('<b', f.read(c + 0x290, 1))[0], c))
        print('AREA', a, 'now', lt.area(f), [x[:4] for x in ids])
        y = [x for x in ids if x[2] == 5]
        if not y: print('  no Yoda'); verdicts.append(False); continue
        c = y[0][4]; d = f.read_u32(f.read_u32(B + 0x25bec8) + 0x20) + y[0][1] * 0x48
        L = f.read_u32(d + 0x10); es = []; k = 0
        while ok(L) and k < 120:
            q = f.read_u32(L + k * 0x44)
            if not q: break
            es.append((txt(q), hex(s16(L + k * 0x44 + 4) & 0xffff))); k += 1
        print('  def', [hex(x) for x in struct.unpack('<18I', f.read(d, 0x48))], txt(f.read_u32(d)))
        print('  list', len(es), es[-12:])
        an = f.read_u32(c + 0x60); tb = struct.unpack('<160I', f.read(f.read_u32(an + 0xc), 640))
        print('  hover animations loaded', {n: ok(tb[k]) for n, k in HOVER.items()})
        if y[0][3] != 0: print('  not player 1'); verdicts.append(False); continue
        hold_game(True)
        print('  before', ch(c)); tap('cross'); j = trace(c, 40); print('  jump  ', j)
        f.stick(0, 1); print('  stick ', trace(c, 15)); f.stick(0, 0)
        tap('cross'); g = trace(c, 40); print('  again ', g)
        hold_game(False)
        # PASS: jump -> hovering (+0xd69 = 1), jump again -> hover-out 0x4b, down to land 0x4c (the blend that crashed before
        # lsw1_moves.c lsw1_anim_mix) and back to an ordinary action, emulator still answering
        ok_ = any(v['hov'] == 1 for v in j) and any(v['act'] == 0x4b for v in g) and any(v['act'] == 0x4c for v in g) and g[-1]['hov'] == 0
        print('  area', a, 'PASS' if ok_ else 'FAIL', flush=True); verdicts.append(ok_)
    print('RESULT', 'PASS' if verdicts and all(verdicts) else 'FAIL', flush=True)   # one verdict for all areas (no Yoda = FAIL)
finally: __import__('killmine').killmine()
