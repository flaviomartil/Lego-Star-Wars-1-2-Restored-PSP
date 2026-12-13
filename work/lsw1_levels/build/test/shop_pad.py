"""Issue #35: Dexter's shop opens only on LSW1's shop floor (type 0x1b, the grey-outlined pad), not from out in the room.

LSW1 (Diner frame 0x24f008) opens the shop when a human player stands idle on the ground on floor type 0x1b; the port makes
the Cantina's test with that type (lsw1_shop2.c). This test enters the Diner as a player does (pause menu entry), then
stands player 1 on several spots and reads, for each: the floor type under the player (+0x295) and whether the shop opened
(menu depth / shop flag). PASS: the shop opens on every spot over the 0x1b quad and on none of the others. Four of the
others are inside the old guessed box (COUNTERA/B locators + 0.4: x -8.89..-6.64, z -0.22..1.41) but off the strip, so the
box opened the shop there before the fix.
usage: python shop_pad.py"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', 'tools')); sys.path.insert(0, HERE)
import check_level_end as C
lt = C.lt
S = {l.split()[1]: int(l.split()[0], 16) for l in open(os.path.join(C.ROOT, 'work', 'inject', 'out_lsw1', 'blob_symbols.txt')) if len(l.split()) == 2}
SHOP_OPEN = 0x25ce80
# The one 0x1b quad of LSW1's map_e.ter (x -0.42..0.69, z 0..4.23 there) lies in the PSP Diner at x -8.0..-7.0, z 0.25..
# ~4.3 (measured: floor type under the player on a 0.25 grid), the strip in front of Dexter's counter.
ON = [(-7.5, 0.6), (-7.5, 1.5), (-7.25, 2.5), (-7.75, 3.0)]
# OFF: inside the old guessed box (COUNTERA/B locators +0.4: x -8.89..-6.64, z -0.22..1.41) but off the strip, and out in
# the room.
OFF = [(-8.6, 0.6), (-6.75, 0.6), (-7.5, -0.1), (-8.6, 1.3), (-9.5, 1.0), (-5.5, 1.5), (-4.4, -0.4)]

f = C.start()
res = []
try:
    f.press('start'); f.wait_frames(50); idx = f.read_u32(S['lsw1_pd_index'])
    if idx > 100: raise SystemExit('no Diner entry in the pause menu')
    for _ in range(idx): f.press('down'); f.wait_frames(15)
    f.press('cross'); f.wait_frames(30)
    f.wait_until(lambda: lt.area(f) == 59 and f.read_u32(lt.NEXT_LEVEL) == 0xffffffff and f.player() > 0x08800000,
                 timeout=180, desc='Diner')
    f.wait_frames(300)
    print('area', lt.area(f), flush=True)

    def stand(x, z):
        f.teleport(-3.0, 0.05, -3.0, hold=0.3); f.wait_frames(50)          # off every spot first (re-arm, 0.6 s cooldown)
        f.teleport(x, 0.05, z, hold=0.5); f.wait_frames(20)
        p = f.player(); floor = f.read(p + 0x295, 1)[0] if p else -1
        opened = False
        for _ in range(16):
            f.wait_frames(10)
            if f.read_u32(SHOP_OPEN) or f.menu_depth(): opened = True; break
        pos = lt.pos(f)
        if opened:   # close: Circle leaves the shop; on a new game the game then asks to save: cancel it (Yes)
            for _ in range(12):
                d = f.menu_depth()
                if not f.read_u32(SHOP_OPEN) and not d: break
                if not f.read_u32(SHOP_OPEN) and d >= 3: f.press('up', 4); f.wait_frames(15); f.press('cross', 4)
                else: f.press('circle', 4)
                f.wait_frames(45)
        return floor, opened, pos

    for want, pts in ((True, ON), (False, OFF)):
        for (x, z) in pts:
            floor, opened, pos = stand(x, z)
            ok = opened == want
            res.append(ok)
            print('%-5s spot (%6.2f, %5.2f) floor 0x%02x shop %-5s at %s -> %s' % ('on' if want else 'off', x, z, floor, opened,
                  [round(v, 2) for v in pos], 'ok' if ok else 'WRONG'), flush=True)
finally:
    __import__('killmine').killmine()
print('RESULT: %s (%d of %d spots right)' % ('PASS' if res and all(res) else 'FAIL', sum(res), len(res)))
