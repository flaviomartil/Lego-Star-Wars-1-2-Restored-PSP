"""Minikit models in the car park, superkit and viewer (lsw1_diner_kits.c). env SHOTDIR, N=pieces, TJ=number of True Jedi chapters, argv = doors (1_01 ...)"""
import os, sys, time, struct
import emuclock as time   # game-time waits (see emuclock.py)
src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'diner_info.py'), encoding='utf-8').read()
a = src.index('REC = lambda'); exec(src[:a])
REC = lambda l: S['lsw1_save_levels'] + 12 * (l - 32) if l >= 32 else 0x36ea20 + 12 * l
LV = [32, 33, 34, 35, 36, 50, 37, 38, 39, 40, 51, 41, 42, 43, 44, 45, 52]; N = int(os.environ.get('N', 7)); TJ = int(os.environ.get('TJ', 17)); K = S['kit']; KS = 124; READY = S['kits_ready']
v3 = lambda p: tuple(round(x, 2) for x in struct.unpack('<3f', f.read(p, 12)))
def objs():
    sc = f.read_u32(f.read_u32(lt.CUR_AREA) + 0x144); ds = f.read_u32(sc + 0x1b8); n = f.read_u32(ds + 0x6c); t = f.read_u32(ds + 0x70); o = {}
    for i in range(n):
        e = t + i * 0xd0; o[s(f.read_u32(e + 0xb4), 40).lower()] = (e, (f.read_u32(e + 0xb8) >> 1) & 1)
    return o
def CAM():
    c = 0x36ed00
    return dict(mode=f.read(c + 0x22c, 1)[0], pos=v3(c + 0x11c), want=v3(c + 0x140), at=v3(c + 0x128), t=(f.read_f32(c + 0x1bc), f.read_f32(c + 0x1c0)), player=v3(f.player() + 0x6c))
try:
    for i, l in enumerate(LV): f.write(REC(l), bytes([1, 1, 1 if i < TJ else 0, 0, 0, N]))
    enter(); OB = {k.lower(): v for k, v in obs().items()}; O = objs(); bad = 0
    for i in range(18):
        k = K + i * KS; first, pcs, n = f.read(k + 120, 3); hs = [f.read_u32(S['piece'] + 12 * (first + p) + 8) for p in range(pcs)]
        print(i, 'shadow', f.read_u32(k + 8) != 0, 'pos', v3(k + 12), 'pieces', n, '/', pcs, 'found', sum(h != 0 for h in hs), 'cam', hex(f.read_u32(S['cam'] + 4 * i)), 'ctl', f.read_u32(S['ctl'] + 4 * i) != 0)
        bad += any(h == 0 for h in hs) or f.read_u32(k + 8) == 0 or f.read_u32(S['cam'] + 4 * i) == 0 or f.read_u32(S['ctl'] + 4 * i) == 0
    R['found'] = not bad; print('visible mini objects', [k for k, v in O.items() if k.startswith('mini_') and v[1] and not k.endswith('shadow')][:20], 'shadows', sum(v[1] for k, v in O.items() if k.endswith('_shadow') and k.startswith('mini')))
    if 'fps' in os.environ: pass
    if os.environ.get('SPEED'):
        f.teleport(199, .05, -3.6, hold=.3); f.wait_frames(60); shot('speed')
        for on in (1, 0, 1, 0):
            f.write_u32(S['ready_k'] if 'ready_k' in S else READY, on); f.wait_frames(20); t0 = time.time(); f.wait_frames(240); print('models', on, 'fps', round(240 / (time.time() - t0), 1), flush=True)
        f.write_u32(READY, 1)
    if os.environ.get('LOOK'):
        for n, i in enumerate((0, 6, 11, 17)):
            p = v3(K + i * KS + 12); f.teleport(p[0], p[1] + .05, p[2] + (1.2 if i != 17 else -1.5), hold=.3); f.wait_frames(80); shot('kit_%d' % i)
            t0 = time.time(); c0 = f.read_u32(0x36ecb8) if 0 else 0
    for d in sys.argv[1:] or ['1_01', '4_01']:
        while f.menu_depth() > 0: f.press('circle'); f.wait_frames(20); f.teleport(195.4, .05, -6.6, hold=.3); f.wait_frames(40)
        o = OB['control_e' + d]; e = O.get('control_e_%s' % d) or O.get('control_e' + d) or next((v for k, v in O.items() if k.startswith('control') and d.replace('_0', '_') in k), None)
        print(d, 'obs', hex(o), hex(f.read(o + 0x8b, 1)[0]), [k for k in O if k.startswith('control')][:4]); p = v3(e[0] + 0x70); f.teleport(p[0], p[1] + .05, p[2], hold=.3)
        seen = []; t0 = time.time(); shots = 0
        while time.time() - t0 < 9:
            st = (f.read_u32(o + 0x24), f.read_u32(S['cur']), f.menu_depth(), f.read_u32(0x25df80))
            if not seen or seen[-1][1:] != st: seen.append((round(time.time() - t0, 1),) + st)
            if shots == 0 and time.time() - t0 > 1.4: shot('panel_' + d); shots = 1
            if shots == 1 and st[2] > 0 and time.time() - t0 > 5: shot('view_' + d); shots = 2; print('row0', hex(f.read_u32(0x252440)), 'view', f.read_u32(0x25df80), 'screen', CAM());  f.press('circle'); f.wait_frames(10); f.press('triangle')
            time.sleep(.2)
        print(d, p, seen, flush=True)
    print('RESULT', R)
except Exception as e: print('EXC', repr(e)[:300])
finally: __import__('killmine').killmine()
