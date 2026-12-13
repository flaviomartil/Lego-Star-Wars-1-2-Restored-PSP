"""Run test commands in parallel, one PPSSPP/debugger port per worker.

Usage:
  python tools/regress/run.py [--jobs N] [--port-base 45011] [--timeout 420] -- cmd [args] :: cmd2 ...
  python tools/regress/run.py --jobs 3 -- python sweep.py out.json :: python sweep_lsw2.py out2.json

Each command runs in its own process with LT_PORT set to a unique port. Output is captured to logs
and a per-check summary is printed at the end. Designed for the harness tools (fast.py/killmine.py)
which already key port and pid-list off LT_PORT.
"""
import argparse, os, subprocess, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
LOGS = ROOT / "work" / "lsw1_levels" / "build" / "logs"


def split_cmds(argv):
    cmds, cur = [], []
    for a in argv:
        if a == "::":
            if cur:
                cmds.append(cur); cur = []
        else:
            cur.append(a)
    if cur:
        cmds.append(cur)
    return cmds


def verdict(path):
    try:
        text = path.read_text(errors="ignore")
    except OSError:
        return "NOLOG"
    lines = [l.strip() for l in text.splitlines() if l.strip()]
    for line in reversed(lines):
        up = line.upper()
        if up.startswith("RESULT "):
            return line.split(None, 1)[1].strip()
        if "RESULT" in up and ("PASS" in up or "FAIL" in up):
            return line[line.upper().find("RESULT"):].strip()
    for line in reversed(lines[-20:]):
        up = line.upper()
        if "TRACEBACK" in up or up.startswith("EXC ") or " EXC " in up:
            return "EXC"
        if "WRONG" in up:
            return "WRONG"
    return "UNKNOWN"


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--jobs", type=int, default=1)
    ap.add_argument("--port-base", type=int, default=45011)
    ap.add_argument("--timeout", type=int, default=420)
    ap.add_argument("--cwd", default=str(ROOT / "work" / "lsw1_levels" / "build" / "test"))
    ap.add_argument("cmd", nargs=argparse.REMAINDER)
    args = ap.parse_args(argv)
    cmd = list(args.cmd)
    if cmd and cmd[0] == "--":
        cmd = cmd[1:]
    cmds = split_cmds(cmd)
    if not cmds:
        ap.error("no commands given (separate commands with ::)")

    LOGS.mkdir(parents=True, exist_ok=True)
    pending = list(enumerate(cmds))
    running = {}  # port -> (idx, proc, logf, path, t0, name)
    results = [None] * len(cmds)

    def launch(idx, cmdv):
        port = args.port_base + (len(running) % max(1, args.jobs))
        # find a free port slot
        used = set(running)
        port = args.port_base
        while port in used:
            port += 1
        name = Path(cmdv[0]).stem
        # include a distinguishing arg when same script runs with different args
        extra = [a for a in cmdv[1:] if not a.startswith("-")][:2]
        tag = "_".join([name] + [Path(a).stem for a in extra])[:60]
        log = LOGS / f"regr_par_{idx}_{tag}.out"
        lf = open(log, "wb")
        env = os.environ.copy()
        env["LT_PORT"] = str(port)
        env.setdefault("PYTHONIOENCODING", "utf-8")
        proc = subprocess.Popen(cmdv, cwd=args.cwd, stdout=lf, stderr=subprocess.STDOUT, env=env)
        running[port] = (idx, proc, lf, log, time.time(), tag, cmdv)
        print(f"START [{idx}] port={port} {' '.join(cmdv)}", flush=True)

    while pending or running:
        while pending and len(running) < max(1, args.jobs):
            idx, cmdv = pending.pop(0)
            launch(idx, cmdv)
        time.sleep(0.2)
        for port, (idx, proc, lf, log, t0, tag, cmdv) in list(running.items()):
            rc = proc.poll()
            timed_out = rc is None and (time.time() - t0) > args.timeout
            if timed_out:
                proc.kill()
                rc = proc.wait()
            if rc is None:
                continue
            lf.close()
            v = "TIMEOUT" if timed_out else verdict(log)
            dt = time.time() - t0
            results[idx] = dict(idx=idx, port=port, rc=rc, verdict=v, seconds=round(dt, 1), log=str(log), cmd=cmdv)
            print(f"DONE  [{idx}] port={port} rc={rc} {dt:.1f}s {v} :: {' '.join(cmdv)}", flush=True)
            del running[port]

    print("\nSUMMARY")
    bad = 0
    for r in results:
        ok = r["rc"] == 0 and ("PASS" in r["verdict"].upper() or r["verdict"] in ("UNKNOWN",))
        if not ok:
            bad += 1
        mark = "PASS" if ok else "FAIL"
        print(f"  [{r['idx']}] {mark} port={r['port']} {r['seconds']:>6}s  {r['verdict']}  :: {' '.join(r['cmd'])}")
    print(f"TOTAL {len(results)}  FAIL {bad}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
