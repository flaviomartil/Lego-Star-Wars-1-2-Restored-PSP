# Lego Star Wars 1&2 Restored PSP

A mod for the PSP version of *LEGO Star Wars II: The Original Trilogy* (USA, ULUS-10155). It restores features
that the PSP version lost compared to the PS2 version, fixes ad hoc co-op, and ports the levels of the first game,
*LEGO Star Wars: The Video Game* (PS2), into the LSW2 PSP engine.

This is an unofficial fan project. It is not affiliated with or endorsed by TT Games, LEGO, Lucasfilm or Sony.

**This repository contains no game data.** It holds only our own source code, build and conversion tools, test
scripts and notes. To build the mod you need your own dumps of the discs (see [Building](#building)).

## Features

The pictures were taken in PPSSPP at 1080p internal resolution. Click one for full size.

### Bounty Hunter missions (restored)

The ten Bounty Hunter missions from the PS2 version are back, started from the Bounty Hunter room in the Cantina.

<table>
<tr><td><img src="docs/screenshots/bh_table.jpg" width="420" alt="Han Solo and Greedo at the table"></td><td>Han Solo and Greedo sit at the table in the Bounty Hunter room.</td></tr>
<tr><td><img src="docs/screenshots/bh_menu.jpg" width="420" alt="Bounty Hunter mission menu"></td><td>The Bounty Hunter Missions menu, opened next to the table.</td></tr>
<tr><td><img src="docs/screenshots/bh_mission.jpg" width="420" alt="Bounty Hunter mission running"></td><td>A mission in progress: the party of six bounty hunters and the mission timer.</td></tr>
</table>

### Route to Dexter's Diner

A wooden walkway on the edge of the island outside the Cantina leads to Mos Eisley in a free roam mode (no
enemies), and from the Millennium Falcon on to Dexter's Diner, the hub of the first game.

<table>
<tr><td><img src="docs/screenshots/walkway.jpg" width="420" alt="Walkway at the tip of the island"></td><td>The walkway at the far tip of the island outside the Cantina.</td></tr>
<tr><td><img src="docs/screenshots/walkway_on.jpg" width="420" alt="On the walkway"></td><td>On the walkway. Crossing it loads Mos Eisley.</td></tr>
<tr><td><img src="docs/screenshots/mos_eisley.jpg" width="420" alt="Mos Eisley free roam"></td><td>Mos Eisley Spaceport in free roam mode.</td></tr>
<tr><td><img src="docs/screenshots/falcon.jpg" width="420" alt="Millennium Falcon in the docking bay"></td><td>The Millennium Falcon in the docking bay at the end of Mos Eisley. Boarding it loads Dexter's Diner.</td></tr>
<tr><td><img src="docs/screenshots/pause_menu_cantina.jpg" width="420" alt="Cantina pause menu with the Diner entry"></td><td>New pause menu entry in the Cantina: "Dexter's Diner" goes straight to the Diner, without the walk.</td></tr>
<tr><td><img src="docs/screenshots/pause_menu.jpg" width="420" alt="Free roam pause menu with the Diner entry"></td><td>The same entry in free roam Mos Eisley.</td></tr>
<tr><td><img src="docs/screenshots/diner.jpg" width="420" alt="Dexter's Diner"></td><td>Dexter's Diner, with the doors to the episodes of the first game.</td></tr>
<tr><td><img src="docs/screenshots/diner_wa7.jpg" width="420" alt="WA-7 in the Diner"></td><td>The waitress droid WA-7 on her round at the counter.</td></tr>
</table>

### Ad hoc co-op fixes and additions

The wide pictures show both consoles of one co-op session, player 1 on the left and player 2 on the right.

<table>
<tr><td><img src="docs/screenshots/coop_lobby.jpg" width="420" alt="Wireless Lobby on two consoles"></td><td>Hosting and joining through the Wireless Lobby. Joining no longer times out on slow links, and a failed connection now ends with a message instead of a hang.</td></tr>
<tr><td><img src="docs/screenshots/coop_cantina.jpg" width="420" alt="Two players in the Cantina"></td><td>Both players in the Cantina, in step on both consoles.</td></tr>
<tr><td><img src="docs/screenshots/coop_bh_menu.jpg" width="420" alt="Bounty Hunter menu in co-op"></td><td>The Bounty Hunter menu in co-op, open on both consoles. Both players confirm the mission.</td></tr>
<tr><td><img src="docs/screenshots/coop_input_delay.jpg" width="420" alt="Co-op input delay option"></td><td>New option: Co-op Input Delay, for smoother play over slower connections.</td></tr>
</table>

The network fixes are listed in [work/net_src/README.md](work/net_src/README.md): longer join timeouts, a slower
resend interval, a larger receive queue, watchdogs for stuck connects and stalled frame sync, and guards against
two crashes when the message pool or the reorder buffer is full.

### LEGO Star Wars 1 levels in the LSW2 engine

The levels of the first game are converted from the PS2 disc at build time (scenes, textures, animations,
characters, scripts, music) and run on the LSW2 PSP engine, with per-area code ported for bosses, vehicle levels,
set pieces and level endings.

<table>
<tr><td><img src="docs/screenshots/lsw1_negotiations.jpg" width="420" alt="Negotiations"></td><td>Episode I: Negotiations</td></tr>
<tr><td><img src="docs/screenshots/lsw1_escape_naboo.jpg" width="420" alt="Escape from Naboo"></td><td>Episode I: Escape from Naboo</td></tr>
<tr><td><img src="docs/screenshots/lsw1_podrace.jpg" width="420" alt="Mos Espa Pod Race"></td><td>Episode I: Mos Espa Pod Race</td></tr>
<tr><td><img src="docs/screenshots/lsw1_retake_theed.jpg" width="420" alt="Retake Theed Palace"></td><td>Episode I: Retake Theed Palace</td></tr>
<tr><td><img src="docs/screenshots/lsw1_darth_maul.jpg" width="420" alt="Darth Maul"></td><td>Episode I: Darth Maul</td></tr>
<tr><td><img src="docs/screenshots/lsw1_kamino.jpg" width="420" alt="Discovery on Kamino"></td><td>Episode II: Discovery on Kamino</td></tr>
<tr><td><img src="docs/screenshots/lsw1_jedi_battle.jpg" width="420" alt="Jedi Battle"></td><td>Episode II: Jedi Battle</td></tr>
<tr><td><img src="docs/screenshots/lsw1_gunship.jpg" width="420" alt="Gunship Cavalry"></td><td>Episode II: Gunship Cavalry</td></tr>
<tr><td><img src="docs/screenshots/lsw1_dogfight.jpg" width="420" alt="Battle over Coruscant"></td><td>Episode III: Battle over Coruscant</td></tr>
<tr><td><img src="docs/screenshots/lsw1_grievous.jpg" width="420" alt="General Grievous"></td><td>Episode III: General Grievous</td></tr>
<tr><td><img src="docs/screenshots/lsw1_kashyyyk.jpg" width="420" alt="Defense of Kashyyyk"></td><td>Episode III: Defense of Kashyyyk</td></tr>
<tr><td><img src="docs/screenshots/lsw1_ruin.jpg" width="420" alt="Ruin of the Jedi"></td><td>Episode III: Ruin of the Jedi</td></tr>
</table>

### Story flow of the first game

<table>
<tr><td><img src="docs/screenshots/pause_menu_lsw1.jpg" width="420" alt="Pause menu in an LSW1 level"></td><td>Inside the LSW1 levels the pause menu leads back to Dexter's Diner instead of the Cantina.</td></tr>
<tr><td><img src="docs/screenshots/status_screen.jpg" width="420" alt="LSW1 status screen"></td><td>The status screen after a chapter, as in the first game: "Continue Story", "Dexter's Diner" and the hint about the newly opened episodes.</td></tr>
<tr><td><img src="docs/screenshots/story_ending.jpg" width="420" alt="Ending of Episode I"></td><td>The last chapter of an episode leads to that episode's ending (here Episode I).</td></tr>
<tr><td><img src="docs/screenshots/lsw1_credits.jpg" width="420" alt="Credits of the first game"></td><td>After the ending come the credits of the first game, then the Diner.</td></tr>
</table>

### Other additions

- LSW1 music in every LSW1 level.
- Optional HD texture variant built from the PS2 textures, for PSP models with extra memory
  ([work/hd_tex/README.md](work/hd_tex/README.md)).
- Studs collected in free roam are banked on exit.
- A "Dexter's Diner" entry in the pause menu of the Cantina and of free roam Mos Eisley loads the Diner directly.
- The build can also write the game as an ISO image for a PSP with custom firmware (`--iso`).

## Requirements

The mod needs a PSP-2000, PSP-3000 or PSP Go with extra memory enabled in the custom firmware. The PSP-1000 is not
supported. It also runs in PPSSPP.

## Building

You need your own extracted discs (LSW2 PSP ULUS-10155, LSW2 PS2 SLUS-21409, LSW1 PS2 SLUS-21083) and a few free
tools. [SETUP.md](SETUP.md) lists them and walks through the build. In short:

```
python tools/full_build.py --dev --lsw2-psp DIR --lsw2-ps2 DIR --lsw1-ps2 DIR --out OUTDIR --work WORKDIR
```

The build extracts the discs, rebuilds the LSW2 base mod, compiles the code patches (C compiled for MIPS with Zig
and injected into the game executable by `tools/inject.py`), converts the LSW1 data and writes a game folder that
runs in PPSSPP or on a PSP with custom firmware.

## Layout

| Path | Contents |
|---|---|
| `tools/` | Build pipeline, archive and ELF tools, code injector, emulator test harness |
| `work/bh_src/`, `work/bh_map/` | Bounty Hunter restoration: source and reverse engineering notes |
| `work/net_src/` | Ad hoc co-op network fixes |
| `work/diner/` | Walkway, free roam mode and Dexter's Diner route |
| `work/lsw1_levels/`, `work/lsw1_areacode/` | LSW1 level pipeline and ported per-area code |
| `work/hd_tex/` | Optional HD texture variant |
| `LSW1-2-restored-psp/` | The released LSW2 base mod (1.0.0-rc.1) as deltas, and the delta and archive tools the build uses |
| `LSW1-PSP/` | LSW1 to PSP conversion tools and the engineering log (`PORT_NOTES.md`) |
| `PROJECT_NOTES.md` | How to place a custom object in a level |
| `docs/screenshots/` | The pictures on this page |

## Credits

- [LSW1-PSP](https://github.com/Wheels56/LSW1-PSP) by Wheels56: the original port of *LEGO Star Wars: The Video
  Game* to the LSW2 PSP engine. The `LSW1-PSP/` folder (conversion tools, runtime hooks and `PORT_NOTES.md`) comes
  from that project, and the LSW1 level pipeline here builds on it.
- [PPSSPP](https://www.ppsspp.org/): emulator used for testing; the opcode table in `tools/allegrex_check.py` is
  derived from its source.

## License and legal

The code and documentation of this project are under the [MIT License](LICENSE). The project is a collaboration with
the author of [LSW1-PSP](https://github.com/Wheels56/LSW1-PSP); both repositories use MIT so code can move between them
([discussion](https://github.com/Wheels56/LSW1-PSP/issues/1)). The MIT License does not cover the third-party material
listed below, which keeps its own terms, nor the games, which belong to their owners.

LEGO, Star Wars and the games are the property of their owners. This repository contains no game files or
assets, apart from the screenshots on this page, which show the mod running. The reverse engineering notes
describe how the games work; files made from game data or game code are created locally by the tools and are not
committed.

Third-party material: the opcode table in `tools/allegrex_check.py` is derived from PPSSPP (GPL 2.0 or later);
`tools/atracdenc/atracdenc-0.2.3-lsw.patch` is a patch for atracdenc (LGPL 2.1); the `LSW1-PSP/` folder comes from
the LSW1-PSP project credited above.

## Contributing

Pull requests and issues are welcome: see [CONTRIBUTING.md](CONTRIBUTING.md). Hand-testing is recorded in
[TEST_NOTES.md](TEST_NOTES.md).

## Status

Work in progress: expect bugs. All planned features of the LSW1 port are built, but it is not finished and not
fully faithful to the original yet. The audit of 2026-12-10 (True Jedi targets, droid panels, the Free Play partner
and the other "missing from LSW1" items) is done. A second round of audits on 2026-12-12 found more, from a script
condition that kept Jedi Battle from progressing to door collision, special visibility and rendering details. Most of
it is fixed now (among them the Vader duel ending, locked doors that opened by themselves, objects LSW1 hides at the
start, the Droid Factory conveyor, pressure pads and area restarts); the list and the state of every item are in
[work/lsw1_levels/REVIEW_2026-12-12.md](work/lsw1_levels/REVIEW_2026-12-12.md). Testing is
by automated checks in PPSSPP plus the owner's play tests: nobody has played it through from start to finish, and it
has not been run on a real PSP. The current state and known limits are in
[work/lsw1_levels/STATUS.md](work/lsw1_levels/STATUS.md). To build a test copy and help with testing, see
[SETUP.md](SETUP.md).
