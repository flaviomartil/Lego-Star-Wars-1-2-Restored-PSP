"""Issue #38: the pause screen's counters in Dexter's Diner: gold bricks only, as in the Cantina (the hub).

The HUD draw 0x142f40 calls the gold brick counter 0x14ee14 (hub level number) and the minikit count 0x1def28 (level
record with minikits); in the Diner it called both, drawn over each other. Counted with execution breakpoints for
about 3 s each while the pause menu is open:
  Cantina pause : gold bricks drawn, minikits not (LSW2's own hub, reference);
  Diner pause   : gold bricks drawn, minikits not;
  LSW1 chapter pause (Invasion of Naboo): minikits drawn, gold bricks not (a level keeps its minikit count).
usage: python pause_counters.py"""
import os, sys, json
import time as rt
src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'diner_info.py'), encoding='utf-8').read(); exec(src[:src.index("try:\n    print('save loaded'")])
B = 0x08804000
GOLD, MINIKIT = 0x14ee14, 0x1def28
res = []


def check(n, ok, **kw):
    res.append(bool(ok)); print('%-34s %s %s' % (n, 'ok' if ok else 'WRONG', kw), flush=True)


def settled(cond, secs=120):
    t0 = time.time()
    while time.time() - t0 < secs and not (cond() and f.read_u32(lt.NEXT_LEVEL) == 0xffffffff and f.player() > 0x08800000): time.sleep(.5)
    time.sleep(4)


def pause():
    for _ in range(5):                               # the pause press is sometimes eaten right after a load
        f.press('start', 6); f.wait_frames(60)
        if f.menu_depth(): return True
    return False


def unpause():
    f.press('start', 6); f.wait_frames(60)


def calls(secs=3.0):
    """execution breakpoints on both counter draws: how often each runs in secs of real time (the game is paused)"""
    n = {GOLD: 0, MINIKIT: 0}
    f.pausing = True
    for a in n: f.call('cpu.breakpoint.add', address=B + a, enabled=True)
    t0 = rt.time(); f.ws.settimeout(1)
    while rt.time() - t0 < secs:
        try: m = json.loads(f.ws.recv())
        except Exception: continue
        if m.get('event') != 'cpu.stepping': continue
        pc = m.get('pc', 0) - B
        if pc in n: n[pc] += 1
        f._send('cpu.resume', {})
    for a in n: f.call('cpu.breakpoint.remove', address=B + a)
    f.ws.settimeout(10); f._send('cpu.resume', {}); f.pausing = False
    return dict(gold=n[GOLD], minikit=n[MINIKIT])


try:
    for l in [32, 33, 34, 35, 36, 50, 37, 38, 39, 40, 51, 41, 42, 43, 44, 45, 52]: f.write(REC(l), bytes([1, 1, 1, 0, 0, 7]))
    check('Cantina pause open', pause(), area=lt.area(f))
    c = calls(); check('Cantina: gold bricks only', c['gold'] > 0 and c['minikit'] == 0, **c)
    for _ in range(min(f.read_u32(S['lsw1_pd_index']), 9)): f.press('down'); f.wait_frames(15)
    f.press('cross'); settled(lambda: lt.area(f) == 59, 120)
    check('into the Diner', lt.area(f) == 59, area=lt.area(f))
    check('Diner pause open', pause())
    c = calls(); check('Diner: gold bricks only', c['gold'] > 0 and c['minikit'] == 0, **c)
    unpause()
    P = door('door_to_E1_02'); x = sum(p[0] for p in P[:4]) / 4; z = sum(p[2] for p in P[:4]) / 4
    xs = [p[0] for p in P[:4]]; zs = [p[2] for p in P[:4]]; ax = max(xs) - min(xs) > max(zs) - min(zs)
    for sg in (-1, 1):
        for d in ((0, 1), (0, -1), (1, 0), (-1, 0)):
            f.teleport(x + (0 if ax else .45 * sg), P[0][1] + .05, z + (.45 * sg if ax else 0), hold=.3); f.wait_frames(50); f.walk(*d, 70); f.wait_frames(60)
            if f.menu_depth(): break
        if f.menu_depth(): break
    f.wait_frames(90); f.press('up'); f.wait_frames(20); f.press('cross', 6)   # Replay Story
    settled(lambda: lt.area(f) not in (59, -1, 0), 150); f.wait_frames(300)
    check('chapter started', lt.area(f) not in (59, -1, 0), area=lt.area(f))
    check('chapter pause open', pause())
    c = calls(); check('chapter: minikits, no gold bricks', c['minikit'] > 0 and c['gold'] == 0, **c)
except Exception as e:
    print('EXC', repr(e)[:300]); res.append(False)
finally:
    __import__('killmine').killmine()
print('RESULT: %s (%d of %d checks)' % ('PASS' if res and all(res) else 'FAIL', sum(res), len(res)))
