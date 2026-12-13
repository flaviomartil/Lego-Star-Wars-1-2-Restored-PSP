"""Diner door information (lsw1_diner_info.c): locks on a new game, episode title, chapter name / number / kits / meter. env SHOTDIR"""
import os, sys, time
import emuclock as time   # game-time waits (see emuclock.py)
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, '..', '..', 'tools')); sys.path.insert(0, HERE)
import clean_save, check_level_end as C, wincap
lt = C.lt; D = os.environ.get('SHOTDIR', '.'); f = C.start(); R = {}
S = {l.split()[1]: int(l.split()[0], 16) for l in open(os.path.join(C.ROOT, 'work', 'inject', 'out_lsw1', 'blob_symbols.txt')) if len(l.split()) == 2}
shot = lambda n: wincap.grab(os.path.join(D, n + '.png'), 0.6)
def s(a, n=32): return f.read(a, n).split(b'\0')[0].decode('latin-1')
def enter():
    f.press('start'); f.wait_frames(50)
    for _ in range(min(f.read_u32(S['lsw1_pd_index']), 9)): f.press('down'); f.wait_frames(15)
    f.press('cross'); t0 = time.time()
    while time.time() - t0 < 90 and not (lt.area(f) == 59 and f.read_u32(lt.NEXT_LEVEL) == 0xffffffff and f.player() > 0x08800000): time.sleep(.5)
    time.sleep(3)
def obs():
    a = f.read_u32(lt.CUR_AREA); n = f.read_u32(a + 0x1cc); l = f.read_u32(a + 0x250); o = {}
    for i in range(n):
        p = f.read_u32(l + 4 * i); o.setdefault(s(p), p)
    return o
def door(name):
    ar = f.read_u32(lt.CUR_AREA); base = f.read_u32(ar + 0x1c0)
    for i in range(f.read_u32(ar + 0x1c4)):
        r = base + i * 0xa0
        if s(r).lower() == name.lower():
            q = f.read_u32(f.read_u32(r + 0x60) + 8); return [tuple(round(f.read_f32(q + 12 * k + o), 2) for o in (0, 4, 8)) for k in range(8)]
    return None
def stand(name, tag, dist=(0.45, -0.45, 0.8, -0.8)):
    """stand in front of the door of a spline until its obstacle opens"""
    P = door(name); o = OB[name[8:] if len(name) > 10 else 'ep' + name[-1]]
    cx, cz = sum(p[0] for p in P[:4]) / 4, sum(p[2] for p in P[:4]) / 4; best = None
    xs = [p[0] for p in P[:4]]; zs = [p[2] for p in P[:4]]
    for d in dist:
        x, z = (cx, cz + d) if max(xs) - min(xs) > max(zs) - min(zs) else (cx + d, cz)
        f.teleport(x, P[0][1] + 0.05, z, hold=0.3); f.wait_frames(50)
        if f.read_u32(o + 0x24) not in (0, 3): best = d; break
    f.wait_frames(30); st = dict(obs=f.read_u32(o + 0x24), fl=hex(f.read(o + 0x8b, 1)[0]), ep=(f.read_u32(S['ep_cur']), round(f.read_f32(S['ep_a']), 2)), ch=(f.read_u32(S['ch_cur']), round(f.read_f32(S['ch_a']), 2)), at=best, P=P[:2])
    print(tag, st, flush=True); shot(tag); return st
REC = lambda l: S['lsw1_save_levels'] + 12 * (l - 32) if l >= 32 else 0x36ea20 + 12 * l
try:
    print('save loaded', f.read_u32(S['lsw1_save_loaded']), 'records as loaded', [f.read(REC(l), 6).hex() for l in (32, 33, 37, 42)])
    if not os.environ.get('FULL'):          # a new game's state (lsw1_save_defaults): the test save may hold progress from other tests
        for l in range(32, 32 + 21): f.write(REC(l), bytes(8))
        f.write(REC(32), b'\x01')
    if os.environ.get('FULL'):
        for l in [32, 33, 34, 35, 36, 50, 37, 38, 39, 40, 51, 41, 42, 43, 44, 45, 52]: f.write(REC(l), bytes([1, 1, 1, 0, 0, 7]))
    if os.environ.get('UNL'):
        for k in range(8): f.write_u32(S['lsw1_save_unl'] + 4 * k, 0xffffffff)
    enter(); OB = obs(); fl = {k: hex(f.read(v + 0x8b, 1)[0]) for k, v in OB.items() if k[:2] in ('ep', 'E1', 'E2', 'E3', 'E4')}; print(fl)
    R['locks'] = fl['ep1'] == '0x40' and fl['ep2'] == fl['ep3'] == '0x42'
    lv = S['lsw1_save_levels']; print('recs', [f.read(lv + 12 * i, 12).hex() for i in range(20)])
    ar = f.read_u32(lt.CUR_AREA); ([s(f.read_u32(ar + 0x1c0) + i * 0xa0) for i in range(f.read_u32(ar + 0x1c4))])
    sc = f.read_u32(ar + 0x144); ds = f.read_u32(sc + 0x1b8); n = f.read_u32(ds + 0x6c); t = f.read_u32(ds + 0x70)
    for i in range(n):
        e = t + i * 0xd0; nm = s(f.read_u32(e + 0xb4))
        if nm.startswith('lock_'): print(nm[5:] + '=%d' % ((f.read_u32(e + 0xb8) >> 1) & 1), end=' ')
    print({n: door(n)[0] for n in ('door_to_E1_01', 'door_to_E1_02', 'door_to_E1_03', 'door_to_E1_04', 'door_to_E1_05', 'door_to_E1_06')})
    if os.environ.get('TAGF'):
        import math, struct
        pid = lambda: f.read_u32(f.player() + 0xf20) >> 16; was = pid(); f.teleport(-9.6, 0.05, -0.8, hold=0.5); time.sleep(6)
        for t in range(40):
            base = f.read_u32(0x25c558); P = f.player(); g = [base + i * 0xf68 for i in range(f.read_u32(0x25de9c))]
            g = [c for c in g if c != P and f.read_u32(c + 0x20c) & 1 and f.read(c + 0x290, 1)[0] == 0xff and 242 <= (f.read_u32(c + 0xf20) >> 16) and -12.5 < f.read_f32(c + 0x6c) < -6 and f.read_f32(c + 0x74) < -0.4]
            if not g: time.sleep(2); continue
            c = g[t % len(g)]; yaw = (f.read_u32(P + 0x288) >> 16) * math.pi / 32768; x, y, z = struct.unpack('<3f', f.read(c + 0x6c, 12))
            f.teleport(x - .3 * math.sin(yaw), .03, z - .3 * math.cos(yaw), hold=0.05); f.hold('triangle'); f.wait_frames(6); f.hold('triangle', False); f.wait_frames(10)
            if pid() != was: break
        print('tagged', was, '->', pid(), flush=True)
    for n in (sys.argv[1:] or ['door_to_E1', 'door_to_E2', 'door_to_E1_01', 'door_to_E1_02']): R[n] = stand(n, n[8:])
    if os.environ.get("FAR"):
        for n in os.environ["FAR"].split(","):
            P = door(n); x = sum(p[0] for p in P[:4]) / 4; z = sum(p[2] for p in P[:4]) / 4; f.teleport(x, P[0][1] + 0.05, z - 1.6, hold=0.3); f.wait_frames(90); shot("far_" + n[8:])
    if os.environ.get('MENU'):
        n = os.environ['MENU']; P = door(n); q = f.player(); x = sum(p[0] for p in P[:4]) / 4; z = sum(p[2] for p in P[:4]) / 4; m = lambda: f.read_u32(0x25e1d4)
        z0 = lambda: f.teleport(x, P[0][1] + 0.05, z - 0.45, hold=0.3)
        z0(); f.wait_frames(60)
        for d in ((0, 1), (0, -1)):
            f.walk(*d, 40); f.wait_frames(60); print('menu', f.call and f.menu_depth(), 'level', f.read_u32(0x25e0d0), 'cursor', m())
            if f.menu_depth() > 0: break
            z0(); f.wait_frames(40)
        if f.menu_depth() == 0: raise RuntimeError('menu did not open')
        f.wait_frames(60); shot('menu_0'); c = [m()]
        for k in ('down', 'down', 'up', 'up', 'down'): f.press(k); f.wait_frames(20); c.append(m())
        shot('menu_1'); print('cursor path', c)
        if os.environ.get('GO'):
            while m() != int(os.environ['GO']): f.press('down' if m() == 0 else 'up'); f.wait_frames(20)
            p1 = lambda: (f.read_u32(f.player() + 0xf20) >> 16) if f.player() > 0x08800000 else None
            print('party before', p1(), 'freeplay', f.read_u32(C.FREEPLAY)); f.press('cross'); f.wait_frames(150); shot('grid'); t0 = time.time(); last = None
            while time.time() - t0 < 60:
                st = (lt.area(f), f.read_u32(lt.NEXT_LEVEL), f.menu_depth(), f.read_u32(C.FREEPLAY), p1())
                if st != last: print(round(time.time() - t0, 1), st, flush=True); last = st; shot('go_%d' % int(time.time() - t0))
                if st[0] != 59 and st[1] == 0xffffffff and st[4]: break
                if st[2] > 0 and time.time() - t0 > 8 and int(time.time() - t0) % 4 == 0: f.press('cross'); f.wait_frames(40)
                time.sleep(.5)
    rec = S.get('lsw1_save_rec'); print('RESULT', R['locks'])
except Exception as e:
    import json, struct, base64
    print('EXC', str(e)[:200]); B = 0x08804000
    def tx(ev, **p): f.ws.send(json.dumps(dict(p, event=ev, ticket=ev)))
    def rx(*ev):
        while True:
            m = json.loads(f.ws.recv())
            if m.get('event') in ev or m.get('event') == 'error': return m
    f.ws.settimeout(20); tx('cpu.getAllRegs'); c = rx('cpu.getAllRegs')['categories'][0]; R = dict(zip(c['registerNames'], c['uintValues']))
    print({k: hex(v) + ('(%x)' % (v - B) if B <= v < B + 0x480000 else '') for k, v in R.items()})
    tx('memory.read', address=R['sp'], size=2048); st = struct.unpack('<512I', base64.b64decode(rx('memory.read')['base64']))
    print('stack', [(hex(4 * i), hex(v - B)) for i, v in enumerate(st) if (B + 0x100 <= v < B + 0x218c00 or B + 0x3ad700 <= v < B + 0x44b000) and v % 4 == 0][:30])
finally: __import__('killmine').killmine()
