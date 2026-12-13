# Testing guide

This guide is for anyone who wants to help by playing the mod and reporting what is wrong, alone or with an AI coding
agent. It covers:
- how to get a test copy;
- how to skip past the levels that are currently blocked, using a 100% save;
- what is already known;
- how to record an issue so a developer can act on it.

The rule the whole project follows: **the LSW1 levels should play like the original LEGO Star Wars (PS2)**. "Different
from LSW1" is a valid bug report, even if nothing crashes.

## 1. Get a test copy

1. Build the game with the Setup from the latest release on the
   [releases page](https://github.com/goob472/Lego-Star-Wars-1-2-Restored-PSP/releases). You need your own dumps of
   the three discs; [SETUP.md](../SETUP.md) explains which.
2. Run it in [PPSSPP](https://www.ppsspp.org/) 1.20 or newer.

   Use these settings for normal testing: Vulkan (or the default backend), **1x internal resolution**, hardware
   rendering. The software renderer is too slow to judge gameplay.

3. Write down the release (for example `v0.4.0`) or the commit you built from. Every report needs it.

Never upload game files, disc images, save states or memory dumps anywhere public. Reports carry text and window
captures only (see section 5).

## 2. The 100% save (while progression blockers are open)

Some chapters cannot be finished at the moment; see "Blockers" in section 3. To reach the other chapters, make a save
that has everything unlocked: LSW2 and LSW1 at 100%.

The tool [`tools/testing/make_save100.py`](../tools/testing/make_save100.py) builds the save from scratch. It needs
only Python 3: no running game, no emulator connection and no existing save. Nothing from the disc goes into it.

### Steps

1. **Close the game** (PPSSPP can stay open at its menu).
2. **Run the tool** with PPSSPP's save folder, `memstick/PSP/SAVEDATA`:
   ```
   python tools/testing/make_save100.py "<PPSSPP folder>/memstick/PSP/SAVEDATA" --slot 1
   ```
   It writes `ULUS10155USER  1` (two spaces before the number). It will not overwrite an existing save in that slot
   unless you add `--force`; pick a free slot to keep your own save.

   Where the save folder is:
   - on Windows with the portable PPSSPP: next to `PPSSPPWindows64.exe`;
   - on macOS: usually `~/.config/ppsspp/PSP/SAVEDATA`;
   - otherwise: PPSSPP's Settings → System shows the memory stick folder.
3. **Load it.** Start the game, choose **Load Game** and pick the save that shows **Progress: 100.0%** and Time Played
   0:00:00.00. It has no picture until the game saves it once; that is expected.

The file is written unencrypted, and PARAM.SFO says so, so PPSSPP hands it to the game as it is. The game's own
next save is encrypted as usual. A real PSP may not accept the unencrypted file: use it in PPSSPP.

Tested on the v0.4.0 Setup build, PPSSPP 1.20.4:
- the built save loads with 622 of 622 points, 99 gold bricks and all 18 LSW1 records;
- the game's own recount (closing a shop) gives the same 622 and 99;
- the game's re-saved, encrypted file loads back the same.

### What the save has

- **LSW2:**
  - every chapter finished in story and free play, with True Jedi and all minikits;
  - the bonus chapters and the six timed challenges done;
  - the three Super Story records;
  - all characters and extras;
  - 99 gold bricks and 4,000,000,000 studs;
  - the ten Bounty Hunter missions.

  Options, custom character names, time played and the "tip seen" flags stay at new-game values, so tips still
  show.
- **LSW1:**
  - every chapter unlocked and finished in story and free play, with True Jedi and all minikits;
  - the bonus level finished;
  - every LSW1 character unlocked and bought;
  - all of Dexter's shop codes, hints and extras.
- **Not set:**
  - **The minikit canisters inside the levels are not marked as picked up**, so you still see them and can test
    them.
  - The three ending records stay unplayed. They are never played directly and do not count towards the
    percentage.

Use this save only to *reach* content. Anything about unlocking, percentages or progression has to be tested from a
real playthrough, and the report must say which kind of save you used.

## 3. What is already known

Check the [open issues](https://github.com/goob472/Lego-Star-Wars-1-2-Restored-PSP/issues) before you file a new
one. If you see the same thing, add a comment to the existing issue: say where you saw it, attach a capture, and note
any detail that differs. A second sighting in another level is useful information.

### Blockers

| Issue | What blocks |
|---|---|
| [#33](https://github.com/goob472/Lego-Star-Wars-1-2-Restored-PSP/issues/33) | Invasion of Naboo cannot be finished: Forcing the transport's engine does not destroy it. |
| [#40](https://github.com/goob472/Lego-Star-Wars-1-2-Restored-PSP/issues/40) | Escape from Naboo cannot be finished: blaster shots do not hit the shooting target. |

### Open reports, by place

| Where | Issues |
|---|---|
| Dexter's Diner | [#20](https://github.com/goob472/Lego-Star-Wars-1-2-Restored-PSP/issues/20) door signs and door shapes change with the view (lavender tint) · [#34](https://github.com/goob472/Lego-Star-Wars-1-2-Restored-PSP/issues/34) wrong party after returning from a chapter · [#35](https://github.com/goob472/Lego-Star-Wars-1-2-Restored-PSP/issues/35) shop opens from too far away · [#36](https://github.com/goob472/Lego-Star-Wars-1-2-Restored-PSP/issues/36) drink machine texture · [#37](https://github.com/goob472/Lego-Star-Wars-1-2-Restored-PSP/issues/37) no way back to the Cantina · [#38](https://github.com/goob472/Lego-Star-Wars-1-2-Restored-PSP/issues/38) pause counters overlap · [#6](https://github.com/goob472/Lego-Star-Wars-1-2-Restored-PSP/issues/6) lighting · [#10](https://github.com/goob472/Lego-Star-Wars-1-2-Restored-PSP/issues/10) walk through every door · [#42](https://github.com/goob472/Lego-Star-Wars-1-2-Restored-PSP/issues/42) level music and a yellow overlay on the way from the Cantina · [#43](https://github.com/goob472/Lego-Star-Wars-1-2-Restored-PSP/issues/43) NPCs cannot be destroyed (should match the Cantina) |
| Starting chapters | [#21](https://github.com/goob472/Lego-Star-Wars-1-2-Restored-PSP/issues/21) the opening text crawl is skipped |
| Negotiations (Ep I ch 1) | [#22](https://github.com/goob472/Lego-Star-Wars-1-2-Restored-PSP/issues/22) droids do not attack · [#23](https://github.com/goob472/Lego-Star-Wars-1-2-Restored-PSP/issues/23) Force levers repeat their sound, no minikit · [#24](https://github.com/goob472/Lego-Star-Wars-1-2-Restored-PSP/issues/24) droid panels show no icon · [#25](https://github.com/goob472/Lego-Star-Wars-1-2-Restored-PSP/issues/25) TC-14 walks too slowly · [#26](https://github.com/goob472/Lego-Star-Wars-1-2-Restored-PSP/issues/26) vents use the wrong Force move · [#27](https://github.com/goob472/Lego-Star-Wars-1-2-Restored-PSP/issues/27) no deflection tip, deflected shots go astray · [#28](https://github.com/goob472/Lego-Star-Wars-1-2-Restored-PSP/issues/28) Force glow in the wrong place · [#29](https://github.com/goob472/Lego-Star-Wars-1-2-Restored-PSP/issues/29) lavender tint in the hangar · [#30](https://github.com/goob472/Lego-Star-Wars-1-2-Restored-PSP/issues/30) vehicle partly invisible in the ending cutscene · [#41](https://github.com/goob472/Lego-Star-Wars-1-2-Restored-PSP/issues/41) power droids do not collect studs |
| Invasion of Naboo (Ep I ch 2) | [#33](https://github.com/goob472/Lego-Star-Wars-1-2-Restored-PSP/issues/33) blocker (above) · [#32](https://github.com/goob472/Lego-Star-Wars-1-2-Restored-PSP/issues/32) wrong vehicle models crossing, some without riders · [#16](https://github.com/goob472/Lego-Star-Wars-1-2-Restored-PSP/issues/16) column knocked down by a side bump? |
| Escape from Naboo (Ep I ch 3) | [#40](https://github.com/goob472/Lego-Star-Wars-1-2-Restored-PSP/issues/40) blocker (above): blaster shots do not hit the target |
| Other chapters | [#2](https://github.com/goob472/Lego-Star-Wars-1-2-Restored-PSP/issues/2) Retake Theed Palace six-pad door · [#3](https://github.com/goob472/Lego-Star-Wars-1-2-Restored-PSP/issues/3) Kashyyyk five-pad gate · [#4](https://github.com/goob472/Lego-Star-Wars-1-2-Restored-PSP/issues/4) boss fights against the PS2 · [#5](https://github.com/goob472/Lego-Star-Wars-1-2-Restored-PSP/issues/5) podrace played by a person · [#14](https://github.com/goob472/Lego-Star-Wars-1-2-Restored-PSP/issues/14) Ruin of the Jedi ball after a restart |
| Everywhere | [#7](https://github.com/goob472/Lego-Star-Wars-1-2-Restored-PSP/issues/7) bright textures · [#8](https://github.com/goob472/Lego-Star-Wars-1-2-Restored-PSP/issues/8) flicker on characters and decals · [#11](https://github.com/goob472/Lego-Star-Wars-1-2-Restored-PSP/issues/11) saves · [#12](https://github.com/goob472/Lego-Star-Wars-1-2-Restored-PSP/issues/12) real PSP hardware · [#13](https://github.com/goob472/Lego-Star-Wars-1-2-Restored-PSP/issues/13) Setup on Windows and macOS |

This table is a snapshot. The issue list is always the current one.

### Patterns seen so far

Look for these in the chapters nobody has reported on yet:
- **Force objects:** they move the wrong way, or the glow is in the wrong place (#26, #28, #33).
- **Colour changes with distance or camera angle:** a lavender tint, or a texture that changes (#20, #29, #36).
- **Things that are LSW1-specific and missing:**
  - tips and hint text (#27);
  - aimed shots: deflected bolts and blaster shots do not go to their target (#27, #40);
  - icons on panels (#24);
  - the opening crawl (#21);
  - rider characters on vehicles (#32).
- **Speeds and behaviour that differ from LSW1:** movement speed (#25), enemy AI (#22).

### Not a bug

Some things are intended and match LSW1. When you are unsure, say so in the report ("this may be intended"). A
developer will check it against LSW1 and close the issue as "not planned" if it is.

## 4. How to test a chapter

1. **Start it from the Diner door,** and note whether the opening crawl plays (#21).
2. **Play it through in story mode,** then in free play if you can.

   Use the characters LSW1 gives you; switch the way LSW1 lets you.
3. **For each area, compare with LSW1:**
   - enemies (do they attack, and how?);
   - Force objects (how they move, the glow, the studs they give);
   - character abilities (droid panels, jumps, deflecting shots);
   - tips on screen;
   - minikits (10 per chapter; the count when all are found);
   - cutscenes (missing models, wrong camera);
   - music and sounds (wrong, missing, repeating).
4. **At the end:** the results screen, the unlock of the next chapter, the return to the Diner, and the party you
   return with (#34).
5. **Watch for anything that changes with the camera:** walk around objects and look at them from far away and up
   close.

Record what you saw as you go (section 5). One problem per issue.

## 5. How to record an issue

### What a good report has

- **Title:** the place, then what is wrong, in one line. For example "Negotiations: droid panels do not show the
  required droid". Add "(high priority)" if it blocks progress, or "(low)" if it is cosmetic and minor, and the
  matching label (below).
- **Build and setup:** the release or commit, PPSSPP version and settings (backend, internal resolution), and the kind
  of save: a real playthrough, or the 100% save from section 2.
- **Where:** the chapter and the area within it ("the first hallway after the Force door"), and which characters you
  were playing.
- **What happens, and what LSW1 does instead.** If you are not sure what LSW1 does, say so.
- **How to see it again:** the steps, and whether it happens every time.
- **Related issues:** link them (`#20`) when it looks like the same cause.
- **A window capture.**

### Captures

- Capture **the emulator window only**: no desktop, taskbar or other windows.
- Do not use PPSSPP's own screenshot command for reports; use an operating system window capture.
- **On a high-DPI screen, check that the capture is the whole window and not a cropped corner.** A capture tool that
  ignores display scaling cuts it off.
- **For fast events** (things that cross the screen, cutscene glitches), take a burst of captures a fraction of a
  second apart. Attach the best frame plus a contact sheet of the burst.
- **For comparisons** ("correct from here, wrong from there"), put two crops side by side with a short label on each.
- **For tiny details** (counters, icons), add an enlarged crop next to the full capture.
- **Never include personal information.** That means names, e-mail addresses, account names and local folder paths,
  including in file names.

### Labels

- **bug:** something is wrong.
- **enhancement:** an improvement beyond LSW1.
- **question:** a decision for the maintainers.
- **high priority:** blocks progress (a chapter cannot be finished). Use it together with bug.
- **low priority:** minor or cosmetic; it does not block progress. Use it together with bug or enhancement.

If you cannot set labels, the maintainers will.

### Follow-ups

Keep follow-ups on the same issue as comments: a better capture, a second place it happens, a correction. If a note
you added turns out wrong, add a new comment that corrects it rather than editing history away.

## 6. Testing with an AI agent

An agent can save you most of the typing. It can drive the capture, write the report, file the issue, and look up
whether it is already known. These rules keep its reports useful.

### What to give the agent

- This guide, and the issue list (`gh issue list --repo goob472/Lego-Star-Wars-1-2-Restored-PSP`).
- What you saw, in your own words. The agent turns that into the report; it should not invent symptoms you did not
  describe.
- Where you are in the game, and which build you are running.

### Rules for the agent

- **The player's description is the source.** The agent may add what a capture clearly shows (for example, which
  characters are on screen), but it must mark guesses as guesses ("looks like", "possibly the same cause as #29").
- **Do not decide pass or fail from a picture alone.** Pictures illustrate a report. To *check* a fix, read memory
  through the debugger, or use the test scripts in
  `work/lsw1_levels/build/test` that check data.
- **Capture the window from the operating system,** with display scaling handled, and look at the capture before
  attaching it.
- **Do not press buttons in the game while the player is playing,** and do not close or restart their emulator
  without asking. Tools that change memory or saves (like the 100% save) are run only when the player asks.
- **Use the debugger instance's own port,** and never run two test emulators against the same memory stick at the
  same time.
- **No game data in issues or commits:** no extracted files, dumps or save states. Text and window captures only.
- **One issue per problem.** Check for an existing issue first, and add a comment there if it is the same thing.
- **Say what a note is based on:**
  - "from the player's report";
  - "from the capture";
  - "from reading the code (not confirmed in the game)".

### Filing issues from the command line

`gh issue create --repo goob472/Lego-Star-Wars-1-2-Restored-PSP --title "..." --label bug --body-file report.md`
creates the issue. `gh` cannot attach pictures, so add the capture as a comment through the GitHub web page: drag or
paste the image into the comment box. An agent that controls a browser can paste the file into the comment box the
same way. Then check with `gh issue view N --json comments` that the image link is there.

## 7. After a fix

When an issue is marked fixed, test it again on the new build and comment on the issue with:
- the build;
- what you did;
- whether it is gone.

Add a block to [TEST_NOTES.md](../TEST_NOTES.md) for anything you played by hand, using its template.
