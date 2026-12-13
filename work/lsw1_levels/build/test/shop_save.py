"""Buy a hint in Dexter's shop, leave (saves), start the game again: the purchase, the studs and unlocks are still there."""
import os, time, glob
import emuclock as time   # game-time waits (see emuclock.py)
src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'shop_pages.py'), encoding='utf-8').read()
exec(src[:src.index("try:\n    enter_diner()")])
SD = os.path.join(C.ROOT, 'work', 'testgame', '_memstick', os.environ.get('LT_PORT', '45011'), 'PSP', 'SAVEDATA') if __import__('sys').platform == 'darwin' else os.path.join(C.ROOT, 'PPSSPP', 'memstick', 'PSP', 'SAVEDATA'); stamp = lambda: max([os.path.getmtime(p) for p in glob.glob(SD + '/ULUS10155*/*')] or [0])   # 0: no save yet (a new memory stick)
try:
    enter_diner(); f.write_u32(0x36ec4c, 500000); f.write(S['lsw1_save_levels'] + 12, bytes([1, 1, 1, 0, 0, 7])); t0 = stamp()
    for (x, z) in ((-7.8, 0.6), (-7.2, 0.6), (-8.4, 0.6), (-7.8, 0.2), (-7.8, 1.1)):
        f.teleport(x, 0.05, z, hold=0.5); f.wait_frames(110)
        if f.menu_depth(): break
    f.wait_frames(60); press('cross', 60)
    for _ in range(7): press('right', 30)
    press('cross', 40); print('bought', save(), studs(), 'page', page()); want = (save(), studs())
    for _ in range(3): press('circle', 50)
    f.teleport(-9.6, .05, -.8, hold=.5); t1 = time.time()
    while time.time() - t1 < 40 and stamp() == t0:
        f.wait_frames(40); wincap.grab(os.path.join(D, 'save_%d.png' % int(time.time() - t1)), 0.4)
        if f.menu_depth(): press('cross', 60)
    print('saved', stamp() != t0, 'after', round(time.time() - t1), 's, menu', f.menu_depth()); time.sleep(4)
    lt.stage_newgame = lt.stage_loadgame         # the restart loads the save (a new game would start from nothing)
    f = C.start(); r = f.read(S['lsw1_save_levels'] + 12, 6); print('again', save(), studs(), r.hex(), 'RESULT', 'PASS' if (save(), studs()) == want and int(save()[1], 16) and r[5] == 7 else 'FAIL')
except Exception as e: print('EXC', repr(e)[:300])
finally: __import__('killmine').killmine()
