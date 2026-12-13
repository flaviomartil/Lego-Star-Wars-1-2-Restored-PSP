"""Run test commands in parallel, one PPSSPP/debugger port per worker.

Usage:
  python tools/regress/run.py [--jobs N] [--port-base 45011] [--timeout 420] -- cmd [args] :: cmd2 ...
  python tools/regress/run.py --jobs 3 -- python sweep.py out.json :: python sweep_lsw2.py out2.json

Each command runs in its own process with LT_PORT set to a unique port. Output is captured to logs
and a per-check summary is printed at the end. Designed for the harness tools (fast.py/killmine.py)
which already key port and pid-list off LT_PORT.
"""
import argparse, os, signal, subprocess, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
LOGS = ROOT / "work" / "lsw1_levels" / "build" / "logs"
KILLMINE = ROOT / "tools" / "harness" / "killmine.py"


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


def normalize_cmd(cmdv):
    if cmdv and cmdv[0] in ("python", "python3"):
        return [sys.executable, *cmdv[1:]]
    return list(cmdv)


def is_pass(rc, ver):
    return rc == 0 and ver.upper().startswith("PASS")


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


def stop_job(proc, port):
    """Terminate the job's process tree and close any emulator owned on LT_PORT."""
    if proc.poll() is None:
        if os.name == "nt":
            subprocess.run(["taskkill", "/T", "/F", "/PID", str(proc.pid)], capture_output=True)
        else:
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except OSError:
                try:
                    proc.kill()
                except OSError:
                    pass
    try:
        rc = proc.wait(timeout=5)
    except subprocess.TimeoutExpired:
        proc.kill()
        rc = proc.wait()
    if KILLMINE.is_file():
        env = os.environ.copy()
        env["LT_PORT"] = str(port)
        subprocess.run([sys.executable, str(KILLMINE)], env=env, capture_output=True)
    return rc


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
    running = {}  # port -> (idx, proc, logf, path, t0, tag, cmdv)
    results = [None] * len(cmds)

    def launch(idx, cmdv):
        used = set(running)
        port = args.port_base
        while port in used:
            port += 1
        actual_cmd = normalize_cmd(cmdv)
        name = Path(cmdv[0]).stem
        extra = [a for a in cmdv[1:] if not a.startswith("-")][:2]
        tag = "_".join([name] + [Path(a).stem for a in extra])[:60]
        log = LOGS / f"regr_par_{idx}_{tag}.out"
        lf = open(log, "wb")
        env = os.environ.copy()
        env["LT_PORT"] = str(port)
        env.setdefault("PYTHONIOENCODING", "utf-8")
        popen_kwargs = dict(cwd=args.cwd, stdout=lf, stderr=subprocess.STDOUT, env=env)
        if os.name == "nt":
            popen_kwargs["creationflags"] = subprocess.CREATE_NEW_PROCESS_GROUP
        else:
            popen_kwargs["start_new_session"] = True
        proc = subprocess.Popen(actual_cmd, **popen_kwargs)
        running[port] = (idx, proc, lf, log, time.time(), tag, cmdv)
        print(f"START [{idx}] port={port} {' '.join(cmdv)}", flush=True)

    try:
        while pending or running:
            while pending and len(running) < max(1, args.jobs):
                idx, cmdv = pending.pop(0)
                launch(idx, cmdv)
            time.sleep(0.2)
            for port, (idx, proc, lf, log, t0, tag, cmdv) in list(running.items()):
                rc = proc.poll()
                timed_out = rc is None and (time.time() - t0) > args.timeout
                if timed_out:
                    rc = stop_job(proc, port)
                if rc is None:
                    continue
                lf.close()
                v = "TIMEOUT" if timed_out else verdict(log)
                dt = time.time() - t0
                results[idx] = dict(idx=idx, port=port, rc=rc, verdict=v, seconds=round(dt, 1), log=str(log), cmd=cmdv)
                print(f"DONE  [{idx}] port={port} rc={rc} {dt:.1f}s {v} :: {' '.join(cmdv)}", flush=True)
                del running[port]
    except KeyboardInterrupt:
        for port, (idx, proc, lf, log, t0, tag, cmdv) in list(running.items()):
            stop_job(proc, port)
            lf.close()
        return 130

    print("\nSUMMARY")
    bad = 0
    for r in results:
        ok = is_pass(r["rc"], r["verdict"])
        if not ok:
            bad += 1
        mark = "PASS" if ok else "FAIL"
        print(f"  [{r['idx']}] {mark} port={r['port']} {r['seconds']:>6}s  {r['verdict']}  :: {' '.join(r['cmd'])}")
    print(f"TOTAL {len(results)}  FAIL {bad}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
