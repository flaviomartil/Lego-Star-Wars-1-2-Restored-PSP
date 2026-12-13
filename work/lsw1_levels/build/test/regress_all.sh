#!/bin/sh
# Full regression of both games (what was run by hand before each release).
#   sh work/lsw1_levels/build/test/regress_all.sh [part ...]    parts: sweep ends lsw2 rest coop   (default: all but coop)
# PY = the Python to use (default: tools/venv on Windows, tools/venv-mac on a Mac). Logs: work/lsw1_levels/build/logs/regr_*.out
# Known: kamino_c (244) is always flagged by the sweep (the player walks on into 245, whose pickups are then counted).
#
# macOS: the PPSSPP 2.x headless (PPSSPP_HEADLESS, default ~/dev/ppsspp-2.0/build/PPSSPPHeadless, built with
#   tools/ppsspp/ppsspp_2.0_lsw.patch) at full speed. The tests count their seconds in emulated time (emuclock.py: 1.4 s of
#   PSP time each, the speed the 1.20.4 runs had), so every wait, limit and fps window covers the same game time as before.
#   Graphics: null (draws nothing) for the sweeps and level ends, Vulkan for the rest, software for the kit viewer (kits_diner:
#   the viewer behaves differently with a GPU renderer). Pictures in SHOTDIR are read from emulated VRAM, so they are blank
#   or old except from kits_diner. Bad game memory accesses are logged and listed at the end (PPSSPP_BADMEM=log; =break
#   makes them stop the test, as crashes). The parts run at the same time, each emulator on its own debugger port and memory
#   stick: LT_PORT (default 45011) for the sweep, +1 and +2 two lanes of level-end cases, +3 lsw2, +4.. REGR_LANES (default 4)
#   lanes of the rest.
#   With a 1.20.4 emulator (or on Windows) everything runs as before: one emulator at a time, software graphics, real time.
cd "$(dirname "$0")/../../../.."; P="$PWD"; L="$P/work/lsw1_levels/build/logs"; T="$P/work/lsw1_levels/build/test"; mkdir -p "$L"
if [ -z "$PY" ]; then [ -x tools/venv/Scripts/python.exe ] && PY="$P/tools/venv/Scripts/python.exe" || PY="$P/tools/venv-mac/bin/python"; fi
export PYTHONIOENCODING=utf-8 SHOTDIR="${SHOTDIR:-$T/shots}"; mkdir -p "$SHOTDIR"
PARTS="${*:-sweep ends lsw2 rest}"   # coop: on request (two emulators; set aside 2026-12-11)
PORT0=${LT_PORT:-45011}; LANES=${REGR_LANES:-4}
V2=0
if [ "$(uname)" = Darwin ]; then
  [ -z "$PPSSPP_HEADLESS" ] && [ -x "$HOME/dev/ppsspp-2.0/build/PPSSPPHeadless" ] && export PPSSPP_HEADLESS="$HOME/dev/ppsspp-2.0/build/PPSSPPHeadless"
  [ -n "$PPSSPP_HEADLESS" ] && "$PPSSPP_HEADLESS" --version 2>/dev/null | grep -q '^v[2-9]' && V2=1
fi
if [ $V2 = 1 ]; then export PPSSPP_BADMEM="${PPSSPP_BADMEM:-log}"; G_FAST=null; G_REST=vulkan; G_KITS=software
else G_FAST=software; G_REST=software; G_KITS=software; LANES=1; fi
port() { [ $V2 = 1 ] && echo $((PORT0 + $1)) || echo $PORT0; }    # 1.20.4 / Windows: one emulator, one port, in turn
now() { date +%s; }
clean() { LT_PORT=$1 "$PY" "$P/tools/harness/killmine.py" >/dev/null 2>&1; [ $V2 = 1 ] || sleep 4; }
nosave() { [ "$(uname)" = Darwin ] && rm -rf "$P/work/testgame/_memstick/$1/PSP/SAVEDATA/ULUS10155"*; }   # every script starts without a save, as in turn
run() {   # run PORT GFX NAME script args: one script of the rest part; its summary goes to regr_sum_NAME.txt
  pt=$1 gx=$2 n=$3; shift 3; t=$(now); nosave $pt; rm -f "$L/regr_emu_$n.log"
  (cd "$T" && LT_PORT=$pt PPSSPP_GRAPHICS=$gx LT_EMU_LOG="$L/regr_emu_$n.log" timeout 420 "$PY" -u "$@" > "$L/regr_$n.out" 2>&1); e=$?
  { echo "=== $n"; echo "exit $e  ($(( $(now) - t )) s)"; grep -a "RESULT\|RUN\|EXC\|Traceback\|WRONG\|FAIL" "$L/regr_$n.out" | cut -c1-260 | tail -6; } > "$L/regr_sum_$n.txt"
  clean $pt; }
sweep() { t=$(now); rm -f "$L/regr_sweep.json" "$L/regr_emu_sweep.log"; pt=$(port 0)
  (cd "$T" && LT_PORT=$pt PPSSPP_GRAPHICS=$G_FAST LT_EMU_LOG="$L/regr_emu_sweep.log" "$PY" -u sweep.py "$L/regr_sweep.json" > "$L/regr_sweep.out" 2>&1)
  echo "SWEEP LSW1 ($(( $(now) - t )) s) $(tail -1 "$L/regr_sweep.out" | cut -c1-900)" > "$L/regr_sum_sweep.txt"; clean $pt; }
lsw2() { t=$(now); rm -f "$L/regr_lsw2.json" "$L/regr_emu_lsw2.log"; pt=$(port 3)
  (cd "$T" && LT_PORT=$pt PPSSPP_GRAPHICS=$G_FAST LT_EMU_LOG="$L/regr_emu_lsw2.log" "$PY" -u sweep_lsw2.py "$L/regr_lsw2.json" 60 61 62 63 119 120 121 122 170 171 172 173 174 175 176 > "$L/regr_lsw2.out" 2>&1)
  echo "SWEEP LSW2 ($(( $(now) - t )) s) $(tail -1 "$L/regr_lsw2.out" | cut -c1-700)" > "$L/regr_sum_lsw2.txt"; clean $pt; }
ends() { t=$(now); rm -f "$L"/regr_emu_ends*.log "$L"/regr_ends_*.out
  if [ $V2 = 1 ]; then    # each case is its own run (it starts its own emulator anyway): two lanes take the next free case
    CASES=$(cd "$P/work/lsw1_levels/tools" && "$PY" -c "import check_level_end as C; print(' '.join(C.CASES))")
    rm -rf "$Q.ends"; mkdir -p "$Q.ends"; ends_lane 1 & ends_lane 2 & wait; rm -rf "$Q.ends"
    for c in $CASES; do cat "$L/regr_ends_$c.out" 2>/dev/null; done > "$L/regr_ends.all"; rm -f "$L"/regr_ends_*.out
    # one RESULT line for all cases, as check_level_end.py prints it for a whole run (a case with no result counts as FAIL)
    "$PY" -c "
import sys
lines = [l for l in open(sys.argv[1], errors='replace') if l.startswith('RESULT:')]
res = {c: any((' %s=ok' % c) in l for l in lines) for c in sys.argv[2:]}
print('RESULT: %s  %s' % ('PASS' if all(res.values()) else 'FAIL', ' '.join('%s=%s' % (k, 'ok' if v else 'FAIL') for k, v in res.items())))
" "$L/regr_ends.all" $CASES >> "$L/regr_ends.all"; mv "$L/regr_ends.all" "$L/regr_ends.out"
  else pt=$(port 1)
    (cd "$P/work/lsw1_levels/tools" && LT_PORT=$pt PPSSPP_GRAPHICS=$G_FAST LT_EMU_LOG="$L/regr_emu_ends.log" "$PY" -u check_level_end.py > "$L/regr_ends.out" 2>&1); clean $pt
  fi
  echo "LEVEL ENDS ($(( $(now) - t )) s) $(tail -1 "$L/regr_ends.out" | cut -c1-700)" > "$L/regr_sum_ends.txt"; }
ends_lane() { pt=$(port $1)
  for c in $CASES; do mkdir "$Q.ends/$c" 2>/dev/null || continue
    (cd "$P/work/lsw1_levels/tools" && LT_PORT=$pt PPSSPP_GRAPHICS=$G_FAST LT_EMU_LOG="$L/regr_emu_ends_$c.log" "$PY" -u check_level_end.py $c > "$L/regr_ends_$c.out" 2>&1)
    clean $pt
  done; }
# the rest: NAME GFX script args, longest first (the lanes take the next one that is free); printed in this file's old order
REST="kits:$G_KITS:kits_diner.py targets:$G_REST:targets_diner.py crowd:$G_REST:crowd.py pages:$G_REST:shop_pages.py status:$G_REST:status_pages.py
 icons:$G_REST:ship_icons.py hover:$G_REST:yoda_hover.py,282 grid:$G_REST:grid_pages.py,diner gridc:$G_REST:grid_pages.py,cantina shop:$G_REST:shop_save.py
 info:$G_REST:diner_info.py skits:$G_REST:status_kits.py slsw2:$G_REST:status_lsw2.py story_1:$G_REST:story_only.py,door_to_E1_04,1,start dret:$G_REST:diner_return_party.py
 bonus60:$G_REST:realwarp.py,60,-1,1 bonus62:$G_REST:realwarp.py,62,-1,1 bonus119:$G_REST:realwarp.py,119,-1,1 bonus121:$G_REST:realwarp.py,121,-1,1
 bonus170:$G_REST:realwarp.py,170,-1,1 bonus172:$G_REST:realwarp.py,172,-1,1 bonus174:$G_REST:realwarp.py,174,-1,1"
ORDER="bonus60 bonus62 bonus119 bonus121 bonus170 bonus172 bonus174 shop pages targets hover status kits skits slsw2 info dret story_1 icons grid gridc crowd"
lane() {   # lane N: takes the next free job of the rest part until none is left
  pt=$(port $((3 + $1)))
  for job in $REST; do
    n=${job%%:*}; mkdir "$Q/$n" 2>/dev/null || continue
    r=${job#*:}; gx=${r%%:*}; a=${r#*:}
    run $pt $gx $n $(echo "$a" | tr ',' ' ')
  done; }
rest() { rm -rf "$Q"; mkdir -p "$Q"; k=1
  while [ $k -le $LANES ]; do if [ $V2 = 1 ]; then lane $k & else lane $k; fi; k=$((k + 1)); done; wait; rm -rf "$Q"; }
Q="$L/.regr_queue"
T0=$(now); rm -f "$L"/regr_sum_*.txt; touch "$L/.regr_start"
has() { case " $PARTS " in *" $1 "*) return 0;; esac; return 1; }
if [ $V2 = 1 ]; then      # the parts side by side, each on its own port; the rest on its lanes
  { has sweep && sweep; } &
  { has ends && ends; } &
  { has lsw2 && lsw2; } &
  { has rest && rest; } &
  wait
else
  for part in $PARTS; do case $part in sweep) sweep;; ends) ends;; lsw2) lsw2;; rest) rest;; esac; done
fi
for part in $PARTS; do case $part in
  sweep|ends|lsw2) cat "$L/regr_sum_$part.txt" 2>/dev/null;;
  rest) for n in $ORDER; do cat "$L/regr_sum_$n.txt" 2>/dev/null; done;;
  coop)  for t in coop_diner.py coop_grid.py; do echo "=== $t"; G="$P/work/testgame/LSW2_LSW1_levels"
           (COOP_GAME="$G" timeout 100 "$PY" tools/harness/coop.py launch "$G"; sleep 25
            timeout 330 "$PY" -u "$T/$t" "$SHOTDIR/coop" > "$L/regr_$t.out" 2>&1); grep -a "RESULT\|TIMEOUT\|Traceback\|WRONG" "$L/regr_$t.out" | cut -c1-300
           "$PY" "$P/tools/harness/killmine.py" >/dev/null 2>&1; sleep 4; done;;
esac; done
rm -f "$L"/regr_sum_*.txt
if [ $V2 = 1 ]; then      # bad memory accesses the emulator logged (not failures; PPSSPP_BADMEM=break makes them stop the test)
  B=$(find "$L" -name 'regr_emu_*.log' -newer "$L/.regr_start" -exec grep -ah "^LSW bad" {} + 2>/dev/null | sed 's/: [0-9a-f]* at / at /; s/ (pc.*//; s/block[0-9]*_[0-9a-f]*_//' | sort | uniq -c | sort -rn)
  [ -n "$B" ] && { echo "BAD MEMORY ACCESSES (logged, game ran on; first 100 per emulator):"; echo "$B" | head -12; }
fi
rm -f "$L/.regr_start"; echo "REGRESSION DONE ($(( $(now) - T0 )) s)"
