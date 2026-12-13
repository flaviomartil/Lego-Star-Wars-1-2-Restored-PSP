"""The character grid in two pages (src/lsw1_grid2.c). grid_pages.py diner|cantina [cross]
Opens the Free Play grid at a door, reads page / count / cursor / positions, turns the page with R and L, checks the cursor,
then picks a character (cross: one of the other game's page) and checks who plays the level."""
import os, sys
WHERE = sys.argv[1]; CROSS = 'cross' in sys.argv[2:]; sys.argv = sys.argv[:1]
src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'diner_info.py'), encoding='utf-8').read(); exec(src[:src.index("try:\n    print('save loaded'")])
import struct, time
import emuclock as time   # game-time waits (see emuclock.py)
h16 = lambda a: struct.unpack('<h', f.read(a, 2))[0]
fails = []
def need(name, ok, *more):
    print('  %-46s %s' % (name, 'OK' if ok else 'WRONG'), *more, flush=True)
    if not ok: fails.append(name)
def grid():
    p, n = f.read_u32(0x24a48c), f.read_u32(0x24a490) >> 16
    raw = f.read(p, 16 * (n + 1)); ids = [struct.unpack_from('<h', raw, 16 * i)[0] for i in range(n + 1)]
    raw = f.read(S['lsw1_grid_pos'], 8 * n); pos = [struct.unpack_from('<2f', raw, 8 * i) for i in range(n)]
    return dict(page=f.read_u32(S['lsw1_grid_page']), n=n, ids=ids, top=round(pos[0][1], 3), low=round(min(q[1] for q in pos), 3), state=f.read_u32(0x25d788),
                who=(h16(0x3839f8), h16(0x3839fa)), cur=(f.read_u32(0x2c0e48), f.read_u32(0x2c0e4c)), act=f.read(0x3839fc, 2).hex(), conf=f.read_u32(0x2c0e50))
def show(tag, g): print(tag, {k: v for k, v in g.items() if k != 'ids'}, flush=True)
def checks(tag, g, page):
    show(tag, g)
    need(tag + ': page', g['page'] == page); need(tag + ': only this game', all((i >= 242) == (page == 1) for i in g['ids'][:-1]) and g['ids'][-1] == -1)
    need(tag + ': cursor = character', g['ids'][g['cur'][0]] == g['who'][0], g['who'][0]); need(tag + ': on the screen', g['low'] > -0.9, g['low'])
def tap(b, n=1):
    for _ in range(n): f.press(b); f.wait_frames(25)
try:
    for l in [32, 33, 34, 35, 36, 50, 37, 38, 39, 40, 51, 41, 42, 43, 44, 45, 52]: f.write(REC(l), bytes([1, 1, 1, 0, 0, 7]))
    for l in range(0, 18): f.write(REC(l), bytes([1, 1, 1, 0, 0, 0]))
    f.write_u32(S['lsw1_save_unl'], 0x0f0f0f0f)
    if WHERE == 'diner': enter(); n = 'door_to_E1_01'; hub = 59
    else:
        hub = 176; ar = f.read_u32(lt.CUR_AREA); N = [s(f.read_u32(ar + 0x1c0) + i * 0xa0) for i in range(f.read_u32(ar + 0x1c4))]; n = [x for x in N if '4' in x and ('01' in x or '_1' in x)][0]
    P = door(n); x = sum(p[0] for p in P[:4]) / 4; z = sum(p[2] for p in P[:4]) / 4; xs = [p[0] for p in P[:4]]; zs = [p[2] for p in P[:4]]; alongx = max(xs) - min(xs) > max(zs) - min(zs)
    for sg in (-1, 1):
        for d in ((0, 1), (0, -1), (1, 0), (-1, 0)):
            f.teleport(x + (0 if alongx else .45 * sg), P[0][1] + .05, z + (.45 * sg if alongx else 0), hold=.3); f.wait_frames(50); f.walk(*d, 70); f.wait_frames(60)
            if f.menu_depth() > 0 or lt.area(f) != hub: break
        if f.menu_depth() > 0: break
    print('door', n, 'menu', f.menu_depth(), 'area', lt.area(f)); tap('down'); f.press('cross'); t0 = time.time()
    while time.time() - t0 < 15 and f.read_u32(0x25d788) != 1 or time.time() - t0 < 2: f.wait_frames(10)
    f.wait_frames(40); home = 1 if WHERE == 'diner' else 0
    a = grid(); checks('opened', a, home); shot('gp_%s_0' % WHERE)
    tap('right', 3); a = grid(); checks('moved 3 right', a, home)
    tap('rtrigger'); b = grid(); checks('R', b, 1 - home); shot('gp_%s_1' % WHERE)
    tap('ltrigger'); c = grid(); checks('L', c, home); need('cursor back where it was', c['cur'][0] == a['cur'][0], a['cur'][0], c['cur'][0])
    tap('rtrigger'); tap('down'); tap('right'); b2 = grid(); checks('other page, moved', b2, 1 - home)
    tap('ltrigger'); d = grid(); checks('L again', d, home)
    if CROSS: tap('rtrigger')
    # walk the cursor to a character that may be used: cross is refused on a locked one
    for k in range(60):
        g = grid()
        if g['conf'] or g['state'] != 1: break
        f.press('cross'); f.wait_frames(25); g = grid()
        if g['conf'] or g['state'] != 1: break
        tap('right')
        if k % 18 == 17: tap('down')
    pick = g['who'][0]; show('confirmed', g); need('a character was accepted', g['conf'] > 0 or g['state'] != 1); need('pick is of the wanted page', (pick >= 242) == ((1 - home if CROSS else home) == 1), pick)
    f.wait_frames(60); f.press('cross'); t0 = time.time(); shot('gp_%s_2' % WHERE)
    while time.time() - t0 < 100 and not (lt.area(f) != hub and f.read_u32(lt.NEXT_LEVEL) == 0xffffffff and f.player() > 0x08800000): time.sleep(.5)
    time.sleep(6); who = h16(f.player() + 0xf22); need('level started with the pick', who == pick, 'area', lt.area(f), 'player', who, 'party', [h16(f.read_u32(0x2498dc + 4 * i) + 0xf22) for i in range(8) if f.read_u32(0x2498dc + 4 * i)])
    need('page in the level', f.read_u32(S['lsw1_grid_page']) == home)
    print('RESULT', 'PASS' if not fails else 'FAIL %s' % fails)
except Exception as e: print('EXC', repr(e)[:400])
finally: __import__('killmine').killmine()
