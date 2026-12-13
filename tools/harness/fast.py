"""fast.py - low-latency PPSSPP test harness (importable API + CLI).  See FAST.md.

Run with tools\\venv\\Scripts\\python.exe.  Requires: websocket-client, pillow, pywin32.

Differences to coop.py: one persistent WebSocket per instance (no python/PowerShell spawn per
command), in-process Win32 PrintWindow capture, emulated-time waits (CPU tick counter) instead
of wall-clock sleeps, save states through the window's menu commands, crash detection inside
every wait.

Python:
    from fast import Fast
    f = Fast.launch()                  # own instance, PPSSPP_fast copy, port 45011
    f = Fast.attach(port=45011)        # or attach to a running one
    f.press("cross"); f.teleport(1, 2, 3); f.shot("a.png"); f.save_state("hub"); f.load_state("hub")
CLI:  fast.py -h
"""
import base64, ctypes, json, os, shutil, socket, struct, subprocess, sys, time
import killmine

import websocket

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
HDIR = os.path.join(ROOT, "work", "harness")
FAST_DIR = os.path.join(HDIR, "PPSSPP_fast")          # private PPSSPP copy (renamed exe, own memstick)
STATES = os.path.join(HDIR, "states")
SHOTS = os.path.join(HDIR, "shots")
SYMBOLS = os.path.join(ROOT, "work", "inject", "out_bh_test", "blob_symbols.txt")
DEFAULT_GAME = os.path.join(ROOT, "work", "testgame", "LSW2_BH")
DEFAULT_PORT = int(os.environ.get("LT_PORT", "45011"))   # LT_PORT: one port per parallel worker
BASE = 0x08804000                                       # module base: Ghidra address + BASE
A_FLAG, A_PLAYER, A_MENU = 0x25c324, 0x25c0fc, 0x25b988  # BH flag / player-1 char ptr / menu depth
TICKS_PER_FRAME = 222_000_000 / 60                      # PSP CPU ticks (222 MHz) per 60 Hz frame

# Win32 menu command ids of PPSSPP 1.20.x (enumerated from the live menu)
CMD_SAVE_STATE, CMD_LOAD_STATE, CMD_SLOT0 = 40034, 40035, 45000
UNTHROTTLE_POS = (0.432, 0.928)   # invisible on-screen fast-forward button, fraction of client size

MAC = sys.platform == "darwin"
# macOS: the windowless PPSSPP 1.20.4 built from source with tools/ppsspp/ppsspp_1.20.4_lsw.patch (--memstick, --strict-mem, debugger pause race).
# It runs unthrottled, starts with the CPU stopped (resumed in launch) and has no window, menu or screenshot.
MAC_EXE = os.environ.get("PPSSPP_HEADLESS") or os.path.expanduser("~/dev/ppsspp-1.20.4/build/PPSSPPHeadless")
MAC_MS = os.path.join(ROOT, "work", "testgame", "_memstick")     # one memory stick per port (git-ignored folder)
# PPSSPP_WINDOW=1: the windowed PPSSPPSDL (the renderer players use: Vulkan on Metal), normal speed, with a private HOME so
# its settings and saves (HOME/.config/ppsspp) are the test's own; settings from PPSSPP_INI (default build/test/pmac.ini).
MAC_SDL = os.environ.get("PPSSPP_SDL") or os.path.expanduser("~/dev/ppsspp-1.20.4/build/PPSSPPSDL.app/Contents/MacOS/PPSSPPSDL")
if MAC:
    _user32 = _gdi32 = None
else:
    _user32 = ctypes.windll.user32
    _gdi32 = ctypes.windll.gdi32
    try:
        _user32.SetProcessDPIAware()
    except Exception:
        pass


class HarnessError(RuntimeError):
    pass


class Crash(HarnessError):
    pass


class Timeout(HarnessError):
    pass


def f2u(x):
    return struct.unpack("<I", struct.pack("<f", float(x)))[0]


def u2f(v):
    return struct.unpack("<f", struct.pack("<I", v & 0xffffffff))[0]


def symbol(name, path=SYMBOLS):
    """Ghidra address of a blob symbol (re-read each call: it moves between builds)."""
    for line in open(path):
        p = line.split()
        if len(p) == 2 and p[1] == name:
            return int(p[0], 16)
    raise KeyError(name)


class Fast:
    def __init__(self, port=DEFAULT_PORT, pid=None, proc=None, hwnd=None, memstick=None):
        self.port, self.pid, self.proc, self._hwnd = port, pid, proc, hwnd
        self._memstick_arg = memstick
        self.memstick = memstick or os.path.join(FAST_DIR, "memstick")
        self.ticket = 0
        self.events = []          # unexpected events seen
        self.crashed = None
        self.pausing = False
        self.buttons = {}
        self.fast_on = False
        self._win_ok, self._win_checked = None, 0
        self.shot_method = "auto"
        self.fast_ok = None       # None = unknown, True/False after the first measurement
        self.game = None
        self._last_tick = None
        self.clock = None         # a time-module-like clock for game-time waits (teleport hold, wait_until); None = real time
        self._connect()

    # ---------------------------------------------------------------- connection
    def _connect(self):
        self.ws = websocket.create_connection(
            f"ws://127.0.0.1:{self.port}/debugger", timeout=10,
            sockopt=((socket.IPPROTO_TCP, socket.TCP_NODELAY, 1),))
        st = self.call("game.status")
        self.game = st.get("game")
        if self.pid is None:
            self.pid = pid_of_port(self.port)
        if self._memstick_arg is None and self.pid:       # memstick of the exe this instance runs from
            exe = exe_of_pid(self.pid)
            if exe and os.path.isdir(os.path.join(os.path.dirname(exe), "memstick")):
                self.memstick = os.path.join(os.path.dirname(exe), "memstick")

    @classmethod
    def attach(cls, port=DEFAULT_PORT, **kw):
        return cls(port=port, **kw)

    @classmethod
    def launch(cls, game=None, port=DEFAULT_PORT, state=None, timeout=60, exe=None, ini="pfast.ini"):
        """Start a private instance (PPSSPP_fast copy).  state= name of a saved state to boot straight into."""
        if MAC:
            return cls._launch_mac(game, port, state, timeout, exe)
        exe = exe or next(p for p in (os.path.join(FAST_DIR, "PPSSPPFast64.exe"),
                                      os.path.join(FAST_DIR, "PPSSPPWindows64.exe")) if os.path.exists(p))
        args = [exe, "--appendconfig=" + os.path.join(HDIR, ini), "--windowed"]
        if state:
            args.append("--state=" + state_path(state))
        args.append(game or DEFAULT_GAME)
        t0 = time.time()
        proc = subprocess.Popen(args, cwd=os.path.dirname(exe)); killmine.own(proc.pid)
        end = t0 + timeout
        while time.time() < end:
            if proc.poll() is not None:
                raise HarnessError("PPSSPP exited during launch")
            try:
                s = socket.create_connection(("127.0.0.1", port), 0.2)
                s.close()
                break
            except OSError:
                time.sleep(0.05)
        else:
            raise Timeout("debugger port did not open")
        self = cls(port=port, pid=proc.pid, proc=proc)
        os.makedirs(STATES, exist_ok=True)
        snap = os.path.join(STATES, f"_launch_{port}.symbols")
        if os.path.exists(SYMBOLS):
            shutil.copyfile(SYMBOLS, snap)      # NB: taken right after spawn; EBOOT is read at boot
            self._sym = snap
        while time.time() < end and not (self.game and self.game.get("id")):
            time.sleep(0.05)
            self.game = self.call("game.status").get("game")
        self.boot_seconds = time.time() - t0
        return self

    @classmethod
    def _launch_mac(cls, game, port, state, timeout, exe):
        """Headless instance: own debugger port and memory stick; strict memory (a bad access stops the CPU with its pc,
        PPSSPP has no fault handler on Apple Silicon, so with fast memory the whole emulator would crash instead)."""
        ms = os.path.join(MAC_MS, str(port)); os.makedirs(ms, exist_ok=True)
        if os.environ.get("PPSSPP_WINDOW"):
            return cls._launch_mac_window(game, port, timeout, ms)
        exe = exe if exe and os.path.exists(exe) and "Headless" in os.path.basename(exe) else MAC_EXE
        args = [exe, game or DEFAULT_GAME, f"--debugger={port}", "--graphics=" + os.environ.get("PPSSPP_GRAPHICS", "software"),
                "--memstick=" + ms, "--timeout=" + os.environ.get("PPSSPP_TIMEOUT", "86400")]
        strict = not os.environ.get("PPSSPP_LOOSE_MEM")
        if headless_v2(exe):
            # PPSSPP 2.x (tools/ppsspp/ppsspp_2.0_lsw.patch): settings through an appended ini instead of patched flags.
            # Strict memory: a bad game access stops the core (memread/memwrite=break); 2.x catches it with fast memory too, through
            # its fault handler on Apple Silicon: the run ends with "LSW headless loop end: ... break memory.exception pc ..." in
            # headless.log (the 1.20.4 --strict-mem JIT let a plain lw from 0x0c000010 run on). Fast memory is the default because
            # 2.0's ARM64 JIT crashes the host in some areas with it off (PPSSPP_SLOWMEM=1 for the checked accesses anyway).
            # PPSSPP_FRAMESKIP=N: draw 1 frame in N+1 (unthrottled, so only the drawing is skipped: display lists, block transfers,
            # GE timing and so the game's RAM are the same; only VRAM pictures are older).
            ini = os.path.join(ms, "lsw_headless.ini")
            with open(ini, "w") as fh:
                fh.write("[General]\nIgnoreBadMemAccess = %s\n[CPU]\nFastMemoryAccess = %s\n[Graphics]\nFrameSkip = %d\nAutoFrameSkip = False\n"
                         % ("True" if os.environ.get("PPSSPP_BADMEM") == "log" or not strict else "False",
                            "False" if os.environ.get("PPSSPP_SLOWMEM") else "True", int(os.environ.get("PPSSPP_FRAMESKIP") or 0)))
            args.append("--appendconfig=" + ini)
            args[2] = f"--debugger-run={port}"      # 2.x --debugger halts at the entry point and announces it with cpu.stepping
            if strict:   # PPSSPP_BADMEM=log: log the bad access (pc, address, MIPS stack) to headless.log and let the game run on
                act = os.environ.get("PPSSPP_BADMEM", "break")
                args += ["--memread=" + act, "--memwrite=" + act]
            if os.environ.get("PPSSPP_LOG"):
                args.append("--log")
            if os.environ.get("PPSSPP_CPU") in ("ir", "interp"):
                args.append("--cpu=" + ("ir" if os.environ["PPSSPP_CPU"] == "ir" else "interpreter"))
        else:
            if strict:
                args.append("--strict-mem")
            if os.environ.get("PPSSPP_LOG"):                        # full emulator log into <memstick>/headless.log
                args.append("-l")
            if os.environ.get("PPSSPP_CPU") in ("ir", "interp"):    # the JIT does not check stack-pointer accesses even then
                args.append("--ir" if os.environ["PPSSPP_CPU"] == "ir" else "-i")
        args += os.environ.get("PPSSPP_ARGS", "").split()        # extra emulator options, e.g. "--realtime --speed=200" (2.x)
        if state:
            args.append("--state=" + state_path(state))
        t0 = time.time()
        log = open(os.environ.get("LT_EMU_LOG") or os.path.join(ms, "headless.log"), "a" if os.environ.get("LT_EMU_LOG") else "w")
        log.write("=== %s launch %s\n" % (time.strftime("%H:%M:%S"), " ".join(args[1:]))); log.flush()   # LT_EMU_LOG: one log for a whole run
        env = dict(os.environ)
        if os.environ.get("PPSSPP_BADMEM") == "log":
            env.setdefault("LSW_BAD_ACCESS_LIMIT", "100000000")   # 2.x halts after 1000 ignored accesses a frame; 1.20.4 had no limit
        proc = subprocess.Popen(args, stdout=log, stderr=subprocess.STDOUT, env=env); killmine.own(proc.pid)
        end = t0 + timeout
        while time.time() < end:
            if proc.poll() is not None:
                raise HarnessError("PPSSPP exited during launch")
            try:
                s = socket.create_connection(("127.0.0.1", port), 0.2); s.close(); break
            except OSError:
                time.sleep(0.05)
        else:
            raise Timeout("debugger port did not open")
        self = cls(port=port, pid=proc.pid, proc=proc, memstick=ms)
        self.fast_ok, self.fast_on = True, True       # always unthrottled
        if os.path.exists(SYMBOLS):
            os.makedirs(STATES, exist_ok=True)
            snap = os.path.join(STATES, f"_launch_{port}.symbols"); shutil.copyfile(SYMBOLS, snap); self._sym = snap
        self._send("cpu.resume", {})                  # headless starts stopped; its answer is a ticketless cpu.resume event
        self.boot_seconds = time.time() - t0
        return self

    @classmethod
    def _launch_mac_window(cls, game, port, timeout, ms):
        home = os.path.join(ms, "home"); os.makedirs(home, exist_ok=True)
        ini = os.environ.get("PPSSPP_INI") or os.path.join(ROOT, "work", "lsw1_levels", "build", "test", "pmac.ini")
        t0 = time.time()
        log = open(os.path.join(ms, "window.log"), "w")
        proc = subprocess.Popen([MAC_SDL, "--appendconfig=" + ini, game or DEFAULT_GAME], stdout=log, stderr=subprocess.STDOUT,
                                env=dict(os.environ, HOME=home)); killmine.own(proc.pid)
        end = t0 + timeout
        while time.time() < end:
            if proc.poll() is not None:
                raise HarnessError("PPSSPP exited during launch")
            try:
                s = socket.create_connection(("127.0.0.1", port), 0.2); s.close(); break
            except OSError:
                time.sleep(0.1)
        else:
            raise Timeout("debugger port did not open")
        self = cls(port=port, pid=proc.pid, proc=proc, memstick=os.path.join(home, ".config", "ppsspp"))
        self.windowed = True; self.fast_ok = False
        if os.path.exists(SYMBOLS):
            os.makedirs(STATES, exist_ok=True)
            snap = os.path.join(STATES, f"_launch_{port}.symbols"); shutil.copyfile(SYMBOLS, snap); self._sym = snap
        while time.time() < end and not (self.game and self.game.get("id")):
            time.sleep(0.1); self.game = self.call("game.status").get("game")
        self.boot_seconds = time.time() - t0
        return self

    def alive(self):
        if self.proc is not None:
            return self.proc.poll() is None
        if self.pid and MAC:
            try:
                os.kill(self.pid, 0); return True
            except OSError:
                return False
        if self.pid:
            h = ctypes.windll.kernel32.OpenProcess(0x100000, False, self.pid)  # SYNCHRONIZE
            if not h:
                return False
            r = ctypes.windll.kernel32.WaitForSingleObject(h, 0)
            ctypes.windll.kernel32.CloseHandle(h)
            return r != 0
        return True

    def kill(self):
        """Close only an instance we own (never call this on someone else's client)."""
        if self.pid and MAC:
            try:
                os.kill(self.pid, 9)
            except OSError:
                pass
        elif self.pid:
            subprocess.run(["taskkill", "/PID", str(self.pid), "/F"], capture_output=True)

    # ---------------------------------------------------------------- RPC
    def _note(self, msg):
        ev = msg.get("event", "")
        if ev in ("cpu.exception", "memory.exception", "cpu.assert", "game.quit", "savestate.crash"):
            self.crashed = f"{ev}: {json.dumps(msg)[:300]}"
        elif ev == "cpu.stepping" and not self.pausing:
            self.crashed = f"CPU stopped (crash/breakpoint): {json.dumps(msg)[:300]}"
        if ev not in ("log", "cpu.resume", "game.resume", "game.pause"):
            self.events.append(msg)

    def _send(self, ev, params):
        self.ticket += 1
        t = str(self.ticket)
        self.ws.send(json.dumps(dict(params, event=ev, ticket=t)))
        return t

    def _recv_for(self, tickets):
        got = {}
        while len(got) < len(tickets):
            try:
                msg = json.loads(self.ws.recv())
            except websocket.WebSocketTimeoutException:
                raise Timeout("debugger did not answer (emulator hung?)")
            except (websocket.WebSocketException, OSError) as e:
                raise Crash(f"debugger connection lost ({e}); alive={self.alive()}{self._log_end()}")
            t = msg.get("ticket")
            if t in tickets:
                if msg.get("event") == "error":
                    raise HarnessError(f"{msg.get('message')}")
                got[t] = msg
            else:
                self._note(msg)
        return [got[t] for t in tickets]

    def _log_end(self):
        """why a headless emulator stopped, from the last line of its log (macOS)"""
        try:
            time.sleep(0.2)
            ends = [l.strip() for l in open(os.environ.get("LT_EMU_LOG") or os.path.join(self.memstick, "headless.log"), errors="replace")
                    if "loop end" in l]
            return "; " + ends[-1] if ends else ""
        except OSError:
            return ""

    def call(self, ev, **params):
        return self._recv_for([self._send(ev, params)])[0]

    def call_many(self, reqs):
        """Pipeline several (event, params) requests in one round trip."""
        ts = [self._send(ev, p) for ev, p in reqs]
        return self._recv_for(ts)

    # ---------------------------------------------------------------- memory (Ghidra addresses)
    @staticmethod
    def va(a):
        return a + BASE if a < 0x01000000 else a

    def read_u32(self, a):
        return self.call("memory.read_u32", address=self.va(a))["value"] & 0xffffffff

    def read_u32s(self, addrs):
        return [r["value"] & 0xffffffff for r in
                self.call_many([("memory.read_u32", dict(address=self.va(a))) for a in addrs])]

    def read_f32(self, a):
        return u2f(self.read_u32(a))

    def read(self, a, n):
        return base64.b64decode(self.call("memory.read", address=self.va(a), size=n)["base64"])

    def write_u32(self, a, v):
        self.call("memory.write_u32", address=self.va(a), value=v & 0xffffffff)

    def write(self, a, data):
        self.call("memory.write", address=self.va(a), base64=base64.b64encode(data).decode())

    def abs_u32(self, va):
        """Read a u32 at an absolute PSP virtual address."""
        return self.read_u32(va)

    # ---------------------------------------------------------------- game state helpers
    def flag(self):
        return self.read_u32(A_FLAG)

    def player(self):
        return self.read_u32(A_PLAYER)

    def menu_depth(self):
        return self.read_u32(A_MENU)

    def started_at(self):
        """Wall-clock start time of the emulator process (None if unknown)."""
        if MAC:
            return killmine.start_time(self.pid)
        try:
            import win32api, win32con, win32process, pywintypes
            h = win32api.OpenProcess(win32con.PROCESS_QUERY_LIMITED_INFORMATION, False, self.pid)
            ct = win32process.GetProcessTimes(h)["CreationTime"]
            return (ct.timestamp() if hasattr(ct, "timestamp") else None)
        except Exception:
            return None

    def build_is_stale(self, game=DEFAULT_GAME):
        """True if the game's EBOOT was rewritten after this emulator started (RAM has the OLD build:
        symbols/addresses and saved states then belong to the old binary)."""
        t0 = self.started_at()
        p = os.path.join(game, "PSP_GAME", "SYSDIR", "EBOOT.BIN")
        return bool(t0 and os.path.exists(p) and os.path.getmtime(p) > t0 + 1)

    # Symbols move between builds and the EBOOT is rebuilt often, so each instance/state carries its own
    # copy of blob_symbols.txt: snapshotted at launch, saved next to each state, swapped on state load.
    def sym_path(self):
        if getattr(self, "_sym", None):
            return self._sym
        snap = os.path.join(STATES, f"_launch_{self.port}.symbols")
        t0 = self.started_at()
        if os.path.exists(snap) and t0 and abs(os.path.getmtime(snap) - t0) < 300:
            self._sym = snap
        else:
            print("WARNING: no symbol snapshot matching this emulator; using the current blob_symbols.txt "
                  "(may not match the running build)", file=sys.stderr)
            self._sym = SYMBOLS
        return self._sym

    def sym(self, name):
        """Ghidra address of a blob symbol for the build that is actually running."""
        return symbol(name, self.sym_path())

    def debug_cmd_addr(self):
        return self.sym("bh_debug_cmd")

    def teleport(self, x, y, z, hold=0.25, step=0.05):
        """Write the position (and previous/physics copies) of player 1; repeated for `hold` s so
        the engine does not overwrite it before it has latched."""
        p = self.player()
        if p < 0x08800000:
            raise HarnessError(f"player 1 not spawned (ptr={p:#x})")
        clk = self.clock or time
        end = clk.time() + hold
        while True:
            # one read + one write of the whole 0x6c..0xb4 block (memory ops cost ~1 frame each)
            blk = bytearray(self.read(p + 0x6c, 0x48))
            for off in (0x6c, 0x90, 0x9c, 0xa8):
                blk[off - 0x6c: off - 0x6c + 12] = struct.pack("<3f", x, y, z)
            self.write(p + 0x6c, bytes(blk))
            if clk.time() >= end:
                break
            clk.sleep(step)
        return p

    # ---------------------------------------------------------------- input
    def press(self, button, frames=6, wait=True, gap=3):
        """Tap a button for `frames` frames.  wait=True blocks (in emulated time, so it is correct
        under fast-forward too) until the press and `gap` release frames have elapsed."""
        self.call("input.buttons.press", button=button, duration=int(frames))
        if wait:
            self.wait_frames(frames + gap)

    def press_seq(self, buttons, frames=6, gap=6):
        for b in buttons:
            self.press(b, frames, gap=gap)

    def hold(self, button, down=True):
        self.buttons[button] = bool(down)
        self.call("input.buttons.send", buttons=dict(self.buttons))

    def release_all(self):
        self.buttons = {}
        self.call("input.buttons.send", buttons={})
        self.stick(0, 0)

    def stick(self, x, y):
        self.call("input.analog.send", stick="left", x=float(x), y=float(y))

    def walk(self, x, y, frames):
        self.stick(x, y)
        self.wait_frames(frames)
        self.stick(0, 0)

    def ticks(self):
        return self.call("cpu.status")["ticks"]

    def wait_frames(self, n, timeout=30, fast=None):
        """Wait n emulated 60 Hz frames (CPU tick counter), with crash checks.  Waits of >= 120 frames
        are fast-forwarded automatically (fast=False to forbid)."""
        if n <= 0:
            return
        turned = False
        if (fast is True or (fast is None and n >= 120)) and not self.fast_on and self.fast_ok is not False:
            self.fast(True)
            turned = True
        try:
            target = self.ticks() + n * TICKS_PER_FRAME
            t0 = time.time()
            while True:
                st = self.call("cpu.status")
                self.check(st)
                if st["ticks"] >= target:
                    return
                if time.time() - t0 > timeout:
                    raise Timeout(f"wait_frames({n}) timed out")
                if self.clock is not None:
                    # PPSSPP 2.x (game-time clock bound): it runs the game many times faster than real time, so a sleep sized
                    # for 222 MHz overshot short waits ~10x (wait_frames(6) took ~60 frames and the stick-steered walk lost
                    # its way); each cpu.status already waits for a frame end, so poll on
                    continue
                rate = 222e6 * (self.fast_rate if self.fast_on and getattr(self, "fast_rate", None) else 1.0)
                time.sleep(min(0.05, max(0.0, (target - st["ticks"]) / rate * 0.9)))
        finally:
            if turned:
                self.fast(False)

    # ---------------------------------------------------------------- health / crash detection
    def check(self, st=None):
        """Raise Crash if the emulator died, stopped, or its CPU stopped advancing."""
        if self.crashed:
            raise Crash(self.crashed)
        if not self.alive():
            raise Crash("emulator process exited")
        st = st or self.call("cpu.status")
        if st.get("stepping") and not self.pausing:
            raise Crash(f"CPU is stopped at pc={st.get('pc', 0):#x}")
        now = time.time()
        if self.pausing:
            self._last_tick = None
            return
        if self._last_tick is None:
            self._last_tick = (now, st["ticks"])
        elif now - self._last_tick[0] >= 1.0:
            if st["ticks"] == self._last_tick[1]:
                # PPSSPP's crash screen raises no event: the emulated CPU just stops advancing
                raise Crash(f"emulated CPU not advancing for {now - self._last_tick[0]:.1f}s "
                            f"(crash screen or hang) pc={st.get('pc', 0):#x}")
            self._last_tick = (now, st["ticks"])

    # ---------------------------------------------------------------- waits
    def wait_until(self, pred, timeout=30.0, poll=0.05, desc="condition", fast_after=1.0):
        """Poll pred() (it may call self.read_u32 etc.) until truthy.  Crash checks every poll.
        If it takes > fast_after s and fast-forward works, fast-forward is held while waiting."""
        clk = self.clock or time
        t0 = clk.time()
        turned = False
        try:
            while True:
                r = pred()
                if r:
                    return r
                self.check()
                el = clk.time() - t0
                if el > timeout:
                    raise Timeout(f"timeout ({timeout}s) waiting for {desc}")
                if not turned and fast_after is not None and el > fast_after and self.fast_ok is not False:
                    self.fast(True)
                    turned = True
                if poll:
                    clk.sleep(poll)
        finally:
            if turned:
                self.fast(False)

    def wait_mem(self, ghidra_addr, value=None, timeout=30.0, nonzero=False, mask=0xffffffff, **kw):
        if nonzero:
            return self.wait_until(lambda: self.read_u32(ghidra_addr) & mask, timeout,
                                   desc=f"[{ghidra_addr:#x}] != 0", **kw)
        return self.wait_until(lambda: (self.read_u32(ghidra_addr) & mask) == value, timeout,
                               desc=f"[{ghidra_addr:#x}] == {value}", **kw)

    # ---------------------------------------------------------------- window / capture
    @property
    def hwnd(self):
        if self._hwnd and _user32.IsWindow(self._hwnd):
            return self._hwnd
        import win32gui, win32process
        found = []

        def cb(h, _):
            if win32gui.GetClassName(h) == "PPSSPPWnd" and win32process.GetWindowThreadProcessId(h)[1] == self.pid:
                found.append(h)
        win32gui.EnumWindows(cb, None)
        if not found:
            raise HarnessError("PPSSPP window not found")
        self._hwnd = found[0]
        return self._hwnd

    def capture(self):
        """PIL image of the client area (PrintWindow, PW_CLIENTONLY|PW_RENDERFULLCONTENT; works when covered)."""
        from PIL import Image
        h = self.hwnd

        class RECT(ctypes.Structure):
            _fields_ = [("l", ctypes.c_long), ("t", ctypes.c_long), ("r", ctypes.c_long), ("b", ctypes.c_long)]
        r = RECT()
        _user32.GetClientRect(h, ctypes.byref(r))
        w, hh = max(1, r.r), max(1, r.b)

        class BIH(ctypes.Structure):
            _fields_ = [("size", ctypes.c_uint32), ("w", ctypes.c_int32), ("h", ctypes.c_int32),
                        ("planes", ctypes.c_uint16), ("bpp", ctypes.c_uint16), ("comp", ctypes.c_uint32),
                        ("img", ctypes.c_uint32), ("x", ctypes.c_int32), ("y", ctypes.c_int32),
                        ("used", ctypes.c_uint32), ("imp", ctypes.c_uint32)]
        bi = BIH(ctypes.sizeof(BIH), w, -hh, 1, 32, 0, 0, 0, 0, 0, 0)
        sdc = _user32.GetDC(h)
        mdc = _gdi32.CreateCompatibleDC(sdc)
        bits = ctypes.c_void_p()
        _gdi32.CreateDIBSection.restype = ctypes.c_void_p
        bmp = _gdi32.CreateDIBSection(sdc, ctypes.byref(bi), 0, ctypes.byref(bits), None, 0)
        old = _gdi32.SelectObject(mdc, ctypes.c_void_p(bmp))
        try:
            ok = _user32.PrintWindow(h, mdc, 3)
            buf = ctypes.string_at(bits.value, w * hh * 4)
        finally:
            _gdi32.SelectObject(mdc, old)
            _gdi32.DeleteObject(ctypes.c_void_p(bmp))
            _gdi32.DeleteDC(mdc)
            _user32.ReleaseDC(h, sdc)
        if not ok:
            raise HarnessError("PrintWindow failed")
        return Image.frombuffer("RGB", (w, hh), buf, "raw", "BGRX", 0, 1)

    def capture_internal(self, timeout=5.0):
        """PPSSPP's own 'Take screenshot' menu command (GPU read-back of the emulated screen).  Slower
        (~0.1-0.3 s) but independent of the desktop: works when the display is off/locked and DWM is not
        compositing (where PrintWindow returns a stale frame).  Needs emulated time to advance."""
        from PIL import Image
        import glob
        d = os.path.join(self.memstick, "PSP", "SCREENSHOT")
        t0 = time.time_ns()
        self.command(40066)
        end = time.time() + timeout
        while time.time() < end:
            fl = [p for p in glob.glob(os.path.join(d, "*")) if os.stat(p).st_mtime_ns >= t0 - 50_000_000]
            if fl:
                p = max(fl, key=os.path.getmtime)
                sz = -1
                while sz != os.path.getsize(p):   # wait until the writer thread is done
                    sz = os.path.getsize(p)
                    time.sleep(0.02)
                try:
                    im = Image.open(p)
                    im.load()
                    im = im.convert("RGB")
                except (OSError, SyntaxError, ValueError):
                    time.sleep(0.05)
                    continue                      # still being written
                try:
                    os.remove(p)
                except OSError:
                    pass
                return im
            time.sleep(0.01)
        raise Timeout("PPSSPP screenshot command produced no file")

    def shot(self, path=None, width=480, method=None):
        """Capture + downscale + save PNG; returns the path.
        method: 'window' (PrintWindow, ~30-90 ms), 'internal' (PPSSPP screenshot command) or 'auto':
        window capture, but the first call compares it with the internal capture and switches to
        'internal' (re-tested every 60 s) if PrintWindow shows a stale frame (display off/locked).
        Default comes from self.shot_method ('auto'; scenarios --dry use 'window' = strictly read-only)."""
        method = method or self.shot_method
        from PIL import Image
        if MAC and not getattr(self, "windowed", False):   # headless: the frame read-back needs the windowed render loop
            raise HarnessError("no screenshots from the headless emulator (macOS; tools/harness/vramshot.py reads VRAM)")
        if MAC:      # windowed: PPSSPP's read-back of the displayed frame (PNG), answered while the CPU is paused
            import io
            self.pausing = True
            try:
                self._send("cpu.stepping", {})
                end = time.time() + 10
                while not self.call("cpu.status").get("stepping"):
                    if time.time() > end:
                        raise Timeout("CPU did not pause for the screenshot")
                    time.sleep(0.01)
                r = self.call("gpu.buffer.screenshot", type="base64")
            finally:
                self._send("cpu.resume", {})
                end = time.time() + 10
                while self.call("cpu.status").get("stepping") and time.time() < end:
                    time.sleep(0.01)
                self.pausing = False; self._last_tick = None
            im = Image.open(io.BytesIO(base64.b64decode(r["base64"]))).convert("RGB")
        elif method == "internal" or (method == "auto" and self._win_ok is False
                                    and time.time() - self._win_checked < 60):
            im = self.capture_internal()
        elif method == "window" or (method == "auto" and self._win_ok):
            im = self.capture()
        else:
            # calibrate: is PrintWindow showing live frames?  (stale when the display is off/locked)
            im = self.capture()
            a = im.convert("L").resize((64, 32))
            ref_im = self.capture_internal()
            ref = ref_im.convert("L").resize((64, 32))
            diff = sum(abs(x - y) for x, y in zip(a.tobytes(), ref.tobytes())) / (64 * 32)
            self._win_ok = diff < 12
            self._win_checked = time.time()
            if not self._win_ok:
                im = ref_im
        if width and im.width != width:
            im = im.resize((width, max(1, round(im.height * width / im.width))), Image.BILINEAR)
        if path is None:
            os.makedirs(SHOTS, exist_ok=True)
            path = os.path.join(SHOTS, time.strftime("fast_%H%M%S.png"))
        im.save(path, compress_level=1)
        return path

    # ---------------------------------------------------------------- menu commands / save states
    def command(self, cmd_id):
        if MAC:
            raise HarnessError("window menu commands do not exist on macOS (headless)")
        """Trigger a PPSSPP menu command (WM_COMMAND), no focus needed."""
        _user32.PostMessageW(self.hwnd, 0x0111, cmd_id, 0)

    def _slot_file(self, slot=0):
        g = self.game or {}
        return os.path.join(self.memstick, "PSP", "PPSSPP_STATE", f"{g.get('id')}_{g.get('version')}_{slot}.ppst")

    def _state_mac(self, ev, path, timeout=30):
        """macOS: savestate.save / savestate.load (tools/ppsspp/ppsspp_1.20.4_lsw.patch), polled with savestate.status
        while the CPU is held (as play.py does); returns (ok, message)."""
        self.pausing = True
        try:
            self.call(ev, path=os.path.abspath(path)); self._send("cpu.stepping", {})
            end = time.time() + timeout
            while time.time() < end:
                st = self.call("savestate.status")
                if st.get("done"): return bool(st.get("ok")), st.get("message")
                time.sleep(0.02)
            return False, "timeout"
        finally:
            self._send("cpu.resume", {}); time.sleep(0.05); self.pausing = False; self._last_tick = None

    def save_state(self, name, timeout=30):
        """Save a state to work/harness/states/<name>.ppst (via slot 1 + copy; macOS: the debugger request)."""
        os.makedirs(STATES, exist_ok=True)
        if MAC:
            dst = state_path(name); ok, msg = self._state_mac("savestate.save", dst, timeout)
            if not ok: raise HarnessError(f"save state failed: {msg}")
            if os.path.exists(self.sym_path()): shutil.copyfile(self.sym_path(), dst + ".symbols")
            json.dump(dict(game=self.game, size=os.path.getsize(dst), saved=time.strftime("%F %T"), ebootstamp=build_stamp()),
                      open(dst + ".json", "w"), indent=1)
            return dst
        slot = self._slot_file(0)
        old = os.stat(slot).st_mtime_ns if os.path.exists(slot) else 0
        self.command(CMD_SLOT0)
        self.command(CMD_SAVE_STATE)

        def done():
            if not os.path.exists(slot):
                return False
            s1 = os.stat(slot)
            if s1.st_mtime_ns == old:
                return False
            time.sleep(0.15)                      # let the writer thread finish
            s2 = os.stat(slot)
            return s2.st_size == s1.st_size and s2.st_size > 0
        self.wait_until(done, timeout, poll=0.05, desc="save state file", fast_after=None)
        dst = state_path(name)
        shutil.copyfile(slot, dst)
        if os.path.exists(self.sym_path()):
            shutil.copyfile(self.sym_path(), dst + ".symbols")
        meta = dict(game=self.game, size=os.path.getsize(dst), saved=time.strftime("%F %T"), ebootstamp=build_stamp())
        json.dump(meta, open(dst + ".json", "w"), indent=1)
        return dst

    def load_state(self, name, timeout=30):
        """Load work/harness/states/<name>.ppst (copy to slot 1, load it, wait until RAM changed)."""
        src = state_path(name)
        if not os.path.exists(src):
            raise HarnessError(f"no such state: {src}")
        if os.path.exists(src + ".symbols"):
            self._sym = src + ".symbols"      # the state brings its own code: use its symbols
        if MAC:
            ok, msg = self._state_mac("savestate.load", src, timeout)
            if not ok: raise HarnessError(f"load state failed: {msg}")
            self.release_all(); self._last_tick = None; self.wait_frames(3)
            return
        shutil.copyfile(src, self._slot_file(0))
        SENT = 0x041ffff0                          # last bytes of VRAM: a state load restores them
        self.call("memory.write_u32", address=SENT, value=0xC0DEF00D)
        self.command(CMD_SLOT0)
        self.command(CMD_LOAD_STATE)
        self.wait_until(lambda: self.read_u32(SENT) != 0xC0DEF00D, timeout, poll=0.03,
                        desc="state load", fast_after=None)
        self.release_all()
        self._last_tick = None
        self.wait_frames(3)                        # let one frame render so shot() is not black

    # ---------------------------------------------------------------- fast-forward
    def fast(self, on=True):
        """Hold/release fast-forward.  PPSSPP reads keyboard through raw input, which cannot be faked
        without focus, so pfast.ini enables PPSSPP's invisible (opacity 0) on-screen 'unthrottle' touch
        button and we press it with WM_LBUTTONDOWN/UP posted to the window (no focus needed).
        Verified by measuring the emulated-ticks rate on first use; self.fast_ok records the result."""
        if MAC:      # the headless emulator is always unthrottled
            return True
        class RECT(ctypes.Structure):
            _fields_ = [("l", ctypes.c_long), ("t", ctypes.c_long), ("r", ctypes.c_long), ("b", ctypes.c_long)]
        r = RECT()
        _user32.GetClientRect(self.hwnd, ctypes.byref(r))
        x, y = int(r.r * UNTHROTTLE_POS[0]), int(r.b * UNTHROTTLE_POS[1])
        lp = (y << 16) | x
        if on:
            _user32.PostMessageW(self.hwnd, 0x0200, 0, lp)          # WM_MOUSEMOVE
            _user32.PostMessageW(self.hwnd, 0x0201, 1, lp)          # WM_LBUTTONDOWN
        else:
            _user32.PostMessageW(self.hwnd, 0x0202, 0, lp)          # WM_LBUTTONUP
        self.fast_on = on
        if on and self.fast_ok is None:
            a = self.ticks(); t = time.time(); time.sleep(0.3)
            rate = (self.ticks() - a) / (time.time() - t) / 222e6
            self.fast_ok = rate > 1.5
            self.fast_rate = rate
        return self.fast_ok


# -------------------------------------------------------------------- misc helpers
_V2 = {}


def headless_v2(exe):
    """True for a PPSSPP 2.x headless (its --version prints v2...; the 1.20.4 build has no --version)."""
    if exe not in _V2:
        try:
            out = subprocess.run([exe, "--version"], capture_output=True, text=True, timeout=10).stdout.strip()
        except (OSError, subprocess.TimeoutExpired):
            out = ""
        _V2[exe] = out.lstrip("v").split(".")[0].isdigit() and int(out.lstrip("v").split(".")[0]) >= 2
    return _V2[exe]


def state_path(name):
    return name if name.lower().endswith(".ppst") else os.path.join(STATES, name + ".ppst")


def build_stamp(game=DEFAULT_GAME):
    p = os.path.join(game, "PSP_GAME", "SYSDIR", "EBOOT.BIN")
    if not os.path.exists(p):
        p = os.path.join(game, "PSP_GAME", "SYSDIR", "BOOT.BIN")
    try:
        s = os.stat(p)
        return f"{s.st_size}:{int(s.st_mtime)}"
    except OSError:
        return "unknown"


def exe_of_pid(pid):
    if MAC:
        return None      # the Mac instances get their memory stick from launch
    h = ctypes.windll.kernel32.OpenProcess(0x1000, False, pid)   # PROCESS_QUERY_LIMITED_INFORMATION
    if not h:
        return None
    try:
        buf = ctypes.create_unicode_buffer(1024)
        n = ctypes.c_uint32(1024)
        ok = ctypes.windll.kernel32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(n))
        return buf.value if ok else None
    finally:
        ctypes.windll.kernel32.CloseHandle(h)


def pid_of_port(port):
    if MAC:
        out = subprocess.run(["lsof", "-nP", "-t", f"-iTCP:{port}", "-sTCP:LISTEN"], capture_output=True, text=True).stdout.split()
        return int(out[0]) if out else None
    out = subprocess.run(["netstat", "-ano", "-p", "TCP"], capture_output=True, text=True).stdout
    for line in out.splitlines():
        p = line.split()
        if len(p) >= 5 and p[1].endswith(f":{port}") and p[3] == "LISTENING":
            return int(p[4])
    return None


def parse_addr(s):
    return int(s, 16) if s.lower().startswith("0x") or any(c in s.lower() for c in "abcdef") else int(s)


# -------------------------------------------------------------------- CLI
def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--port", type=int, default=DEFAULT_PORT, help="debugger port (default 45011 = private fast instance)")
    ap.add_argument("--shot-method", default="auto", choices=["auto", "window", "internal"],
                    help="capture method for shot (window = strictly read-only, never sends commands)")
    ap.add_argument("--dry", action="store_true", help="scenarios: only run read-only steps (no input/state load)")
    ap.add_argument("cmd", help="launch|kill|status|shot|press|hold|stick|rd|wr|tp|wait|save|load|fast|states|run|bench")
    ap.add_argument("args", nargs="*")
    a = ap.parse_args(argv)
    c, x = a.cmd, a.args
    if c == "launch":
        f = Fast.launch(game=x[0] if x else None, port=a.port, state=x[1] if len(x) > 1 else None)
        print(f"launched pid={f.pid} port={a.port} boot={f.boot_seconds:.2f}s game={f.game}")
        return 0
    if c == "run":
        import scenarios
        return scenarios.run(x[0], x[1:], port=a.port, dry=a.dry)
    if c == "states":
        for n in sorted(os.listdir(STATES)) if os.path.isdir(STATES) else []:
            print(n)
        return 0
    f = Fast.attach(port=a.port)
    f.shot_method = a.shot_method
    try:
        if c == "kill":
            f.kill()
        elif c == "status":
            print(json.dumps(dict(game=f.game, cpu=f.call("cpu.status"), flag=f.flag(), player=hex(f.player()),
                                  menu=f.menu_depth(), pid=f.pid)))
        elif c == "shot":
            t = time.time()
            p = f.shot(x[0] if x else None, int(x[1]) if len(x) > 1 else 480)
            print(p, f"{time.time() - t:.3f}s")
        elif c == "press":
            f.press(x[0], int(x[1]) if len(x) > 1 else 6)
        elif c == "hold":
            f.hold(x[0], (x[1] if len(x) > 1 else "1") not in ("0", "off"))
        elif c == "stick":
            f.stick(float(x[0]), float(x[1]))
        elif c == "rd":
            for s in x:
                v = f.read_u32(parse_addr(s))
                print(s, v, hex(v), u2f(v))
        elif c == "wr":
            f.write_u32(parse_addr(x[0]), parse_addr(x[1]))
        elif c == "tp":
            print(hex(f.teleport(*map(float, x[:3]))))
        elif c == "wait":   # wait ADDR VALUE [timeout]  (ADDR hex Ghidra address)
            f.wait_mem(parse_addr(x[0]), parse_addr(x[1]), float(x[2]) if len(x) > 2 else 30)
        elif c == "save":
            print(f.save_state(x[0]))
        elif c == "load":
            f.load_state(x[0])
        elif c == "fast":
            print("fast ok:", f.fast(x[0] not in ("0", "off")))
        elif c == "bench":
            n = 100
            t = time.time()
            for _ in range(n):
                f.read_u32(A_FLAG)
            rt = (time.time() - t) / n * 1000
            t = time.time()
            f.read_u32s([A_FLAG + 4 * i for i in range(n)])
            pipe = (time.time() - t) / n * 1000
            ts = []
            for _ in range(5):
                t = time.time(); f.capture(); ts.append(time.time() - t)
            tt = []
            for _ in range(5):
                t = time.time(); f.shot(os.path.join(os.environ.get("TEMP", "."), "bench.png")); tt.append(time.time() - t)
            print(f"read_u32 round trip {rt:.1f} ms; pipelined {pipe:.2f} ms/read; capture {min(ts)*1000:.0f}-{max(ts)*1000:.0f} ms; "
                  f"shot(480px,png) {min(tt)*1000:.0f}-{max(tt)*1000:.0f} ms")
    except HarnessError as e:
        print("FAIL:", e)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
