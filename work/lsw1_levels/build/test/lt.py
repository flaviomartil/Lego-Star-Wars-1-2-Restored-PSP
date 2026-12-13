r"""LSW1-levels single-player test helpers (2026-12-07).  Uses the project's PPSSPP\ exe with an appended ini
(ptest.ini: debugger port 45011, sound off).  NORMAL SPEED: fast-forward disabled.  States/symbol snapshots go to
this folder, never work\harness.
usage: tools\venv\Scripts\python.exe work\lsw1_levels\build\test\lt.py <stage> [args]"""
import json, os, struct, sys, time
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..', '..'))
sys.path.insert(0, os.path.join(ROOT, 'tools', 'harness'))
import fast
from fast import Fast, HarnessError
import splines
fast.STATES = os.path.join(HERE, 'states')
fast.SYMBOLS = os.path.join(ROOT, 'work', 'inject', 'out_lsw1', 'blob_symbols.txt')
Fast.fast = lambda self, on=True: None
_wf = Fast.wait_frames
Fast.wait_frames = lambda self, n, timeout=30, fast=None: _wf(self, n, timeout=max(timeout, n / 25 + 15), fast=False)
_wu = Fast.wait_until
Fast.wait_until = lambda self, pred, timeout=30.0, poll=0.05, desc="condition", fast_after=None: _wu(self, pred, timeout, poll, desc, fast_after=None)

GAME = os.environ.get('LT_GAME') or os.path.join(ROOT, 'work', 'testgame', 'LSW2_LSW1_levels')   # LT_GAME: test another game folder / ISO (the installer's output)
EXE = os.path.join(ROOT, 'PPSSPP', 'PPSSPPWindows64.exe')
if fast.MAC: EXE = fast.MAC_EXE      # macOS: windowless and unthrottled (tools/harness/fast.py)
SHOTS = os.path.join(HERE, 'shots'); os.makedirs(SHOTS, exist_ok=True)
CUR_AREA, NEXT_LEVEL = 0x0025c4a0, 0x0025c420
HUB, MOS_A, MOS_D, DINER = 176, 20, 23, 59
LOG = os.path.join(HERE, 'test_log.jsonl')
T0 = time.time()

def note(step, ok, **kw):
    kw.update(step=step, ok=ok, t=time.strftime('%H:%M:%S'))
    line = json.dumps(kw); print(line, flush=True); open(LOG, 'a').write(line + '\n')

def area(f):
    p = f.read_u32(CUR_AREA)
    return f.read_u32(p + 0x11c) if 0x08800000 <= p < 0x0a000000 else -1

def pos(f):
    p = f.player()
    if p < 0x08800000: return None
    return [round(v, 3) for v in (f.read_f32(p + 0x6c), f.read_f32(p + 0x70), f.read_f32(p + 0x74))]

def shot(f, name):
    if fast.MAC and not os.environ.get('PPSSPP_WINDOW'): return None      # headless on macOS: no pictures
    for k in range(3):
        try: return f.shot(os.path.join(SHOTS, name + '.png'), width=None, method='window')
        except Exception as e: print('shot %s failed (%s)' % (name, e), flush=True); time.sleep(1)

def wait_area(f, want, timeout, presses_max=3):
    deadline = f.ticks() + timeout * fast.TICKS_PER_FRAME; k = 0; presses = 0; pend = None; crawl_presses = 0
    while f.ticks() < deadline:
        f.wait_frames(30)
        if area(f) == want and f.player() > 0x08800000 and f.read_u32(NEXT_LEVEL) == 0xffffffff:
            f.wait_frames(120); return True
        k += 1
        if k % 6 == 0 and f.player() < 0x08800000 and presses < presses_max: f.press("start", wait=False); presses += 1
        # a story crawl (e.g. the chapter's opening text) holds the area change until START, with the old player still set;
        # an ordinary load can take ~40 s too (Cruiser_F), so only after 20 s in that state and at most 8 presses
        if area(f) == want and f.read_u32(NEXT_LEVEL) != 0xffffffff:
            if pend is None: pend = f.ticks()
            if f.ticks() - pend > 20 * fast.TICKS_PER_FRAME and k % 6 == 0 and crawl_presses < 8: f.press("start", wait=False); crawl_presses += 1
        else: pend = None
    return False

def walk_across(f, px, pz, sign, want, shotname, axis=0, y=0.05):
    """Like route.py: stand 0.3 before plane (axis 0: x=px, axis 2: z=pz), find the stick direction, walk 4 s."""
    def at(d):
        return (px - sign * d, y, pz) if axis == 0 else (px, y, pz - sign * d)
    f.teleport(*at(0.3), hold=0.4); f.wait_frames(20)
    best = None
    for sx, sy in ((1, 0), (-1, 0), (0, 1), (0, -1), (0.7, 0.7), (0.7, -0.7), (-0.7, 0.7), (-0.7, -0.7)):
        x0 = pos(f)[axis]; f.walk(sx, sy, 6); dxm = (pos(f)[axis] - x0) * sign
        f.teleport(*at(0.3), hold=0.2); f.wait_frames(5)
        if best is None or dxm > best[0]: best = (dxm, sx, sy)
    _, sx, sy = best
    f.stick(sx, sy); deadline = f.ticks() + 4 * fast.TICKS_PER_FRAME; nl = 0xffffffff; done = False
    lim = px if axis == 0 else pz
    while f.ticks() < deadline:
        f.wait_frames(4); nl = f.read_u32(NEXT_LEVEL); p = pos(f)
        if not done and p and p[axis] * sign > (lim - 0.1) * sign: shot(f, shotname); done = True
        if nl != 0xffffffff or area(f) == want: break
    f.stick(0, 0)
    return nl

def attach():
    import fast
    return Fast.attach(fast.DEFAULT_PORT)      # LT_PORT selects the worker

def stage_launch():
    f = Fast.launch(game=GAME, exe=EXE, ini=os.path.join(HERE, 'ptest.ini'))
    note('launch', True, pid=f.pid, boot_s=round(f.boot_seconds, 1), game=f.game)

def stage_newgame():
    f = attach()
    f.wait_frames(1000, timeout=90); shot(f, '00_title'); f.press("cross"); f.wait_frames(240)
    shot(f, '00_title_menu')
    f.press("up"); f.wait_frames(15); f.press("cross")
    f.wait_until(lambda: (f.press("cross", wait=False), f.wait_frames(45), f.player() > 0x08800000)[2], timeout=180, poll=0, desc="spawn")
    f.wait_frames(200); shot(f, '01_hub_newgame')
    note('new game -> hub', area(f) == HUB, area=area(f), pos=pos(f))

def stage_loadgame():
    """as stage_newgame, but the title menu's default entry: with a save on the memory stick that is Load (slot 1), so the game
    comes back with its saved progress (stage_newgame's "up" moves to New Game). shop_save.py restarts this way."""
    f = attach()
    f.wait_frames(1000, timeout=90); f.press("cross"); f.wait_frames(240); f.press("cross")
    f.wait_until(lambda: (f.press("cross", wait=False), f.wait_frames(45), f.player() > 0x08800000)[2], timeout=180, poll=0, desc="spawn")
    f.wait_frames(200)
    note('load game -> hub', area(f) == HUB, area=area(f), pos=pos(f))

def stage_info():
    f = attach(); note('info', True, area=area(f), pos=pos(f), next=hex(f.read_u32(NEXT_LEVEL)), menu=f.menu_depth())
    if len(sys.argv) > 2: shot(f, sys.argv[2])

def stage_todiner():
    f = attach()
    door = splines.find(os.path.join(ROOT, 'work/diner/build/bridge5/map.psc'), 'door_bridge')
    dx = door[0][0]; dz = (door[0][2] + door[2][2]) / 2
    f.teleport(dx - 0.45, 0.05, dz, hold=0.5); f.wait_frames(60); shot(f, '10_tip_edge')
    nl = walk_across(f, dx, dz, +1, MOS_A, '11_on_walkway')
    ok = wait_area(f, MOS_A, 150); shot(f, '12_mos_eisley_a')
    note('walkway -> Mos Eisley A', ok, next_level=nl, area=area(f))
    if not ok: return
    f.write_u32(NEXT_LEVEL, MOS_D); ok = wait_area(f, MOS_D, 150); shot(f, '13_mos_eisley_d')
    note('warp Mos Eisley D', ok, area=area(f))
    if not ok: return
    fin = splines.find(os.path.join(ROOT, 'work/diner/build/fr2/levels/episode_iv/moseisley_fr/moseisley_d/moseisley_d.psc'), 'door_finish_in')
    cx = sum(p[0] for p in fin[:4]) / 4; cz = sum(p[2] for p in fin[:4]) / 4; y = min(p[1] for p in fin[:4]) + 0.05
    ax = sum(p[0] for p in fin[4:]) / 4; az = sum(p[2] for p in fin[4:]) / 4
    bx, bz = 2 * cx - ax, 2 * cz - az
    f.teleport(bx, y, bz, hold=0.5); f.wait_frames(60)
    # walk toward the door's other side (as route.walk_toward)
    sys.path.insert(0, os.path.join(ROOT, 'work', 'diner', 'test', 'route'))
    dx_, dz_ = ax - bx, az - bz; n = (dx_ * dx_ + dz_ * dz_) ** 0.5
    best = None
    for sx, sy in ((1, 0), (-1, 0), (0, 1), (0, -1), (0.7, 0.7), (0.7, -0.7), (-0.7, 0.7), (-0.7, -0.7)):
        p0 = pos(f); f.walk(sx, sy, 6); p1 = pos(f)
        d = ((p1[0] - p0[0]) * dx_ + (p1[2] - p0[2]) * dz_) / n
        f.teleport(bx, y, bz, hold=0.2); f.wait_frames(5)
        if best is None or d > best[0]: best = (d, sx, sy)
    f.stick(best[1], best[2]); deadline = f.ticks() + 5 * fast.TICKS_PER_FRAME; nl = 0xffffffff
    while f.ticks() < deadline:
        f.wait_frames(4); nl = f.read_u32(NEXT_LEVEL)
        if nl != 0xffffffff: break
    f.stick(0, 0)
    note('Falcon door', nl != 0xffffffff, next_level=nl)
    ok = wait_area(f, DINER, 240)
    for i in range(3): shot(f, '14_diner_%d' % i); f.wait_frames(120)
    note('arrive Diner', ok, area=area(f), pos=pos(f))

def stage_tp():
    f = attach(); x, y, z = map(float, sys.argv[2:5]); f.teleport(x, y, z, hold=0.5); f.wait_frames(40)
    if len(sys.argv) > 5: shot(f, sys.argv[5])
    note('tp', True, area=area(f), pos=pos(f))

def stage_cross():
    """walk across a door plane: lt.py cross px pz sign axis want shotname"""
    f = attach(); px, pz = float(sys.argv[2]), float(sys.argv[3]); sign, axis, want = int(sys.argv[4]), int(sys.argv[5]), int(sys.argv[6])
    nl = walk_across(f, px, pz, sign, want, sys.argv[7], axis=axis)
    f.wait_frames(60); shot(f, sys.argv[7] + '_after')
    note('cross', True, next_level=nl, area=area(f), pos=pos(f), menu=f.menu_depth())

def stage_press():
    f = attach()
    for b in sys.argv[2].split(','): f.press(b); f.wait_frames(20)
    f.wait_frames(int(sys.argv[3]) if len(sys.argv) > 3 else 30)
    if len(sys.argv) > 4: shot(f, sys.argv[4])
    note('press ' + sys.argv[2], True, area=area(f), menu=f.menu_depth(), player=hex(f.player()))

def stage_waitarea():
    f = attach(); want = int(sys.argv[2]); ok = wait_area(f, want, float(sys.argv[3]), presses_max=int(sys.argv[5]) if len(sys.argv) > 5 else 3)
    if len(sys.argv) > 4: shot(f, sys.argv[4])
    note('wait area %d' % want, ok, area=area(f), pos=pos(f))

def stage_walk():
    f = attach(); sx, sy, n = float(sys.argv[2]), float(sys.argv[3]), int(sys.argv[4])
    p0 = pos(f); f.walk(sx, sy, n); f.wait_frames(10)
    if len(sys.argv) > 5: shot(f, sys.argv[5])
    note('walk', True, p0=p0, p1=pos(f), area=area(f))

def stage_kill():
    f = attach(); f.kill(); note('kill', True)

def stage_hold():
    """lt.py hold BTN FRAMES [shot]"""
    f = attach(); f.press(sys.argv[2], frames=int(sys.argv[3])); f.wait_frames(30)
    if len(sys.argv) > 4: shot(f, sys.argv[4])
    note('hold ' + sys.argv[2], True, area=area(f), pos=pos(f))

if __name__ == '__main__':
    try:
        globals()['stage_' + sys.argv[1]]()
    except HarnessError as e:
        note('harness error', False, err=str(e))
        try:
            f = attach(); st = f.call('cpu.status'); note('cpu', False, pc=hex(st.get('pc', 0)), stepping=st.get('stepping'))
        except Exception as e2: print('attach failed', e2)
