"""Emulated-time stand-in for the time module in the tests:  import emuclock as time

The tests were written for an emulator running near real time and wait / limit / measure in seconds (settle 5 s, load
within 60 s, no ending for 15 s, frames counted over 2 s). The PPSSPP 2.x headless runs the game many times faster
than that, so here a "second" is emulated time: SPEED (env LT_SPEED_REF, default 1.4) seconds of PSP time, the speed the
macOS regression ran the game at with the 1.20.4 software-rendered emulator. A check then covers the same game time as
before, however fast (or loaded) the host is, and fps = game frames per such second is the same measure, without the
host's speed in it.

Bound to the test's emulator by check_level_end.start() (bind(f)). Unbound, or with an emulator that does not report
emulated time (the 1.20.4 build: cpu.status has no "us"), it is the real clock. Everything else (strftime, ...) is the
time module's own; `wall` is the real time module for host-side waits (launch, ports).
"""
import os
import time as wall

SPEED = float(os.environ.get('LT_SPEED_REF', '1.4'))
_f = None


def bind(f):
    """use emulator f's clock (None: the real clock again); returns True if f reports emulated time"""
    global _f
    _f = None
    if f is not None and 'us' in f.call('cpu.status'):
        _f = f
        f.clock = __import__(__name__)
    return _f is not None


def bound():
    return _f is not None


def _now(st=None):
    return (st or _f.call('cpu.status'))['us'] / 1e6 / SPEED


def _gone(e):
    """after a failed clock call: True (and unbound) if the emulator has gone, e.g. killed by the test just before"""
    global _f
    for _ in range(20):
        if _f is None or not _f.alive():
            _f = None
            return True
        wall.sleep(0.05)
    return False


def _live():
    """the bound emulator, or None once it is gone (a test that ends its emulator and then waits waits on the real clock)"""
    global _f
    if _f is not None and not _f.alive():
        _f = None
    return _f


def time():
    if _live() is None:
        return wall.time()
    try:
        return _now()
    except Exception as e:
        if _gone(e):
            return wall.time()
        raise


def sleep(secs):
    """let `secs` pass on the emulated clock; the emulator's own crash checks (dead, CPU stopped, stuck) run while waiting"""
    if _live() is None:
        return wall.sleep(secs)
    f = _f
    try:
        end = _now() + secs
    except Exception as e:
        if _gone(e):
            return wall.sleep(secs)
        raise
    while True:
        st = f.call('cpu.status')
        f.check(st)
        left = end - _now(st)
        if left <= 0:
            return
        wall.sleep(min(0.005, left * SPEED / 20))     # the game runs ~20x real time: re-ask a little before it is due


def __getattr__(name):
    return getattr(wall, name)
