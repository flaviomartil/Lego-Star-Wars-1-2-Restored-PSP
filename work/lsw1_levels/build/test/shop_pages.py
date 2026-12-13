"""Dexter's shop: all four pages through real button presses; results read from memory. env SHOTDIR"""
import os, sys, time, struct
import emuclock as time   # game-time waits (see emuclock.py)
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', 'tools')); sys.path.insert(0, HERE)
import clean_save, check_level_end as C, wincap
lt = C.lt; D = os.environ.get('SHOTDIR', '.'); f = C.start(); R = {}
S = {l.split()[1]: int(l.split()[0], 16) for l in open(os.path.join(C.ROOT, 'work', 'inject', 'out_lsw1', 'blob_symbols.txt')) if len(l.split()) == 2}
save = lambda: [hex(f.read_u32(S['lsw1_save_shop'] + 4 * k)) for k in (0, 1)]
studs = lambda: f.read_u32(0x36ec4c)
page = lambda: f.read_u32(0x25e294); hand = lambda: hex(f.read_u32(0x25d844) - 0x08804000) if f.read_u32(0x25d844) else 0
shot = lambda n: wincap.grab(os.path.join(D, n + '.png'), 0.6)
def press(b, n=24): f.press(b, 4); f.wait_frames(n)
def item(base, i): b = f.read(base + i * 0x5c, 0x5c); return b[:0x28].split(b'\0')[0].decode('latin1'), b[0x4a], b[0x4b], struct.unpack_from('<I', b, 0x4c)[0], [hex(x) for x in struct.unpack_from('<3I', b, 0x50)]
def enter_diner():
    f.press('start'); f.wait_frames(50); idx = f.read_u32(S['lsw1_pd_index'])
    for _ in range(idx): f.press('down'); f.wait_frames(15)
    f.press('cross'); f.wait_frames(30); t0 = time.time()
    while time.time() - t0 < 120 and not (lt.area(f) == 59 and f.read_u32(lt.NEXT_LEVEL) == 0xffffffff and f.player() > 0x08800000): time.sleep(0.5)
    time.sleep(4)
def code(text):
    AL = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789'
    for k, ch in enumerate(text):
        n = 0
        while f.read(0x25e2a0, 1)[0] != k:
            press('right' if f.read(0x25e2a0, 1)[0] < k else 'left', 14); n += 1
            if n > 9: raise SystemExit('cursor stuck at %d, want %d' % (f.read(0x25e2a0, 1)[0], k))
        f.write_u32(0x25e2a8, AL.index(ch)); a = 0x257565 + k; w = f.read_u32(a & ~3); sh = 8 * (a & 3); f.write_u32(a & ~3, (w & ~(0xff << sh)) | (ord(ch) << sh)); f.wait_frames(4)
    press('cross', 12)
try:
    enter_diner(); f.write_u32(0x36ec4c, 2000000); shot('0_room')
    print('cam', hex(f.read_u32(0x25df78)), 'shelf', [hex(f.read_u32(a)) for a in (0x25d888, 0x25d88c, 0x25d890)], flush=True)
    for i in range(13): print('hint', i, item(0x3a8540, i))
    for i in range(10): print('extra', i, item(0x384a90, i))
    P = f.player(); pos = lambda: [round(f.read_f32(P + o), 2) for o in (0x90, 0x94, 0x98)]
    for (x, z) in ((-7.8, 0.6), (-7.2, 0.6), (-8.4, 0.6), (-7.8, 0.2), (-7.8, 1.1)):
        f.teleport(x, 0.05, z, hold=0.5); tr = []
        for _ in range(12):
            f.wait_frames(10); tr.append(pos())
            if f.menu_depth(): break
        print('try', (x, z), tr[0], tr[-1], 'depth', f.menu_depth(), 'gnd', f.read(P + 0x291, 1)[0], 'act', f.read(P + 0xd7d, 1)[0], 'flag', hex(f.read_u32(P + 0x20c)), flush=True)
        if f.menu_depth(): break
    if not f.menu_depth(): shot('x_noshop'); raise SystemExit('shop did not open')
    rec = f.read_u32(f.read_u32(lt.CUR_AREA) + 0x12c); P = f.player()
    print('rec', [hex(f.read_u32(rec + o)) for o in (0x14, 0x1c, 0x24, 0x28)], 'tick', hex(S['lsw1_diner_tick']), 'open flag', f.read_u32(0x25ce80), 'rearm', f.read(0x25de2c, 1), 'cool', f.read_f32(0x34bf58), 'pos', [round(f.read_f32(P + o), 2) for o in (0x90, 0x94, 0x98)], 'ground', f.read(P + 0x291, 1), 'act', f.read(P + 0xd7d, 1), 'active', f.read_u32(S['lsw1_shop_active']), flush=True)
    for k, a in S.items():
        if k in ('pad_x0', 'pad_x1', 'pad_z0', 'pad_z1', 'pad_y'): print(k, round(f.read_f32(a), 2))
    f.wait_frames(40); print('open', f.menu_depth(), 'page', page(), hand()); R['main menu first'] = hand() == '0x1e0528'; shot('1_main')
    # hints: free one in front first
    L = struct.unpack('<80f', f.read(0x387c08, 0x140)); print('lights', [round(x, 3) for x in L], 'cam', [round(x, 2) for x in struct.unpack('<3f', f.read(0x2dbdd0, 12))])
    print('fixed', [round(x, 3) for x in struct.unpack('<21f', f.read(0x256494, 84))], 'studs shown', hex(f.read_u32(0x25df80)))
    if 'LIGHTS' in os.environ: raise SystemExit('lights only')
    press('cross', 40); print('page', page(), hand()); R['hint page'] = page() == 0 and hand() == '0x1e2fdc'
    f.wait_frames(40); cur = f.read_u32(0x25c6fc); front = lambda a: f.read_u32(a + 12)
    print('front', front(0x3ab410), 'hint text id', struct.unpack('<h', f.read(cur, 2))[0] if cur else None); R['free hint shows'] = bool(cur); shot('2_hint')
    n = 0
    while front(0x3ab410) != 7 and n < 14:
        press('right', 30); n += 1; c = f.read_u32(0x25c6fc); print('  front', front(0x3ab410), 'hint', struct.unpack('<h', f.read(c, 2))[0] if c else None, flush=True)
    s0 = studs(); press('cross', 30); print('bought hint', front(0x3ab410), save(), s0 - studs()); R['buy hint'] = s0 - studs() == 30 and int(save()[1], 16) == 1 << 7
    press('cross', 20); R['no second charge'] = s0 - studs() == 30; f.wait_frames(40); shot('3_hint_bought')
    press('circle', 40); print('back', page(), hand()); press('right', 25); shot('4_main_chars'); press('cross', 40); R['chars page'] = page() == 1; f.wait_frames(40); shot('5_chars')
    s0 = studs(); press('cross', 60); print('Gonk', s0 - studs()); R['buy Gonk'] = s0 - studs() == 250
    n = 0
    while front(0x3ab488) != 21 and n < 31: press('left', 24); n += 1
    s0 = studs(); press('cross', 60); R['Grievous locked before the code'] = s0 == studs()
    press('circle', 40); press('right', 25); press('cross', 40); R['extras page'] = page() == 2; print('page', page(), hand()); n = 0
    while front(0x3ab500) != 1 and n < 11: press('right', 30); n += 1
    f.wait_frames(40); shot('6_extras'); s0 = studs(); press('cross', 30); print('bought extra', save(), s0 - studs()); R['buy extra'] = s0 - studs() == 75000 and int(save()[1], 16) >> 16 == 2
    press('circle', 40); press('right', 25); press('cross', 40); R['code page'] = hand() == '0x1e3724'; print('code page', page(), hand(), 'cursor', f.read(0x25e2a0, 1)[0], flush=True); shot('7_code')
    code('ZZZZZZ'); R['wrong code'] = save()[0] == '0x0' and not f.read_u32(0x25ceec); code('SF321Y'); shot('8_code_ok'); print('code', save()); R['char code'] = bin(int(save()[0], 16)).count('1') == 1
    f.wait_frames(60); code('SHRUB1'); print('code', save()); R['extra code'] = int(save()[1], 16) >> 16 == (2 | 1 << 6)
    press('circle', 40); press('left', 25); press('left', 25); press('cross', 60); n = 0; print('page', page())
    while front(0x3ab488) != 21 and n < 31: press('left', 24); n += 1
    f.write_u32(0x36ec4c, 2000000); f.wait_frames(10); shot('8_griev'); s0 = studs(); press('cross', 60); print('Grievous', s0 - studs()); R['code lets Grievous be bought'] = s0 - studs() > 1000
    press('circle', 40); press('circle', 60); print('closing', f.menu_depth()); shot('9_close')
    if f.menu_depth(): R['save prompt'] = True
except (Exception, SystemExit) as e:
    print('EXC', repr(e)[:300]); R['exception'] = False
    try:
        import json, base64
        def ask(ev, **p):
            f.ws.settimeout(8); f.ws.send(json.dumps(dict(p, event=ev, ticket='q')))
            while True:
                m = json.loads(f.ws.recv())
                if m.get('ticket') == 'q': return m
        print('status', ask('cpu.status'))
        c = ask('cpu.getAllRegs')['categories'][0]; G = dict(zip(c['registerNames'], c['uintValues']))
        print({k: hex(v) + ('(%x)' % (v - 0x08804000) if 0x08804000 <= v < 0x08804000 + 0x480000 else '') for k, v in G.items()})
        st = struct.unpack('<256I', base64.b64decode(ask('memory.read', address=G['sp'], size=1024)['base64']))
        print('stack', [(hex(4 * i), hex(v - 0x08804000)) for i, v in enumerate(st) if 0x08804100 <= v < 0x08804000 + 0x44b000 and v % 4 == 0][:40])
    except Exception as e2: print('no regs', repr(e2)[:200])
finally: __import__('killmine').killmine()
print('RESULT', 'PASS' if all(R.values()) else 'FAIL', R)
