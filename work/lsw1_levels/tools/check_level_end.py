r"""Rigid in-game check of LSW1 level endings (ported LSW1 per-area code, src/lsw1_area_*.c). No screenshots.

Per case: new game -> warp to the level's last play area (NEXT_LEVEL) -> wait for area + player ->
  1. control: 15 s with nothing done, the area must not change (no false ending),
  2. trigger the REAL end condition through memory (object state, boss beaten, ...), never the ending itself,
  3. PASS when the game reaches the expected area (the level's status area) within the time limit.
One emulator, normal speed, no button presses in the level. Freeplay cases set the free play flag before the warp.

usage: tools\venv\Scripts\python.exe work\lsw1_levels\tools\check_level_end.py [case ...]   (default: all cases)
output: work\lsw1_levels\build\test\level_end.jsonl
"""
import json, os, struct, sys, time
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..'))
sys.path.insert(0, os.path.join(ROOT, 'work', 'lsw1_levels', 'build', 'test'))
import lt
import emuclock as time   # game-time waits (see emuclock.py); time.wall is the real clock
from fast import Fast

LOG = os.path.join(ROOT, 'work', 'lsw1_levels', 'build', 'test', 'level_end.jsonl')
man = json.load(open(os.path.join(ROOT, 'work', 'lsw1_levels', 'build', 'manifest.json')))
AREA = {a['name'].lower(): a for a in man['areas']}
LEVEL = {l['id']: l for l in man['levels']}
FREEPLAY = 0x0025c330


def log(**kw):
    kw['t'] = time.strftime('%H:%M:%S'); line = json.dumps(kw); print(line, flush=True); open(LOG, 'a').write(line + '\n')


def cstr(f, p, n=40):
    b = f.read(p, n); return b.split(b'\0')[0].decode('latin-1', 'replace')


def special(f, name):
    """named animated scene object of the current area (0x1a2704: list area+0x7f8, count +0x7fc, 200 B, +8 name*)"""
    area = f.read_u32(lt.CUR_AREA); L = f.read_u32(area + 0x7f8); n = f.read_u32(area + 0x7fc)
    for k in range(min(n, 2000)):
        e = L + k * 200
        if cstr(f, f.read_u32(e + 8)).lower() == name.lower(): return e
    return None


def set_special_done(f, name):
    e = special(f, name)
    if e is None: return 'no object %s' % name
    v = f.read_u32(e + 0x20); f.write_u32(e + 0x20, v | 0x100)
    return 'object %s at %x: +0x20 %04x -> %04x' % (name, e, v & 0xffff, (v | 0x100) & 0xffff)


CHARS, NCHARS, CSTRIDE = 0x0025c558, 0x0025de9c, 0xf68   # gp-0x6310 / gp-0x49cc, stride (0x1351f8)


def boss_beaten(f, type_id):
    """put the boss of LSW2 type id into the state the engine's own boss test 0x118644 reads as beaten:
    live char (+0x20c&1, +0x29b==0) with +0xf22 == id, +0xdcc bit 0x1000000 set, +0xf35 == 0"""
    base = f.read_u32(CHARS); n = f.read_u32(NCHARS)
    for k in range(min(n, 64)):
        c = base + k * CSTRIDE
        if not f.read_u32(c + 0x20c) & 1: continue
        if (f.read_u32(c + 0xf20) >> 16) & 0xffff != type_id: continue
        v = f.read_u32(c + 0xdcc); f.write_u32(c + 0xdcc, v | 0x1000000)
        w = f.read_u32(c + 0xf34); f.write_u32(c + 0xf34, w & 0xffff00ff)
        return 'char %d (type %d) at %x: +0xdcc %08x -> %08x' % (k, type_id, c, v, v | 0x1000000)
    return 'no char of type %d' % type_id


def cut_names(f):
    """cut names the current area has loaded (0x19e708: area+0x8b0, stride 0x100, count area+0x10a8)"""
    area = f.read_u32(lt.CUR_AREA); n = f.read_u32(area + 0x10a8)
    return [cstr(f, area + 0x8b0 + i * 0x100, 64) for i in range(min(n, 16))]


def cut_finished(f, name):
    """mark the area's in-area cut as played to its end (record +4 instance, +0x88 |= 0x1000, see 0x4b83c)"""
    area = f.read_u32(lt.CUR_AREA); n = f.read_u32(area + 0x10a8)
    for i in range(min(n, 16)):
        r = area + 0x8a8 + i * 0x100
        if cstr(f, r + 8, 64).lower() == name.lower():
            inst = f.read_u32(r + 4)
            if not inst: return 'cut %s has no instance' % name
            v = f.read_u32(inst + 0x88); f.write_u32(inst + 0x88, v | 0x1000)
            return 'cut %s finished (inst %x +0x88 %x)' % (name, inst, v | 0x1000)
    return 'no cut %s' % name


def char_flag(f, type_id, off, mask):
    base = f.read_u32(CHARS); n = f.read_u32(NCHARS)
    for k in range(min(n, 64)):
        c = base + k * CSTRIDE
        if f.read_u32(c + 0x20c) & 1 and (f.read_u32(c + 0xf20) >> 16) & 0xffff == type_id:
            return f.read_u32(c + off) & mask
    return None


def jango_fight(f, freeplay=False):
    """story: the intro cut ends -> our port sets JangoFight -> jango.scp makes him a baddie; then beat him"""
    note = [] if freeplay else [cut_finished(f, 'ep2_jango_intro')]
    t0 = time.time()
    while time.time() - t0 < 60 and not char_flag(f, 54, 0x208, 1): time.sleep(0.5)
    note.append('baddie after %ds: %s' % (time.time() - t0, bool(char_flag(f, 54, 0x208, 1))))
    time.sleep(3)
    note.append(boss_beaten(f, 54))
    return '; '.join(note)


def gizmo_unlock(f, name):
    """unlock an obstacle like the R2/R4 interface does: gizmo (area+0x250 ptr array, count +0x1cc, name inline)
    +0x8b bit 2 = locked (PSP DoorLocked 0x1b5c34)"""
    area = f.read_u32(lt.CUR_AREA); arr = f.read_u32(area + 0x250); n = f.read_u32(area + 0x1cc)
    for k in range(min(n, 500)):
        g = f.read_u32(arr + 4 * k)
        if cstr(f, g, 32).lower() == name.lower():
            w = f.read_u32(g + 0x88); b = (w >> 24) & 0xff
            if not b & 2: return 'gizmo %s at %x was not locked (+0x8b %02x)' % (name, g, b)
            f.write_u32(g + 0x88, w & ~(2 << 24))
            return 'gizmo %s at %x unlocked (+0x8b %02x -> %02x)' % (name, g, b, b & ~2)
    return 'no gizmo %s' % name


def lsw1_sym(name):
    """address of an LSW1 blob symbol (work/inject/out_lsw1/blob_symbols.txt; the older image_symbols.txt if that is missing)"""
    for q in (('work', 'inject', 'out_lsw1', 'blob_symbols.txt'), ('work', 'lsw1_levels', 'build', 'image_symbols.txt')):
        fn = os.path.join(ROOT, *q)
        if os.path.exists(fn):
            S = {l.split()[1]: int(l.split()[0], 16) for l in open(fn) if len(l.split()) == 2}
            if name in S: return S[name]
    raise KeyError(name)


def set_blob_var(sym, value):
    """set the script var whose handle the port keeps in blob symbol `sym` (value float at handle+0x28)"""
    def trig(f):
        h = f.read_u32(lsw1_sym(sym))
        if not h: return 'var handle %s not set' % sym
        f.write_u32(h + 0x28, struct.unpack('<I', struct.pack('<f', value))[0]); return 'var %s at %x = %s' % (sym, h, value)
    return trig


def all_done(f, names):
    return '; '.join(set_special_done(f, n) for n in names)


def maul_fight(f):
    """Maul_F: the fight's third stage (script variable 0x25c408 = 3), then Maul beaten"""
    h = f.read_u32(0x25c408)
    if not h: return 'no stage variable'
    f.write_u32(h + 0x28, struct.unpack('<I', struct.pack('<f', 3.0))[0]); time.sleep(1); return 'stage 3; ' + boss_beaten(f, 56)


def vader_duel(f):
    """Vader_C: both players put on one of the last rocks (platform numbers at 0x2c0650), as after the jumps -> the duel (door_fight,
    FinalFight = 1); then one of the two loses his last heart over and over"""
    ids = [x for x in struct.unpack('<10h', f.read(0x2c0650, 20)) if x != -1]; note = 'rocks %s' % ids
    base = f.read_u32(f.read_u32(0x25db14) + 0x68); h = f.read_u32(0x2c05d0); val = lambda: struct.unpack('<f', f.read(h + 0x28, 4))[0]
    for k in range(30):
        if not ids or val(): break
        x, y, z = struct.unpack('<3f', f.read(f.read_u32(base + ids[k % len(ids)] * 0x6c + 0x40) + 0x30, 12))
        for p in range(2):
            c = f.read_u32(0x2498dc + 4 * p)
            for n, v in enumerate((x + 0.1 * p, y + 0.6, z)): f.write_u32(c + 0x6c + 4 * n, struct.unpack('<I', struct.pack('<f', v))[0])
        time.sleep(1)
    note += ', duel variable %s after %d tries, arrived %d' % (val(), k, f.read(0x2c0664, 1)[0]); time.sleep(4)
    p = [f.read_u32(0x2498dc + 4 * k) for k in range(2)]
    hit = lsw1_sym('lsw1_test_hit')      # one real hit a frame through the engine's damage call (lsw1_flow.c), not a heart write
    for k in range(80):
        if lt.area(f) != AREA['l1vader_c']['id'] or f.read_u32(lt.NEXT_LEVEL) != 0xffffffff: break
        f.write_u32(lsw1_sym('lsw1_test_hit_by'), p[0]); f.write_u32(hit, p[1]); f.wait_frames(20)   # Obi-Wan hits Anakin
    return note + ', %d hits' % k


# case: area to warp to, trigger(f) -> note, expected end area name, time limit (s)
CASES = {
    'kashyyyk_d': dict(area='kashyyyk_d', trigger=lambda f: set_special_done(f, 'pod_a1'), want='kashyyyk_status', limit=240),
    'kashyyyk_d_fp': dict(area='kashyyyk_d', trigger=lambda f: set_special_done(f, 'pod_a1'), want='kashyyyk_status',
                          limit=120, freeplay=1),
    'kamino_e': dict(area='kamino_e', trigger=jango_fight, want='kamino_status', limit=300),
    'factory_g': dict(area='factory_g', trigger=lambda f: all_done(f, ['prison1', 'prison2', 'prison3', 'prison4']),
                      want='factory_status', limit=300),
    'factory_g_fp': dict(area='factory_g', trigger=lambda f: all_done(f, ['prison1', 'prison2', 'prison3', 'prison4']),
                         want='factory_status', limit=120, freeplay=1),
    'cruiser_f': dict(area='cruiser_f', trigger=lambda f: all_done(f, ['handle1', 'handle2']), want='cruiser_status', limit=300,
                      idle=3),  # spawn is next to the door back to 274; enemies can knock P1 through it
    'cruiser_f_fp': dict(area='cruiser_f', trigger=lambda f: all_done(f, ['handle1', 'handle2']), want='cruiser_status',
                         limit=120, freeplay=1),
    'grievous_a': dict(area='grievous_a', trigger=lambda f: boss_beaten(f, 55), want='grievous_status', limit=300),
    'grievous_a_fp': dict(area='grievous_a', trigger=lambda f: boss_beaten(f, 55), want='grievous_status', limit=120, freeplay=1),
    'temple_c': dict(area='temple_c', trigger=lambda f: all_done(f, ['force_end']), want='temple_status', limit=300),
    'temple_c_fp': dict(area='temple_c', trigger=lambda f: all_done(f, ['force_end']), want='temple_status', limit=120, freeplay=1),
    'gunship_b': dict(area='gunship_b', trigger=lambda f: all_done(f, ['cube_a1blow', 'cube_a2blow', 'cube_b1blow', 'cube_b2blow',
                      'cube_b3blow', 'cube_c1blow', 'cube_c2blow', 'cube_c3blow', 'cube_d1blow', 'cube_d2blow', 'cube_d3blow']),
                      want='gunship_status', limit=300),
    'l1bonus_a': dict(area='l1bonus_a', trigger=set_blob_var('ba_var', 1.0), want='l1bonus_status', limit=120),
    'l1bonus_a_fp': dict(area='l1bonus_a', trigger=set_blob_var('ba_var', 1.0), want='l1bonus_status', limit=120, freeplay=1),
    'maul_f': dict(area='l1maul_f', trigger=maul_fight, want='l1maul_status', limit=300),
    'maul_f_fp': dict(area='l1maul_f', trigger=maul_fight, want='l1maul_status', limit=120, freeplay=1),
    'dooku_c': dict(area='l1dooku_c', trigger=lambda f: boss_beaten(f, 98), want='l1dooku_status', limit=300),
    'dooku_c_fp': dict(area='l1dooku_c', trigger=lambda f: boss_beaten(f, 98), want='l1dooku_status', limit=200, freeplay=1),
    'vader_b': dict(area='l1vader_b', trigger=set_blob_var('vb_done', 1.0), want='l1vader_c', limit=60),
    'vader_c': dict(area='l1vader_c', trigger=vader_duel, want='l1vader_status', limit=300),
    'vader_c_fp': dict(area='l1vader_c', trigger=vader_duel, want='l1vader_status', limit=300, freeplay=1),
    'retake_g': dict(area='retake_g', trigger=lambda f: gizmo_unlock(f, 'R2_door_01'), want='retake_status', limit=300),
    'retake_g_fp': dict(area='retake_g', trigger=lambda f: gizmo_unlock(f, 'R2_door_01'), want='retake_status', limit=120, freeplay=1),
}


def port_free(port, limit=5.0):
    """wait until nothing listens on the debugger port any more (the emulator killmine just ended is really gone)"""
    import socket
    t0 = time.wall.time()
    while time.wall.time() - t0 < limit:
        try: socket.create_connection(('127.0.0.1', port), 0.2).close()
        except OSError: return True
        time.wall.sleep(0.05)
    return False


def start():
    for k in range(8):      # a relaunch right after a kill often stalls at pc 0x8000000: on a retry wait longer, try more
        time.bind(None); killed = __import__('killmine').killmine(); port_free(lt.fast.DEFAULT_PORT)
        if k or (killed and not lt.fast.MAC): time.wall.sleep(5)     # macOS: the old instance is gone once its port is closed
        try: os.remove(os.path.join(ROOT, 'PPSSPP', 'memstick', 'PSP', 'SYSTEM', 'FailedGraphicsBackends.txt'))   # written after one bad launch; makes every later launch fail
        except OSError: pass
        try:
            f = Fast.launch(game=lt.GAME, exe=lt.EXE, ini=os.path.join(lt.HERE, os.environ.get('PTEST_INI', 'ptest.ini')))
            t0 = time.wall.time(); last = None               # the loader sits at pc 0x8000000 for a while: wait until the CPU really runs
            while time.wall.time() - t0 < 40:
                st = f.call('cpu.status')
                if last is not None and st['ticks'] != last and st.get('pc') != 0x8000000: break
                last = st['ticks']; time.wall.sleep(0.1)
            f._last_tick = None
            time.bind(f)                                # from here on the test's seconds are game time (emuclock.py)
            lt.attach = lambda: f
            lt.stage_newgame()
            if lt.area(f) == lt.HUB: return f
        except Exception as e:
            log(event='launch failed', err=str(e)[:200])
    raise SystemExit('could not start the game 8 times')


def safe(f, pin=None):
    """Keep the idle players from being shot: hits knock them through the door they spawned at (cruiser_f -> cruiser_e)."""
    for k in range(2):
        p = f.read_u32(0x2498dc + 4 * k)
        if not 0x08800000 < p < 0x0c000000: continue
        f.write(p + 0xed0, struct.pack('<f', 5.0))
        if k == 0 and pin is not None:
            if not pin: pin.append(f.read(p + 0x6c, 12))
            elif f.read(p + 0x6c, 12) != pin[0]: f.write(p + 0x6c, pin[0])


def run(name, c):
    f = start()
    aid = AREA[c['area']]['id']; want = AREA[c['want']]['id']
    f.write_u32(lt.NEXT_LEVEL, aid)
    if not lt.wait_area(f, aid, 300, presses_max=0):
        log(case=name, result='PRECONDITION FAILED', now=lt.area(f)); return False
    # the area id is set early in a load; the load is over once NEXT_LEVEL is cleared (Cruiser_F: ~40 s later)
    t0 = time.time()
    while time.time() - t0 < 120 and f.read_u32(lt.NEXT_LEVEL) != 0xffffffff: time.sleep(0.5)
    if lt.area(f) != aid:
        log(case=name, result='PRECONDITION FAILED', why='load did not finish', now=lt.area(f)); return False
    # free play: the flag is set once the area is loaded (forcing it on a new save before the warp makes the loader
    # spin looking for a free-play party). This tests the ports' free-play branch, not a real free-play session.
    if c.get('freeplay'): f.write_u32(FREEPLAY, 1)
    f.wait_frames(60)
    t0 = time.time(); moved = None; pin = []
    while time.time() - t0 < c.get('idle', 15):
        safe(f, pin)
        if lt.area(f) != aid or f.read_u32(lt.NEXT_LEVEL) not in (0xffffffff, aid): moved = (lt.area(f), f.read_u32(lt.NEXT_LEVEL), round(time.time() - t0, 1)); break
        time.sleep(0.5)
    if moved is not None:
        log(case=name, result='FAIL', why='area changed with no trigger', now=moved); return False
    log(case=name, cuts=cut_names(f))
    note = c['trigger'](f)
    seen = []; t0 = time.time(); ok = False
    while time.time() - t0 < c['limit']:
        if lt.area(f) == aid: safe(f, pin)
        a = lt.area(f); nl = f.read_u32(lt.NEXT_LEVEL)
        if not seen or seen[-1] != (a, nl): seen.append((a, nl))
        if a == want: ok = True; break
        time.sleep(0.5)
    log(case=name, result='PASS' if ok else 'FAIL', trigger=note, want=want, seen=seen[:20], s=round(time.time() - t0))
    return ok


if __name__ == '__main__':
    todo = sys.argv[1:] or list(CASES)
    res = {}
    for n in todo:
        try: res[n] = run(n, CASES[n])
        except Exception as e:
            log(case=n, result='FAIL', why='exception (emulator hung?): %s' % str(e)[:200]); res[n] = False
    __import__('killmine').killmine()
    print('RESULT: %s  %s' % ('PASS' if all(res.values()) else 'FAIL', ' '.join('%s=%s' % (k, 'ok' if v else 'FAIL') for k, v in res.items())))
