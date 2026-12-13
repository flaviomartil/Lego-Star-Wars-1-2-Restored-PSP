"""HUD icons of the player ships: loads each ship area and checks that the HUD model record of each player's icon is filled.
usage: SHOTDIR=dir python ship_icons.py [area name | area id] ...   default: podrace_a gunship_a dogfight_a"""
import os, sys, time
import emuclock as time   # game-time waits (see emuclock.py)
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', 'tools')); sys.path.insert(0, HERE)
import check_level_end as C, wincap
lt = C.lt; D = os.environ.get('SHOTDIR', '.'); bad = 0
for a in sys.argv[1:] or ['podrace_a', 'gunship_a', 'dogfight_a']:
    aid = int(a) if a.isdigit() else C.AREA[a]['id']
    f = C.start()
    try:
        f.write_u32(lt.NEXT_LEVEL, aid); ok = lt.wait_area(f, aid, 200, presses_max=0); time.sleep(4)
        rec = f.read_u32(f.read_u32(lt.CUR_AREA) + 0x1148); ents = f.read_u32(f.read_u32(0x25bec8) + 0x20)
        for k in range(2):
            p = f.read_u32(0x2498dc + 4 * k)
            if p < 0x08800000: print(a, 'P%d none' % (k + 1)); continue
            i = f.read_u32(p + 0xf20) >> 16; ic = f.read_u32(ents + i * 0x48 + 0x3c) >> 16; nm = C.cstr(f, f.read_u32(ents + i * 0x48 + 0xc), 40)
            r = [[f.read_u32(rec + (ic + j) * 16 + o) for o in (0, 4, 8)] for j in (0, 1)] if ic != 0xffff else None
            good = bool(r and r[0][2] and r[1][2]); bad += not good
            print(a, 'reached', ok, 'P%d' % (k + 1), i, nm, 'icon', hex(ic), 'record', r and [[hex(v) for v in q] for q in r], 'OK' if good else 'NO ICON', flush=True)
        wincap.grab(os.path.join(D, 'icon_%s.png' % a), 0.8)
    finally: __import__('killmine').killmine()      # the next C.start() waits until the port is free
print('RESULT', 'PASS' if not bad else 'FAIL (%d)' % bad)
