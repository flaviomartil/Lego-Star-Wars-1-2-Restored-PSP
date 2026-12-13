"""The Diner's people: models loaded, crowd, Dexter and WA-7 over time. env SHOTDIR, UNLOCK=n (characters unlocked, 0 = new game), SECS, ROOM=x,z"""
import os, sys, time, struct
import emuclock as time   # game-time waits (see emuclock.py)
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', 'tools')); sys.path.insert(0, HERE)
import clean_save, check_level_end as C, wincap
lt = C.lt; D = os.environ.get('SHOTDIR', '.'); f = C.start()
S = {l.split()[1]: int(l.split()[0], 16) for l in open(os.path.join(C.ROOT, 'work', 'inject', 'out_lsw1', 'blob_symbols.txt')) if len(l.split()) == 2}
shot = lambda n: wincap.grab(os.path.join(D, n + '.png'), 0.6)
cs = lambda p, n=24: C.cstr(f, p, n) if 0x08800000 < p < 0x0c000000 else '-'
def enter_diner():
    f.press('start'); f.wait_frames(50); idx = f.read_u32(S['lsw1_pd_index'])
    for _ in range(min(idx, 9)): f.press('down'); f.wait_frames(15)
    f.press('cross'); f.wait_frames(30); t0 = time.time()
    while time.time() - t0 < 120 and not (lt.area(f) == 59 and f.read_u32(lt.NEXT_LEVEL) == 0xffffffff and f.player() > 0x08800000): time.sleep(0.5)
    time.sleep(3)
def people():
    base = f.read_u32(0x25c558); n = f.read_u32(0x25de9c); ents = f.read_u32(f.read_u32(0x25bec8) + 0x20); out = []
    for i in range(n):
        c = base + i * 0xf68
        if not f.read_u32(c + 0x20c) & 1: continue
        cid = f.read_u32(c + 0xf20) >> 16; st = f.read_u32(c + 0x2b8 + 0x10); loc = f.read_u32(c + 0x3e4)
        out.append((cid, cs(f.read_u32(ents + cid * 0x48 + 0xc)), 'P' if (f.read_u32(c + 0x290) & 0xff) != 0xff else '', cs(f.read_u32(st + 0x18)) if 0x08800000 < st < 0x0c000000 else '-', cs(loc, 16), [round(f.read_f32(c + o), 2) for o in (0x6c, 0x70, 0x74)], 'gnd', round(f.read_f32(c + 0x22c), 2), 'vy', round(f.read_f32(c + 0x7c), 2), 'on', f.read(c + 0x291, 1)[0], 'fl', hex(f.read_u32(c + 0x208)), hex(f.read_u32(c + 0x20c)), hex(f.read_u32(c + 0xdcc)), hex(f.read_u32(c + 0xf04)), 'box', [round(f.read_f32(c + o), 2) for o in (0xb8, 0xec0, 0x18c, 0x190)], 'act', f.read(c + 0xd7d, 1)[0]))
    return out
try:
    n = int(os.environ.get('UNLOCK', '60'))
    if n:
        a = S['lsw1_save_unl']; print('char bits at', a and hex(a))
        for k in range(8): f.write_u32(a + 4 * k, 0xffffffff)
    if os.environ.get('WALK'): lt.attach = lambda: f; lt.shot = lambda *a: None; lt.stage_todiner()
    else: enter_diner()
    a = f.read_u32(lt.CUR_AREA); sysv = f.read_u32(0x25bec8)
    print('area', lt.area(f), 'guests loaded', f.read_u32(S['lsw1_crowd_loaded']), 'model slots', f.read_u32(sysv + 16), '/', f.read_u32(sysv + 4), 'free KB', (f.read_u32(a + 0x108) - f.read_u32(a + 0x104)) // 1024, (f.read_u32(0x25c0a8) - f.read_u32(0x25c0a4)) // 1024, flush=True)
    def watch(tag, T, step=6):
        t0 = time.time(); k = 0
        while time.time() - t0 < T:
            w = [f.read_u32(S['W'] + 4 * j) for j in range(34)]; print('--- %s %.0f s' % (tag, time.time() - t0), 'room %d tables %d counters %d' % tuple(struct.unpack('<3i', struct.pack('<3I', *w[20:23]))))
            for p in people(): print('  ', *p[:6])
            sys.stdout.flush(); shot('%s_%d' % (tag, k)); k += 1; time.sleep(step)
    def door(name):
        ar = f.read_u32(lt.CUR_AREA); base = f.read_u32(ar + 0x1c0)
        for i in range(f.read_u32(ar + 0x1c4)):
            r = base + i * 0xa0
            if cs(r, 32).lower() == name.lower():
                sp = f.read_u32(r + 0x60); n = f.read_u32(sp) & 0xffff; q = f.read_u32(sp + 8); return [tuple(round(f.read_f32(q + 12 * k + o), 2) for o in (0, 4, 8)) for k in range(n)]
    def cross(name):
        P = door(name); cx, cz = sum(p[0] for p in P[:4]) / 4, sum(p[2] for p in P[:4]) / 4; dx, dz = P[2][0] - P[1][0], P[2][2] - P[1][2]
        if abs(dx) + abs(dz) < 0.05: dx, dz = P[1][0] - P[0][0], P[1][2] - P[0][2]
        l = (dx * dx + dz * dz) ** 0.5; nx, nz = -dz / l, dx / l; r0 = f.read_u32(S['W'] + 80); print('door', name, P)
        for sg in (1, -1):
            for sx, sy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                f.teleport(cx - sg * nx * 0.25, P[0][1] + 0.05, cz - sg * nz * 0.25, hold=0.3); rt = f.read_u32(S['W'] + 80)
                f.walk(sx, sy, 75); f.wait_frames(70)   # ~what walk(..., 25) really lasted before wait_frames polled exactly on 2.0; door_from_E2 is diagonal
                # counted only when the walk changed the room, not the teleport (review 2026-12-12)
                if rt == r0 and f.read_u32(S['W'] + 80) != r0: print('  now room', f.read_u32(S['W'] + 80)); time.sleep(2); return True
        print('  no change'); return False
    if os.environ.get('TAG'):
        R = {}; ids = lambda: [f.read_u32(p + 0xf20) >> 16 if p > 0x08800000 else None for p in (f.read_u32(0x2498dc + 0x08804000 if 0 else 0x2498dc), f.read_u32(0x2498e0))]
        pid = lambda: f.read_u32(f.player() + 0xf20) >> 16
        hub = lambda: hex(f.read_u32(0x24a4b0))
        if os.environ['TAG'] == 'hud':                       # portrait before / during / after the shop, without a tag
            shot('h0')
            for (x, z) in ((-7.8, 0.6), (-7.2, 0.6), (-8.4, 0.6)):
                f.teleport(x, 0.05, z, hold=0.5); f.wait_frames(90)
                if f.menu_depth(): break
            f.wait_frames(60); shot('h1'); f.press('circle'); f.wait_frames(60); print('menu', f.menu_depth()); shot('h2'); time.sleep(4); shot('h3')
            f.teleport(-9.6, 0.05, -0.8, hold=0.5); time.sleep(4); shot('h4'); raise SystemExit
        if os.environ['TAG'] == 'ghost':
            import math; order = []
            def tag1():
                for t in range(40):
                    base = f.read_u32(0x25c558); g = [base + i * 0xf68 for i in range(f.read_u32(0x25de9c))]; P = f.player()
                    g = [c for c in g if c != P and f.read_u32(c + 0x20c) & 1 and f.read(c + 0x290, 1)[0] == 0xff and 242 <= (f.read_u32(c + 0xf20) >> 16) and -12.5 < f.read_f32(c + 0x6c) < -6 and f.read_f32(c + 0x74) < -0.4 and (f.read_u32(c + 0xf20) >> 16) not in order]
                    if not g: time.sleep(2); continue
                    was = pid(); c = g[t % len(g)]; yaw = (f.read_u32(P + 0x288) >> 16) * math.pi / 32768
                    x, y, z = struct.unpack('<3f', f.read(c + 0x6c, 12)); f.teleport(x - .3 * math.sin(yaw), .03, z - .3 * math.cos(yaw), hold=0.05); f.hold('triangle'); f.wait_frames(6); f.hold('triangle', False); f.wait_frames(10)
                    if pid() != was and pid() >= 242: order.append(pid()); return True
                return False
            def visit(chars):
                for (x, z) in ((-7.8, 0.6), (-7.2, 0.6), (-8.4, 0.6)):
                    f.teleport(x, 0.05, z, hold=0.5); f.wait_frames(90)
                    if f.menu_depth(): break
                if chars: f.press('right'); f.wait_frames(25); f.press('cross'); f.wait_frames(100); f.press('circle'); f.wait_frames(40)
                f.press('circle'); f.wait_frames(60); f.teleport(-9.6, 0.05, -0.8, hold=0.5); f.wait_frames(300)
            if os.environ.get('EXP'):
                B = 0x08804000; rec = f.read_u32(f.read_u32(lt.CUR_AREA) + 0x12c); tag1(); f.teleport(-9.6, 0.05, -0.8, hold=0.5); f.wait_frames(300)
                org = f.read_u32(rec + 0x24); print('rec draw', hex(org), hex(S['lsw1_diner_draw']))
                for n, v in (('ours', org), ('none', 0), ('ours2', org)): f.write_u32(rec + 0x24, v); f.wait_frames(40); shot('g_%s_%d' % (n, pid()))
                raise SystemExit
            for k in range(2): tag1(); f.wait_frames(260); shot('g%d_%d_before' % (k, pid()))
            visit(0); shot('g2_%d_main' % pid()); visit(1); shot('g3_%d_chars' % pid())
            for k in range(4, 9): tag1(); f.wait_frames(260); shot('g%d_%d_after' % (k, pid()))
            print('order', order); raise SystemExit
        if os.environ['TAG'] == 'geo':
            import math, random
            time.sleep(6); hit = 0
            def near(P):
                base = f.read_u32(0x25c558); out = []
                pb = f.read(P + 0x6c, 12); px, py, pz = struct.unpack('<3f', pb); yaw = (f.read_u32(P + 0x288) >> 16) * math.pi / 32768
                for i in range(f.read_u32(0x25de9c)):
                    c = base + i * 0xf68; fl = f.read_u32(c + 0x20c)
                    if c == P or fl & 0x1001 != 0x1001 or f.read_u32(c + 0xdcc) & 0x200000: continue
                    x, y, z = struct.unpack('<3f', f.read(c + 0x6c, 12)); dx, dy, dz = px - x, py - y, pz - z; d = (dx * dx + dy * dy + dz * dz) ** .5
                    if d < 0.8: out.append((round(d, 2), 'A%+.2f' % (dx * math.sin(yaw) + dz * math.cos(yaw)), 'B%+.2f' % (dz * math.cos(yaw) - dx * math.sin(yaw)), f.read_u32(c + 0xf20) >> 16))
                return sorted(out)
            for t in range(30):
                P = f.player(); base = f.read_u32(0x25c558); g = [base + i * 0xf68 for i in range(f.read_u32(0x25de9c))]
                g = [c for c in g if c != P and f.read_u32(c + 0x20c) & 1 and f.read(c + 0x290, 1)[0] == 0xff and (f.read_u32(c + 0xf20) >> 16) >= 242 and -12.5 < f.read_f32(c + 0x6c) < -6 and f.read_f32(c + 0x74) < -0.45]
                if not g: time.sleep(2); continue
                c = random.choice(g); x, y, z = struct.unpack('<3f', f.read(c + 0x6c, 12)); an = random.random() * 6.283; was = pid()
                f.teleport(x + .4 * math.sin(an), max(y, .02), z + .4 * math.cos(an), hold=0.05); n0 = near(P); f.hold('triangle'); f.wait_frames(6); f.hold('triangle', False); pb = 0; f.wait_frames(8); r = pid(); hit += r != was
                print('geo', 'HIT %d->%d' % (was, r) if r != was else 'miss', n0, 'menu', f.menu_depth(), 'cd8', round(f.read_f32(f.player() + 0xcd8), 2), 'act', f.read(P + 0xd7d, 1)[0], flush=True); f.wait_frames(50)
            print('hits', hit); raise SystemExit
        print('players', ids(), 'now', pid(), 'hub pair', hub()); time.sleep(8); done = []
        for t in range(10):
            base = f.read_u32(0x25c558); g = [(base + i * 0xf68) for i in range(f.read_u32(0x25de9c))]
            g = [c for c in g if f.read_u32(c + 0x20c) & 1 and f.read(c + 0x290, 1)[0] == 0xff and (f.read_u32(c + 0xf20) >> 16) >= 242 and f.read_f32(c + 0x74) < -0.45]
            if not g: time.sleep(3); continue
            c = g[t % len(g)]; cid = f.read_u32(c + 0xf20) >> 16; x, y, z = [f.read_f32(c + o) for o in (0x6c, 0x70, 0x74)]
            import math
            was = pid()
            for k in range(3):
                if not f.read_u32(c + 0x20c) & 1: break
                P = f.player(); yaw = (f.read_u32(P + 0x288) >> 16) * math.pi / 32768
                x, y, z = [f.read_f32(c + o) for o in (0x6c, 0x70, 0x74)]; f.teleport(x - .35 * math.sin(yaw), max(y, 0.02), z - .35 * math.cos(yaw), hold=0.05); f.hold('triangle'); f.wait_frames(6); f.hold('triangle', False); f.wait_frames(10)
                if pid() != was: break
            print('tag', was, '->', cid, '-> player', pid(), ids(), 'hub', hub(), flush=True)
            P = f.player(); print('   d58', hex(f.read_u32(P + 0xd58) & 0xffff), 'b9cc', f.read_u32(0x25e234), 'b6b8', f.read_u32(0x25df20), 'pad', hex(f.read_u32(P + 0xbb0)), hex(f.read_u32(0x2498dc)), hex(P), 'ai script', hex(f.read_u32(P + 0x2c8)), 'cut', f.read(P + 0xd80, 1)[0], 'd0', hex(f.read_u32(P + 0xdd0)), 'flags', hex(f.read_u32(P + 0x20c)), hex(f.read_u32(P + 0x208)), 'act', f.read(P + 0xd7d, 1)[0], '29b', f.read(P + 0x29b, 1)[0], 'cd8', round(f.read_f32(P + 0xcd8), 2), 'dcc', hex(f.read_u32(P + 0xdcc)), 'yaw', hex(f.read_u32(P + 0x288)), 'pos', [round(f.read_f32(P + o), 2) for o in (0x6c, 0x70, 0x74)], 'guest', [round(f.read_f32(c + o), 2) for o in (0x6c, 0x70, 0x74)])
            if pid() != was: done.append(cid); shot('tag_%d' % len(done)); f.wait_frames(240); shot('tag_%d_late' % len(done)); f.walk(1, 0, 20); f.wait_frames(150)
            if len(done) == 4: break
        R['tag'] = len(done) == 4
        for (x, z) in ((-7.8, 0.6), (-7.2, 0.6), (-8.4, 0.6), (-7.8, 0.2), (-7.8, 1.1)):
            f.teleport(x, 0.05, z, hold=0.5)
            for _ in range(12):
                f.wait_frames(10)
                if f.menu_depth(): break
            if f.menu_depth(): break
        R['shop opens'] = f.menu_depth() > 0; f.wait_frames(50); shot('shop_1')
        if f.menu_depth():
            f.press('right'); f.wait_frames(25); f.press('cross'); f.wait_frames(60); shot('shop_2'); R['page'] = f.read_u32(0x25e294) == 1
            time.sleep(12); shot('shop_3'); f.press('circle'); f.wait_frames(40); f.press('circle'); f.wait_frames(60); R['shop closes'] = f.menu_depth() == 0
        for p in people(): print('  ', *p[:6])
        shot('after'); time.sleep(8); shot('after8'); R['still walking'] = len(people()) > 4; print('player', pid(), 'hub', hub())
        for p in people(): print('  ', *p[:6])
        print('RESULT', R); raise SystemExit
    f.teleport(-9.6, 0.05, -0.4, hold=0.4); watch('main', int(os.environ.get('SECS', '20')))
    crossed = {}
    for n in os.environ.get('DOORS', 'door_to_E1,door_from_E1,door_to_E2,door_from_E2,door_to_E3,door_from_E3,door_5out,door_5in').split(','):
        crossed[n] = cross(n) or cross(n)          # a second try: the stick walk is camera-relative and sometimes misses
        if crossed[n]: watch(n, int(os.environ.get('DOOR_SECS', '12')))
    print('RESULT', 'PASS' if all(crossed.values()) else 'FAIL', crossed, flush=True)
finally: __import__('killmine').killmine()
