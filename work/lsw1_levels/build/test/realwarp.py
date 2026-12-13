"""realwarp.py AREA LEVEL [runs]: hub -> AREA after the game's own party set-up 0x117b20(c1, c2, level, area, 0), called on the game
thread (stop at the door tick's frame call, run the function, put the registers back), as the hub door's menu does."""
import os, sys, time, json
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'tools'))
import check_level_end as C
lt = C.lt; B = 0x08804000; aid, lev = int(sys.argv[1]), int(sys.argv[2]) if len(sys.argv) > 2 else -1; FR = 0x1ed0dc    # called every frame from the main loop (0xf5514); 0x66580 (before) runs only when area +0x12c->+4 has bit 8 (LSW2's hub, not the LSW1 Diner a new game starts in now)
for k in range(int(sys.argv[3]) if len(sys.argv) > 3 else 2):
    f = C.start(); f.ws.settimeout(20)
    def tx(ev, **p): f.ws.send(json.dumps(dict(p, event=ev, ticket=ev)))
    def rx(ev):
        while True:
            m = json.loads(f.ws.recv())
            if m.get('event') == 'error': raise RuntimeError(m)
            if m.get('event') == ev: return m
    def req(ev, **p): tx(ev, **p); return rx(ev)
    def regs(): c = req('cpu.getAllRegs')['categories'][0]; return dict(zip(c['registerNames'], c['uintValues']))
    def setr(n, v): req('cpu.setReg', name=n, value=v)
    if lev < 0: lev = f.read(0x24c15c + aid * 0x80 + 0x28, 1)[0]; print('level', lev, flush=True)
    r = '?'; t0 = f.ticks()
    try:
        req('cpu.breakpoint.add', address=B + FR, enabled=True); rx('cpu.stepping'); R = regs()
        req('cpu.breakpoint.remove', address=B + FR)
        RET = R['ra']; req('cpu.breakpoint.add', address=RET, enabled=True)
        for n, v in (('a0', 0x12), ('a1', 0xca), ('a2', lev), ('a3', aid), ('t0', 1), ('pc', B + 0x117b20)): setr(n, v)
        tx('cpu.resume'); rx('cpu.stepping'); Q = regs(); assert Q['pc'] == RET, hex(Q['pc'])
        req('cpu.breakpoint.remove', address=RET)
        for n, v in R.items():
            if n not in ('zero', 'pc') and Q.get(n) != v: setr(n, v)
        setr('pc', B + FR); tx('cpu.resume'); rx('cpu.resume'); f.crashed = None
        print('party list', [hex(f.read_u32(0x381a70 + 4 * i)) for i in range(8)], flush=True)
        f.write_u32(lt.NEXT_LEVEL, aid); t0 = f.ticks(); r = 'NOT LOADED'
        while f.ticks() - t0 < 80 * lt.fast.TICKS_PER_FRAME:
            if lt.area(f) == aid and f.read_u32(lt.NEXT_LEVEL) == 0xffffffff and f.player() > 0x08800000: f.wait_frames(360); r = 'OK player %x now %d' % (f.player(), lt.area(f)); break
            f.wait_frames(24)
    except Exception as e:
        r = 'FAIL ' + type(e).__name__ + ' ' + str(e)[:120]
        dt = ((f.ticks() - t0) / lt.fast.TICKS_PER_FRAME) if ('f' in locals() and 't0' in locals()) else 0
        print('RUN', k, aid, r, '%.0fs' % dt, flush=True)
__import__('killmine').killmine()
