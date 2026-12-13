"""Issue #34: coming back to Dexter's Diner from an LSW1 chapter keeps the party that played it (LSW1 does).

Steps: new game; chapter records opened; Diner by the pause entry; Invasion of Naboo (door_to_E1_02) started in story;
the two player characters read (+0xf22 char id); the level's pause menu, its last entry ("Dexter's Diner") and Yes;
in the Diner the two player characters read again. PASS: the same characters as in the chapter.
Before the fix: chapter [99, 0] (Qui-Gon, Obi-Wan), Diner [23, 51] (the pair the Diner area file lists as players).
usage: python diner_return_party.py [DOOR]"""
import os, sys
DOOR = sys.argv[1] if len(sys.argv) > 1 else 'door_to_E1_02'; sys.argv = sys.argv[:1]
src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'diner_info.py'), encoding='utf-8').read(); exec(src[:src.index("try:\n    print('save loaded'")])
res = []


def check(n, ok, **kw):
    res.append(bool(ok)); print('%-34s %s %s' % (n, 'ok' if ok else 'WRONG', kw), flush=True)


def party():
    out = []
    for k in range(2):
        p = f.read_u32(0x2498dc + 4 * k)
        out.append(int.from_bytes(f.read(p + 0xf22, 2), 'little', signed=True) if p > 0x08800000 else None)
    return out


def state():
    rd = lambda a, n, fmt: [int.from_bytes(f.read(a + k * n, n), 'little', signed=True) for k in range(fmt)]
    return dict(slots=party(), hub_chars=rd(0x24a4b0, 4, 2), slot_char=rd(0x3839f8, 2, 2), status_party=rd(0x253b1c, 2, 2), party_list=rd(0x3707b0, 2, 3), freeplay=rd(0x25c330, 4, 1), fp_mode=rd(0x25c114, 4, 1), mode_b=rd(0x25c334, 4, 1), area_level=f.read_u32(f.read_u32(lt.CUR_AREA) + 0x120))


def settled(cond, secs=120):
    t0 = time.time()
    while time.time() - t0 < secs and not (cond() and f.read_u32(lt.NEXT_LEVEL) == 0xffffffff and f.player() > 0x08800000): time.sleep(.5)
    time.sleep(4)


try:
    for l in [32, 33, 34, 35, 36, 50, 37, 38, 39, 40, 51, 41, 42, 43, 44, 45, 52]: f.write(REC(l), bytes([1, 1, 1, 0, 0, 7]))
    for _ in range(5):                               # the pause press is sometimes eaten right after a load
        f.press('start', 6); f.wait_frames(60)
        if f.menu_depth(): break
    for _ in range(min(f.read_u32(S['lsw1_pd_index']), 9)): f.press('down'); f.wait_frames(15)
    f.press('cross'); settled(lambda: lt.area(f) == 59, 120)
    print('first diner', state(), flush=True)
    check('into the Diner', lt.area(f) == 59, area=lt.area(f), party=party())
    P = door(DOOR); x = sum(p[0] for p in P[:4]) / 4; z = sum(p[2] for p in P[:4]) / 4
    xs = [p[0] for p in P[:4]]; zs = [p[2] for p in P[:4]]; ax = max(xs) - min(xs) > max(zs) - min(zs)
    for sg in (-1, 1):
        for d in ((0, 1), (0, -1), (1, 0), (-1, 0)):
            f.teleport(x + (0 if ax else .45 * sg), P[0][1] + .05, z + (.45 * sg if ax else 0), hold=.3); f.wait_frames(50); f.walk(*d, 70); f.wait_frames(60)
            if f.menu_depth(): break
        if f.menu_depth(): break
    check('chapter menu open', f.menu_depth() == 1)
    f.wait_frames(90)                                # the menu takes no input while it fades in
    f.press('up'); f.wait_frames(20); f.press('cross', 6)
    settled(lambda: lt.area(f) not in (59, -1, 0), 150)
    lvl = party(); check('chapter started', lt.area(f) not in (59, -1), area=lt.area(f), party=lvl)
    f.wait_frames(300); print('chapter', state(), flush=True)
    for _ in range(5):
        f.press('start', 6); f.wait_frames(60)
        if f.menu_depth(): break
    for _ in range(8): f.press('down'); f.wait_frames(12)     # the last entry (the list does not wrap)
    f.press('cross'); f.wait_frames(40); f.press('up'); f.wait_frames(15); f.press('cross')
    settled(lambda: lt.area(f) == 59, 150)
    f.wait_frames(240); back = party(); print('diner', state(), flush=True); check('back in the Diner', lt.area(f) == 59, area=lt.area(f))
    check('same party as in the chapter', back == lvl, chapter=lvl, diner=back)
except Exception as e:
    print('EXC', repr(e)[:300]); res.append(False)
finally:
    __import__('killmine').killmine()
print('RESULT: %s (%d of %d checks)' % ('PASS' if res and all(res) else 'FAIL', sum(res), len(res)))
