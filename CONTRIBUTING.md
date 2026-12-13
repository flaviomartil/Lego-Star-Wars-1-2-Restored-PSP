# Contributing

Thanks for helping. Pull requests and issues are welcome. The project is under the [MIT License](LICENSE); by sending
a pull request you agree that your contribution is released under it.

## Rules that keep the repository legal

- **No game data, ever.** No ISOs, `BOOT.BIN`, `EBOOT.BIN`, `pspdat.dat`, `game.dat`, extracted or converted assets,
  built output or emulator folders. Everything made from game data is generated locally by the tools and stays out of
  git. `.gitignore` covers the usual paths; check `git status` before you commit.
- **Clean-room work only.** Notes and code describe how the games work. Do not paste decompiled or disassembled code
  from the games.
- **No personal information** in commits, file names or screenshots (real names, e-mail addresses, local paths,
  console or account names). Use a neutral commit author.
- Screenshots: take them from the emulator window, keep them to the game picture, and leave out desktop content.

## Where things are

| Folder | What it is |
|---|---|
| `LSW1-PSP/` | The LSW1 to PSP conversion tools and runtime hooks, from [Wheels56/LSW1-PSP](https://github.com/Wheels56/LSW1-PSP). Fixes to it are welcome here as pull requests |
| `work/lsw1_levels/` | The LSW1 level pipeline, per-area code and `STATUS.md` (the current state and open items) |
| `work/diner/` | Dexter's Diner |
| `work/net_src/` | Ad hoc co-op fixes |
| `tools/` | Build, archive and test tools |

Read [SETUP.md](SETUP.md) to build a test copy from your own legally obtained disc folders, and
[work/lsw1_levels/STATUS.md](work/lsw1_levels/STATUS.md) for what is done and what is open.

To test the mod and report problems (alone or with an AI agent), and to make a 100% save while some chapters are
blocked, read [docs/TESTING_GUIDE.md](docs/TESTING_GUIDE.md).

## Pull requests

1. Fork, then branch from `lsw1-faithful-port` (the working branch).
2. Keep a pull request to one topic. Say what it changes, which levels or areas it touches, and how you checked it.
3. Follow the project's rule: **match the original LSW1 behaviour as closely as possible**. Deliberate exceptions are
   listed in [RESTORED_FEATURES.md](RESTORED_FEATURES.md); add yours there, with the reason.
4. Test in PPSSPP and report what you ran. Passing from memory or data checks is stronger evidence than reading
   screenshots. Add a line to [TEST_NOTES.md](TEST_NOTES.md) for what you tested by hand.
5. Do not claim a human playthrough or a run on a real PSP unless someone did one.
