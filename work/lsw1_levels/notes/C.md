# Workstream C: LSW1 characters (table, unlocks, Dexter's shop, character data)

> **Superseded in part by notes/E1.md (the owner's decision, 2026-12-07):** LSW1 story wins / Dexter purchases no longer
> touch LSW2's character bits. Every LSW1 roster character has its own LSW1 entry (copies 304..358), id 255 is an
> unused placeholder (SebulbasPod is now 303), the table has 359 entries and the grid 182 records (cap and draw
> buffer raised). The "the owner to confirm" item in section 2 and the anakin_vader 212 grid record are gone.

Status (2026-12-07): the build passes (`sh work/lsw1_levels/build_lsw1.sh`, all inject.py checks, the 19 count sites
are verified by `post_chars.py --check`). Nothing was run in an emulator. Parts 1 and 3 are done. Part 2 is done
except one piece: what opens the shop at the Diner counter. That piece is listed under "Left" at the end.

## Files (all under work/lsw1_levels)
| file | what |
|---|---|
| tools/gen_chars.py | Generator. It runs first in the build. It writes OUT/gen/chars_lsw1_table.c and chars_lsw1_gen.h. It writes build/chars_lsw1.json once (`--refresh` rewrites it and keeps the existing ids). Extends work/diner/tools/gen_chars_ext.py. |
| build/chars_lsw1.json | Stable ids. 61 LSW1-only characters (242..302): name, folder, class, template donor, LSW1 price, unlock rule. Also LSW1's 56-entry roster, mapped to our ids, with rule, gate level and LSW2 grid type. Also Dexter 240 / WA-7 241. |
| src/chars_lsw1.c / .h | The moved per-character arrays and the unlock routing (3 replaced functions). Also the API for A2, the Dexter-shop enter/leave functions and the purchase wrap. |
| src/moves_chars.txt | Moves the table and 3 per-character arrays into the blob. |
| src/hooks_chars.txt | 3 `replace`, 1 `word` (grid pointer), 1 `wrap` (shop purchase). |
| src/game_syms_chars.txt | GAMEC_* names (prefixed so they cannot clash with other workstreams). |
| src/syms_drop.txt | **Appended** GAME_char_table and GAME_char_runtime (A1 owns the file; please keep these 2 lines). |
| tools/post_chars.py | Count patch 240 -> 303. Copy of work/diner/tools/char_count_patch.py with the same 19 sites; N comes from the json. |
| tools/lsw1_chars_install.py | Character data install, run on the PC. See "Run order". |

## 1. Table: 242 + 61 = 303 entries
- **Ids.** 0..239 are LSW2 (unchanged). 240 Dexter and 241 WA-7 are the Diner's entries, with the same templates and
  the same chars.json registry names. 242..302 are every LSW1 character whose name is not in LSW2's table: the 51
  used by the levels plus the 10 that only LSW1's character table lists. Order = LSW1 table order.
  - Done this way because .ai2 files and scripts can spawn any of them. The cost of an unused entry is only memory.
- **Template donors.** Picked per class, using LSW1-PSP charslots.WANT, by copying words +0x14/+0x18 (the class callbacks):
  - H: moseisleycitizen 164
  - K: cantinaband 167
  - D: BomarrMonk 179
  - G: Speeder_Land 10
  - T: cannon 129
  - W: clonewalker 13
  - A: ATAT 42
  - C: bantha 101
  - P: drevazan 173
  - V: XWing 31
  - J: theemperor 1
  - For V/J/A the text id and icon are set to -1, because LSW2 has no NPC entry of those classes.
  - darthsidious keeps theemperor's text id (0x6a) and icon. It is the only LSW1-only character that LSW1 lets you
    play. A "Darth Sidious" name needs a new text line (not done).
- **Moved arrays.** All are listed in src/moves_chars.txt:
  - table 0x245414: 44 refs
  - state array seg1 0x115f78 (= 0x3707f0, 240 x 0x11c): 14 refs. It is now moved instead of growing in place,
    because 0x188 spare bytes hold only 1 more entry.
  - models 0x381230: 5 refs
  - pointers 0x39d940: 4 refs
  - BH code reads the table and the state array by name (GAME_char_table, GAME_char_runtime = state + 0xec). Both
    names are dropped from the syms and defined as aliases into the moved arrays. Without that, BH's crowd/sitter code
    would read stale old storage.
- **Counts.** 19 sites go to 303 (same list as the Diner). Raised:
  - APICharacterSysInit 0xf5ba8 (its arrays are allocated from it)
  - 10 name lookups
  - loops 0xf71cc, 0xf7350, 0x11427c, 0x1fecf8
  - bounds 0xfa614, 0x100b78, 0x110c24, 0x1dfa1c (the shop purchase bound)
  - Kept at 240: 0xffadc, 0x15228c, 0x152324, 0x1dec54 (reasons in post_chars.py).
  - I re-scanned every `slti x,240` and `ori x,zero,0xf0` in text.dis; there are no other character sites.
- **Memory.** About 112 KB more blob: state 86 KB, table 22 KB, rest small. The old storage (about 87 KB) is left unused.

## Save bitfields and unlock routing (how LSW2 does it, found here)
- **The grid.** Word 0x24a480 points to 0x24992c: 126 x 16-byte records, terminated by -1.
  - Record layout: {s16 id, u8 type, s8 level, u32 price, u32 code hash, char *code}.
  - Struct fields: +6 count, +8 count without type 4, +0xa first shop index.
  - The boot loop 0x114144 caps the grid at 128 records. 0x127644 copies it into arena lists.
  - The shop price comes from the character's .txt (state + 0xa0, written over grid +4 at 0x127714).
  - Each character's grid slot is in state + 0xec (0x11427c via 0xff92c).
  - Types:
    - 0 = buy
    - 1 = story (unlock bit only)
    - 2 = buy after level <lvl> story is complete (save rec + 1)
    - 3 = all 3 episodes complete
    - 4 = unlock bit only, and excluded from the counts and from the Cantina shop. **These are all 46 prequel
      characters (Qui-Gon, Padmé, Jango, ...): PSP LSW2 never unlocks them.**
    - 5 = special
- **The three functions** (now replaced 1:1 in C, plus an LSW1 branch):
  - 0xff61c: available-to-pick-or-buy
  - 0xff7a0: usable. It returns 1 for a minikit vehicle, 2 for bonus, 3 for the unlocked list, 4 for extras.
  - 0xff964: unlock. It appends to the s16[128] list 0x24a37c (count gp-0x4950, full at 0x80) and sets save bits
    +0x3a0/+0x380. Those are 256-bit fields, so they cannot hold ids >= 256, and ids 242..255 would be wrong too.
  - **Ids >= 242** go to lsw1_char_unlocked / _bought / _set_unlocked / _set_bought (A2). A purchase (return address
    0x1dfa54) sets "bought"; everything else sets "unlocked".
  - Weak stubs keep the link working until A2's lsw1_save.c exists.
- **Other bitfields checked:**
  - Save +0x358 (64 bits, indexed by Cantina shop item position): never touched for Dexter's list (purchase wrap).
  - 0x1e3d34 (shop code entry) sets +0x3a0 by item id. It is only reachable through a matching cheat-code hash; ours are 0.
- **Grid now 128 records** (the engine's maximum): the 126 LSW2 records unchanged and in order (Cantina item indices
  and save bits stay valid), plus 2 records:
  - darthsidious 242
  - anakin_vader 212. It is in LSW1's roster but LSW2 has no grid record for it.
  - Both are type 4, so they are never in the Cantina shop and never counted in LSW2 totals. They appear in the
    free-play grid once unlocked or bought.
  - BH code reads the same grid pointer (GAME_model_table_ptr).

## 2. LSW1-way unlocks
- **LSW1's own data** (LSW1 ELF 0x35f5b8, 56 records {char, type, gate level, price}, decoded here):
  - 25 story characters: unlocked by playing (price 0).
  - 31 buyable characters, at LSW1 prices: Gonk 250, PK 350, ... Grievous 200000, Darth Sidious 150000. Each is
    gated by an LSW1 level (type 2) or "special" (type 3, Sidious only).
  - **Only Darth Sidious is LSW1-only.** The other 55 are LSW2 characters, and 51 of them are LSW2's locked type-4
    prequel set. The other 60 LSW1-only characters (vehicles, Watto, Sebulba, Gungan, Kaminoans, ...) were never
    playable in LSW1. So they have no LSW1 unlock or price: unlock = "none" in the json. If the owner wants them
    buyable, that is a new decision with invented prices.
  - Dexter's list can grow to 64 items. The grid cannot grow past 128 without raising 0x114144 and checking the
    arena lists.
- **Story.** A2 calls `lsw1_chars_story_unlock_name(name)` (src/chars_lsw1.h) for every name in the manifest's level
  "unlocks". **Those names are all LSW2 characters.** The function does this:
  - ids >= 242: `lsw1_char_set_unlocked`
  - LSW2 ids: the game's own unlock 0xff964, i.e. the LSW2 character bits and list, exactly what LSW2's story and
    shop unlocks do, and what the PS2 "Use Old Save" did for the same characters.
  - **the owner to confirm**: unlocking an LSW2 prequel character through LSW1 play writes LSW2's character bits. They
    are not LSW1-only characters, and the SPEC API takes only ids >= 242.
  - LSW2 % is unaffected, because type 4 is excluded from the counts. The Diner purchase wrap also takes back the
    +1 that 0x1dfa64 adds to save +0x3d0.
- **Dexter's shop list** (`lsw1_shop_grid`, generated): LSW1 order and prices.
  - type 0: buy at any time
  - type 2: buy after our level id's story (LSW1 gate index -> code -> manifest id; native 29-31 use LSW2's records)
  - type 6 (ours): after every LSW1 story chapter. Used for Sidious; my reading of LSW1 type 3, a guess.
- **Implemented:**
  - lsw1_char_avail applies these rules while `lsw1_shop_active` is set.
  - lsw1_shop_enter swaps the grid pointer and counts, and fills the shop page items 0x382180 (stride 0x5c) itself:
    name, id, bought = usable now, LSW1 price. It does not call the Cantina's scene-bound init 0x1e254c.
  - lsw1_shop_leave restores them.
  - The purchase wrap 0x1dfc24 shows the item as type 2 during 0x1df78c, so no +0x358 bit is set. Studs are still
    paid and the item is still marked bought.
- **How LSW2's Cantina shop works** (found here):
  - Shop = game mode 0xe in the mode table 0x24a670 (draw 0x10d714, update 0x10d4f4).
  - Menu handler gp-0x5024: 0x1e0528 is the main menu (characters / extras / codes), 0x1e2fdc is the item grid.
  - Page items are built once at Cantina init (0x1e254c from hub init 0x152798; character page loop 0x1e2684..0x1e2944,
    at most 64 items). 0x1df63c refreshes the ids.
  - Purchase 0x1df90c: avail 0xff61c -> studs check 0x1df75c (save +0x3cc >= price) -> unlock 0xff964 ->
    pay/mark 0x1df78c (studs -= price, +0x4b = 1, +0x358 bit).
  - It is opened from the Cantina area's per-frame hook 0x1569e8 (area 176 record +0x1c) at 0x156c6c..0x156dec:
    - Condition: a player with +0x291 set, no action (+0xd7d == -1) and +0x295 == 0xe ("being served").
    - Then: save copy 0x408 bytes to 0x383e48, gp-0x59e8 = 1, 0x14ed50(1), 0x140d20(), 0xc2738(0xe, -1, -1).
  - Counter locators: CounterA_%d / CounterB_%d, up to 4 pairs, found at hub init 0x152174..0x152204. The AI names
    are "Area", "ServingCustomer" and "ServePlayer". The barman is char 16 at "Barman_Origin", script "barman" (0x1526ec).
- **Why the Diner shop pad walked the player** (LSW1-PSP, hub on area 176). This is a deduction from the data, not
  verified in an emulator:
  - LSW1's map_e.ai2 has COUNTERA_0..2 / COUNTERB_0..2 at x -7.0..-8.5, z 0.18..1.0. That is exactly the studded pad.
    (Wrong, issue #35: these are where customers stand at the counter; the shop pad is map_e.ter's one floor-type
    0x1b quad, see "Shop trigger (D1)".)
    The two points the player was walked between are next to them.
  - LSW2's counter code found those 3 pairs and put the player into its "go to counter, wait to be served" loop.
  - The serve that ends the loop never happens. The barman (char 16 at Barman_Origin) is never spawned there, and
    LSW1's Dexter runs dexter.scp. Its `SetCounterLocator` (also in party.scp, with `CallDexter`) is an LSW1-only
    script command; the string is absent from LSW2's BOOT.
  - So +0x295 never becomes 0xe and the shop never opens.
  - In our Diner (area 59) none of the Cantina area hooks run (area 59's +0x14..+0x28 are 0). So the counter
    currently does nothing at all.

## 3. Character data (run on the PC)
Run order: LSW1-PSP extract steps, then Diner install, then this tool, then the build, then add_files.
```
cd LSW1-PSP
python ..\work\lsw1_levels\tools\lsw1_chars_install.py ..\work\lsw1_levels\build\lsw1chars
cd ..
sh work/lsw1_levels/build_lsw1.sh          (gen_chars.py reads build\lsw1chars\chars.json: table strings = registry)
python work\diner\tools\add_files.py <in pspdat.dat> <out pspdat.dat> @<levels pairs> @work\lsw1_levels\build\lsw1chars\pairs_chars.txt
```
- It installs Dexter, WA-7 and the 61 with LSW1-PSP's install_lsw1_native: ghg2phg, own skeleton + LSW1 animations,
  or re-bound to an LSW2 skeleton. There is no donor replacement. It refuses any LSW2-named collision.
- It writes one charstxt.fpk with LSW2 + all 63. For the LSW1 build it supersedes the Diner's pairs_chars.txt.
- report.json lists characters that could not be installed. A missing one keeps its table entry, but the engine
  cannot load it.
- Not run here: the LSW1 character files exist only on the PC.

## Verified offline
- Build OK.
- MOVE counts 44/14/5/4.
- inject's loader simulation passed.
- The grid word was redirected.
- All 19 count sites read 303 (`post_chars.py --check`).
- The json was regenerated twice with the same ids.
- The replaced functions were ported instruction by instruction (addresses in the comments).
- The return-address test compiles to a saved $ra compare.
- Note: a C `switch` became a jump table that inject.py cannot relocate, so rec_rule uses bit tests.

## Left (shop)
1. **Counter trigger in area 59.** On the counter pad (COUNTERA/B box) plus the action button: call
   `lsw1_shop_enter()`, then open mode 0xe exactly like 0x156d84..0x156dec.
   - This needs a hook point that runs in the Diner. The Cantina's per-frame area hook is the only existing one,
     and the "no polling" rule needs the owner's view.
   - Better option: the Diner's area init, adding an LSW2 trigger/AI script on the pad, if LSW2 has a script command
     that opens the shop (not found yet).
2. **Shop exit.** Hook the exit of mode 0xe (update 0x10d4f4: gp-0x65d0 path 0x10d478, or the menu close in
   0x1e0528) and call `lsw1_shop_leave()`.
3. **Menu pages.** Restrict the menu to the characters page in the Diner. The extras/codes pages are filled only by
   the Cantina init 0x1e254c and use Cantina-scene objects (0x15808 lookups).
4. **Emulator checks** (the owner):
   - character page names and prices
   - studs payment
   - bought state after a save/load
   - free-play grid showing the prequel characters after an LSW1 unlock
   - 128-record grid layout

## For other workstreams
- **A2:**
  - Call `lsw1_chars_story_unlock_name()` for the manifest "unlocks".
  - lsw1_char_* must accept ids 242..302 (61 characters; index by id-242, or size for at least id 302).
  - lsw1_level_rec(level) must return 0 for levels it does not own.
- **A1:** keep my two lines in src/syms_drop.txt.
- **Diner thread:** nothing needed. Our build carries its own 240/241 entries (same templates, reads its chars.json).
- **Text:** "Darth Sidious" currently shows theemperor's name/icon (text 0x6a).

## Shop trigger (D1)
Status (2026-12-07): done in code; build passes (`sh work/lsw1_levels/build_lsw1.sh`: inject "all checks passed",
LSW1 build OK) and `python3 work/lsw1_levels/tools/verify_tables.py` prints VERIFY OK. Not run in an emulator.
Closes "Left (shop)" items 1-3 above. C's files are unchanged.

**Files:** `src/lsw1_shop2.c`, `src/hooks_shop.txt` (2 hooks), `src/game_syms_shop.txt` (GAMED1_* names).

**How the Cantina really opens its shop (correction to section 2 above).**
- Area 176's record has a per-frame area callback at +0x1c (0x1569e8). The engine calls record+0x1c every frame
  from 0x1263f0 (record = cur_area+0x12c, a0 = area). The open logic is at 0x156c14..0x156dec.
- The test is a human player (+0x20c & 0x80), on the ground (+0x291), idle (+0xd7d == -1), with **+0x295 == 0xe**.
  +0x295 is the **floor surface type**, not a "being served" state. 0xf8674 -> 0x1335e0 writes it from the floor
  poly (0x5ebc4 = hit +0x60). The surface table 0x2533b8 has 32 types. BH's pad uses the same test with type 0x14
  (bh_menu.c, wrap 0x156f40).
- The barman (char 16, "barman" AI, ServingCustomer/ServePlayer) plays **no part in opening the shop**. The callback
  only hides the HUD when a player is near him and moves the ServePlayer locator. So Dexter is not needed for the
  shop. Making him play the barman's walk-to-the-customer role is cosmetic and not done: dexter.scp's
  SetCounterLocator is LSW1-only, and his visibility is being investigated separately.
- **Why the Diner counter did nothing:**
  - Area 59's record has no callbacks.
  - LSW1's map_e.ter has no counter surface. It has only types 0x00/0x02/0x0d/0x16/0x1a/0x1b, and no 0x0e.
- **Other parts of the open sequence:**
  - Re-arm: exit 0x10d478 sets byte 0x25de2c. It is cleared only once nobody stands on the pad.
  - Cooldown: 0x34bf58 is set to 0.6 s at exit and counts down by dt.
  - Shop-open flag: gp-0x59e8.
  - Save shadow: 0x383e48.
  - Then ui_enter/ui_leave and menu_push(0xe,-1,-1).

**What D1 adds (one-time setup at Diner load, plus the stock per-frame slot):**
- **Hook 0x12fd74** (area start 0x12f958, just before the area-init callback record+0x14 is read). Displaced
  `lw a0,0x12c(s2) ; lw a0,0x14(a0)`. It is reached on every area start (no branch in 0x12f958 skips it).
  - In area 59 as the Diner (fr_on, !bh_on), it does these once per load:
    - zeroes the stale Cantina "shop_cam" pointers gp-0x48f0/-0x48ec. Otherwise camera 0xa at 0x108344 would read
      Cantina-scene memory. With them zeroed, the normal camera stays.
    - installs `lsw1_diner_tick` at area 59's record +0x1c.
  - Any other area start removes it again. Area 59 as the stock Episode4Ending_A gets its stock 0 back.
- **lsw1_diner_tick:** a 1:1 port of 0x156c14..0x156dec. The only change is the floor type: 0xe becomes LSW1's 0x1b.
  LSW1's Diner frame 0x24f008 opens its shop (menu 0xc) when a human player (+0x204 & 0x80) is on the ground
  (+0x27d), idle ((+0xec8)->+0x7db == -1) and on floor type 0x1b (+0x281): the Cantina's test. map_e.ter has one 0x1b quad, the grey-outlined
  pad (x -0.42..0.69, z 0..4.23). Until issue #35 the test was a box around the COUNTERA/B locators plus 0.4 (a guess:
  those are where customers stand at the counter), so the shop opened from out in the room. It uses the same globals:
  open flag + HUD hide, re-arm, cooldown, 0x10ac38 == -1.
  - **Why it is per-frame:** the stock trigger is a per-frame poll in exactly this engine slot. There is no
    event. It runs only while the Diner is loaded, and costs a few compares per frame.
  - **Open:** `lsw1_shop_enter()` (C), the shadow copy, flag, ui_enter/leave, menu_push(0xe), then the same four
    gp writes as 0x156de0..0x156dec.
- **Characters page only:** the menu state is written as the main menu 0x1e0528 leaves it after selecting page 1
  (0x1e0a24..0x1e0b64):
  - handler 0x1e2fdc, draws 0x1e45bc/0x1e223c, page vars gp-0x45d4/-0x5990 = 1, plus the init values of 0x1e0d88.
  - Under the grid on the handler stack is `lsw1_shop_menu_close` (handler = 0, return 5, like the main menu's Back
    at 0x1e0ba4). So Back from the grid closes the shop, through the normal path (save-changes prompt included).
  - The main menu and its hints/extras/codes pages, which hold Cantina-scene data, are never shown in the Diner.
  - The page-1 carousel (0x3ab488 s32[7] indices, 0x3ab4a8 vec3[7] from 0x3ab370) is rebuilt for C's 31-item count,
    as in the Cantina init 0x1e2c84..0x1e2d34. Stale Cantina indices would point past the list.
- **Hook 0x10d478** (entry of the shop exit routine, the single exit of mode 0xe: 0x10d51c/0x10d668/0x10d6ec).
  Displaced `addiu sp,sp,-0x20 ; ori a0,zero,1`. It calls `lsw1_shop_leave()` when the Diner shop is active. The area
  init also calls leave if it is somehow still active.

**Verified offline:**
- Both sites patched to `j tramp ; nop` in the output.
- No other hook file touches them. Neither is a delay slot or a branch target, and no reloc is involved.
- 0 $gp uses and no f20+ / sdc1 in lsw1_shop2.o. A first version did hit inject's $gp check through inlining. The
  float helpers are now noinline leaves.
- All gp offsets were recomputed: gp = 0x262868.

**Open risks / for the owner's emulator test:**
1. Walk onto the grey-outlined pad (floor type 0x1b). The shop should open
   directly on the characters carousel with LSW1 names and prices, and the normal camera should stay. Back should
   close it. The shop should not reopen until you step off and wait about 0.6 s.
2. The grid draws (0x1e45bc/0x1e223c/0x1e141c/0x1e1914) were not traced in full for Cantina-scene pointers. If the
   Diner shop crashes or draws garbage, look there first (page records 0x3a83d0 +0x50.. hold Cantina 0x15808 lookups).
3. (Done, issue #35) The pad is LSW1's own floor type 0x1b, no longer a guessed box.
4. Co-op: only the host's area callback runs this; the client was not looked at.
