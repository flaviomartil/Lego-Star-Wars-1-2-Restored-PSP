"""Issue #37: from Dexter's Diner back to the Mos Eisley Cantina through the pause menu.

The Diner's pause menu has "Mos Eisley Cantina" (LSW2 text 55) directly above the stock last entry (Quit), i.e. below
Wireless Lobby; it opens the confirm "Exit to Mos Eisley Cantina?" (menu 9), whose Yes loads the Cantina. Quit's own
confirm (the same menu 9) loads the Cantina too instead of the title screen (lsw1_pausediner.c).
Steps: new game, Diner by the pause entry; (1) pause, our entry, Yes -> Cantina (area 176), not the title (194), free roam
off; (2) the Cantina's pause shows "Dexter's Diner" again; back into the Diner; (3) pause, Quit, Yes -> Cantina.
usage: python pd_cantina.py"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', 'tools')); sys.path.insert(0, HERE)
import check_level_end as C
lt = C.lt
S = {l.split()[1]: int(l.split()[0], 16) for l in open(os.path.join(C.ROOT, 'work', 'inject', 'out_lsw1', 'blob_symbols.txt')) if len(l.split()) == 2}
CANTINA, DINER, TITLE = 176, 59, 194
TEXT = 0x36ef68                                    # text id -> string pointer
res = []


def check(name, ok, **kw):
    res.append(bool(ok)); print('%-34s %s %s' % (name, 'ok' if ok else 'WRONG', kw), flush=True)


def settled(want):
    f.wait_until(lambda: lt.area(f) in (want, TITLE) and f.read_u32(lt.NEXT_LEVEL) == 0xffffffff
                 and (lt.area(f) == TITLE or f.player() > 0x08800000), timeout=180, desc='area %d' % want)
    f.wait_frames(200)
    return lt.area(f)


def pause():
    f.press('start'); f.wait_frames(50)
    return f.read_u32(S['lsw1_pd_index']), f.read_u32(S['lsw1_pd_cantina'])


def choose(idx):                                    # from the top entry (Resume) down to idx, then Cross
    for _ in range(idx): f.press('down'); f.wait_frames(15)
    f.press('cross'); f.wait_frames(40)


def yes():                                          # the confirm: Yes is the upper entry
    f.press('up'); f.wait_frames(15); f.press('cross'); f.wait_frames(30)


def to_diner():
    idx, cant = pause()
    check('Cantina pause: Dexter\'s Diner entry', idx < 100 and cant == 0, index=idx, cantina=cant)
    choose(idx)
    return settled(DINER)


f = C.start()
try:
    a = to_diner(); check('into the Diner', a == DINER, area=a)
    idx, cant = pause()
    txt = C.cstr(f, f.read_u32(TEXT + 4 * 55), 40)
    check('Diner pause: Cantina entry', idx < 100 and cant == 1 and txt == 'Mos Eisley Cantina', index=idx, text=txt)
    choose(idx); yes()
    a = settled(CANTINA); check('entry -> Cantina, not the title', a == CANTINA, area=a)
    check('free roam off in the Cantina', f.read_u32(S['fr_active']) == 0, fr_active=f.read_u32(S['fr_active']))
    if a == CANTINA:
        a = to_diner(); check('into the Diner again', a == DINER, area=a)
        idx, cant = pause()
        choose(idx + 1); yes()                       # the stock last entry, Quit, directly below ours
        a = settled(CANTINA); check('Quit -> Cantina, not the title', a == CANTINA, area=a)
        check('free roam off again', f.read_u32(S['fr_active']) == 0, fr_active=f.read_u32(S['fr_active']))
finally:
    __import__('killmine').killmine()
print('RESULT: %s (%d of %d checks)' % ('PASS' if res and all(res) else 'FAIL', sum(res), len(res)))
