"""Models on the status screen (lsw1_statuskits.c). args: scenario[:TJ before[:TJ now[:kits]]], env SHOTDIR, AREA/ST/LVL"""
import os, sys, time, struct
import emuclock as time   # game-time waits (see emuclock.py)
src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'status_pages.py'), encoding='utf-8').read()
exec(src[:src.index("# name: (area")])
RES = 0x253a90; A, ST, lvl = os.environ.get('AREA', 'negotiations_a'), os.environ.get('ST', 'negotiations_status'), int(os.environ.get('LVL', 32)); R = {}
for spec in sys.argv[1:] or ['a:3:1:7']:
    nm, b, now, kits = (spec.split(':') + ['3', '1', '7'])[:4]; b, now, kits = int(b), int(now), int(kits); f = C.start()
    try:
        f.write_u32(lt.NEXT_LEVEL, C.AREA[A]['id']); lt.wait_area(f, C.AREA[A]['id'], 150, presses_max=0); t0 = time.time()
        while time.time() - t0 < 60 and f.read_u32(lt.NEXT_LEVEL) != 0xffffffff: time.sleep(.5)
        f.wait_frames(120)
        oth = [l for l in CH if l != lvl]
        for i, l in enumerate(oth): setrec(f, l, 1, 1 if i < b else 0, 10)
        setrec(f, lvl, 1, 0, kits)
        if now: f.write_u32(0x25e0e8, 1)
        if os.environ.get('STUDS'): f.write_u32(f.read_u32(f.player() + 0x744), int(os.environ['STUDS']))
        f.write_u32(lt.NEXT_LEVEL, C.AREA[ST]['id']); t0 = time.time()
        while time.time() - t0 < 60 and lt.area(f) != C.AREA[ST]['id']: time.sleep(.2)
        a = f.read_u32(lt.CUR_AREA); t0 = time.time(); seen = []; last = None; info = 0
        while time.time() - t0 < 60:
            n, i, sub = f.read(RES + 0x99, 3); p = list(f.read(RES + 0xb4, 24)); cur = p[i] if i < 24 else None
            if n and not info and time.time() - t0 > 1.5:
                info = 1; print(nm, 'pages', p[:n], 'kit scene', hex(f.read_u32(a + 0x158)), 'pieces', f.read(a + 0x160, 1)[0], 'superkit', hex(f.read_u32(S['sk.0'])), f.read_u32(S['sk.2']), 'room', f.read_u32(a + 0x108) - f.read_u32(a + 0x104), 'before/after', f.read_u32(S['sk_before']), f.read_u32(S['sk_after']), flush=True)
            if not n: time.sleep(.2); continue
            k = (cur, sub); t = f.read_f32(RES + 0x34)
            if k != last: seen.append((round(time.time() - t0, 1),) + k + (f.read_u32(S['sk_on']),)); last = k; shot = 0
            if not shot and t > (0.1 if k in ((1, 5),) else 0.6): wincap.grab(os.path.join(D, 'k_%s_%s_%d.png' % (nm, cur, sub)), 0.6); shot = 1
            if cur == 9 and shot: break
            time.sleep(.08)
        print(nm, 'steps', seen); R[nm] = bool(seen) and seen[-1][1] == 9
    except Exception as e: print('EXC', repr(e)[:200]); R[nm] = False
    __import__('killmine').killmine()
print('RESULT', R)
