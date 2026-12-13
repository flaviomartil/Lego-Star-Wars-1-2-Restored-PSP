"""True Jedi targets of Maul, Dooku and Vader: LSW1's own levels 50-52 (entered from the Diner) have LSW1's targets,
LSW2's own 29-31 (the Cantina) keep LSW2's."""
import os, sys, struct, time
import emuclock as time   # game-time waits (see emuclock.py)
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, '..', '..', 'tools')); sys.path.insert(0, HERE)
import check_level_end as C
lt = C.lt; f = C.start()
SY = [l.split() for l in open(os.path.join(C.ROOT, 'work', 'inject', 'out_lsw1', 'blob_symbols.txt')) if len(l.split()) == 2]
fd = [int(a, 16) for a, n in SY if n == 'from_diner']; print('from_diner', [hex(x) for x in fd]); assert len(fd) == 1
WANT = {50: (25010, 42840), 51: (3000, 4500), 52: (14000, 18000)}; bad = 0
AREA = {50: 304, 51: 311, 52: 316, 29: 178, 30: 185, 31: 190}     # first playable area of each
try:
    for lvl, diner in ((50, True), (51, True), (52, True), (29, False), (30, False), (31, False)):
        area = AREA[lvl]
        if True:
            f.write_u32(lt.NEXT_LEVEL, 176); t0 = time.time()
            while time.time() - t0 < 60 and not (lt.area(f) == 176 and f.read_u32(lt.NEXT_LEVEL) == 0xffffffff): time.sleep(.4)
            time.sleep(2)
            f.write_u32(fd[0], 0xffffffff)     # -1: not entered through a Diner door
            f.write_u32(lt.NEXT_LEVEL, area); t0 = time.time()
            while time.time() - t0 < 60 and not (lt.area(f) == area and f.read_u32(lt.NEXT_LEVEL) == 0xffffffff): time.sleep(.4)
            time.sleep(2); rec = f.read_u32(f.read_u32(lt.CUR_AREA) + 0x130); got = struct.unpack('<2I', f.read(rec + 0x30, 8))
            ok = got == (WANT[lvl] if diner else (10000, 20000)); bad += not ok
            print('level', lvl, 'area', area, 'now', lt.area(f), 'Diner' if diner else 'Cantina', got, 'OK' if ok else 'WRONG')
    print('RESULT', 'PASS' if not bad else 'FAIL')
finally: __import__('killmine').killmine()
