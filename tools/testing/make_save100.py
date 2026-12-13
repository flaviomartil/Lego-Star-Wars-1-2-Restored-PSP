r"""Build a 100% save (LSW2 + LSW1) from scratch, for testing while progression blockers are open.

No game, emulator or existing save is needed: the tool writes a new save folder for PPSSPP.

    python tools/testing/make_save100.py <SAVEDATA folder> [--slot N]
    python tools/testing/make_save100.py "C:/PPSSPP/memstick/PSP/SAVEDATA" --slot 1
        -> creates <SAVEDATA>/ULUS10155USER  1/ (SAVEDATA.DAT + PARAM.SFO); refuses to overwrite unless --force.

Then start the game, choose Load Game and pick the slot (it shows "Progress: 100.0%").

How it works
  * File (analysis: work/bh_map/spec_save.md, work/lsw1_levels/notes/A2.md):
        u32 header = progress points (u16 SAVE+0x3d0) | SAVE 0x408 bytes | u32 sum of the 0x102 SAVE words
        | LSW1 tail 0x400 bytes: 'LSW1' u16 version u16 len | payload | u32 sum of the words before it | zero padding
  * PARAM.SFO declares the data unencrypted (SAVEDATA_PARAMS all zero), so PPSSPP hands the file to the game as it is.
    The game's next save is written the normal, encrypted way. A real PSP may not accept an unencrypted save; this is
    for PPSSPP.
  * SAVE starts from the game's new-game state (the values its new-game code sets) and then gets every completion
    item the % counter counts, plus studs and gold bricks:
      LSW2 chapters story, free play, True Jedi, all minikits; bonus chapters done; the six timed
      challenges beaten (best time 90% of the limit);
      the three race records done; all characters unlocked and bought; all extras; the completion bit sets;
      the ten Bounty Hunter missions done.
    Left at new-game values: options, custom character names and parts, "hint seen" bits
    (so the tips still show), time played.
  * LSW1: every chapter (levels 32-45, 50-52) unlocked and done in story and free play with True Jedi and all
    minikits; the bonus level (49) done; all LSW1 characters unlocked and bought; all Dexter's shop codes, hints and
    extras. The ending records (46-48) are never played and do not count.
  * Minikit pickups inside levels (the per-area "picked up" bits) are left clear on purpose, so the canisters still
    appear for testing; each chapter still counts all 10 as found.
"""
import argparse, os, struct, sys

GAME_ID = "ULUS10155"

# ---------------------------------------------------------------- LSW2 SAVE block (0x408 bytes, SAVE = 0x36e880)
SAVE_SIZE = 0x408
# new-game state: (offset, bytes) runs, everything else zero (BOOT 0x11004c / 0x113ef4 init values)
NEW_GAME = [
    (0x001, "05000001010008060a0100000001"),            # options
    (0x1a0, "01"),                                     # chapter 0 unlocked
    (0x1aa, "1644"), (0x1b6, "3444"), (0x1c2, "3444"), (0x1ce, "2544"), (0x1da, "1644"), (0x1e6, "d243"),
    (0x1fe, "9643"), (0x20a, "9643"), (0x216, "1644"), (0x222, "1644"), (0x22e, "1644"), (0x23a, "1644"),
    (0x246, "1644"), (0x252, "1644"), (0x26a, "9643"), (0x276, "b443"), (0x282, "1644"), (0x28e, "1644"),
    (0x29a, "6144"), (0x2a6, "1644"), (0x2b2, "1644"), (0x2be, "1644"), (0x2d6, "d243"), (0x2e2, "9643"),
    (0x2fc, "01"), (0x308, "01"), (0x314, "01"),       # records 29-31 unlocked
    (0x326, "6145a08601"), (0x336, "6145a08601"), (0x346, "6145a08601"),   # race records: 3600.0, 100000
    (0x368, "0905000a0000040003000000060402060000050003"),                 # custom character parts
    (0x382, "04"), (0x394, "0c"), (0x399, "04"),       # starting characters (unlocked bits)
    (0x3a2, "04"), (0x3b4, "0c"), (0x3b9, "04"),       # starting characters (bought bits)
    (0x3c3, "01"),                                     # extras bit 24
    (0x3dc, "504c4159455220312020202020202000504c4159455220322020202020202000"),   # "PLAYER 1", "PLAYER 2"
]
REC = 0x1a0                       # 32 x 12-byte chapter records: +0 unlocked +1 story +2 TJ story +3 TJ free play
DONE = bytes.fromhex("01010101010a0101")            # +4 all kits +5 kit count +6 +7 ; +8 float time limit (kept)
STORY = [0, 1, 2, 3, 4, 5, 9, 10, 11, 12, 13, 14, 18, 19, 20, 21, 22, 23]    # Episodes IV-VI, 6 chapters each
BONUS_UNLOCKED = [7, 8, 16, 17, 25, 26]             # timed challenge records (+8 = best time)
BONUS_DONE = [27, 29, 30, 31]                       # unlocked + done
RACE = 0x320                                         # 3 x 16 bytes, +0xc = done
COMPLETION_BITS = (0x350, "e03f000000000000ffffffffff0f0000ffffff0000000000")   # 3 bit arrays (0x36ebd0..)
CHARS = "ff9bfef90f79f9ffffffffff4f000058000700676c0032fa97d70174"            # character ids 0..223 that exist
CHARS_UNL, CHARS_BOUGHT = 0x380, 0x3a0
BH_DONE = 0x39e                                      # u16: the ten Bounty Hunter missions (this mod)
EXTRAS = 0x3c0                                       # 25 extras: bits 0..24
STUDS, POINTS, BRICKS, BYTE_3D3 = 0x3cc, 0x3d0, 0x3d2, 0x3d3
FLAGS_3FC = 0x3fc                                    # two flags a finished game has (0x36ec7c/7d)
LSW2_POINTS = 415                                    # stock % maximum (BOOT 0x113ef4)

# ---------------------------------------------------------------- LSW1 tail (work/lsw1_levels/src/lsw1_save.c)
TAIL_SIZE, TAIL_VERSION = 0x400, 4
L1_LEVELS, L1_ENDINGS, L1_BONUS = range(32, 53), (46, 47, 48), 49
L1_TIME = struct.pack("<f", 600.0)                  # default limit written by lsw1_save_defaults
L1_POINTS = 17 * 12 + 3                             # lsw1_pct.c: 17 chapters x 12, bonus 3


def u32sum(b):
    return sum(struct.unpack("<%dI" % (len(b) // 4), b)) & 0xffffffff


def build_save():
    s = bytearray(SAVE_SIZE)
    for off, hx in NEW_GAME:
        d = bytes.fromhex(hx); s[off:off + len(d)] = d
    s[0x02:0x04] = b"\x0f\x01"                       # episode / story progress flags of a finished game
    for l in STORY: s[REC + 12 * l:REC + 12 * l + 8] = DONE
    for l in BONUS_UNLOCKED:                         # challenge records: unlocked, best time under the limit
        s[REC + 12 * l] = 1                          # (the recount gives 1 point and 1 gold brick for each)
        limit = struct.unpack_from("<f", s, REC + 12 * l + 8)[0]
        struct.pack_into("<f", s, REC + 12 * l + 8, round(limit * 0.9, 1))
    for l in BONUS_DONE: s[REC + 12 * l] = s[REC + 12 * l + 1] = 1
    for k in range(3): s[RACE + 16 * k + 0xc] = 1
    off, hx = COMPLETION_BITS; d = bytes.fromhex(hx); s[off:off + len(d)] = d
    c = bytes.fromhex(CHARS); s[CHARS_UNL:CHARS_UNL + len(c)] = c; s[CHARS_BOUGHT:CHARS_BOUGHT + len(c)] = c
    struct.pack_into("<H", s, BH_DONE, 0x3ff)
    struct.pack_into("<I", s, EXTRAS, 0x01ffffff)
    struct.pack_into("<I", s, STUDS, 4000000000)
    struct.pack_into("<H", s, POINTS, LSW2_POINTS + L1_POINTS)
    s[BRICKS] = 99; s[BYTE_3D3] = 0x1f
    s[FLAGS_3FC] = s[FLAGS_3FC + 1] = 1
    return bytes(s)


def build_tail():
    levels = bytearray(32 * 12)
    for l in L1_LEVELS:
        r = bytearray(12); r[8:12] = L1_TIME
        if l == L1_BONUS: r[0] = r[1] = 1
        elif l not in L1_ENDINGS: r[0:8] = DONE
        levels[12 * (l - 32):12 * (l - 32) + 12] = r
    payload = (bytes(levels) + bytes(256 * 2)            # area pickup bits: clear (canisters stay visible)
               + b"\xff" * 32 + b"\xff" * 32             # characters unlocked, bought
               + b"\xff" * 4                             # free-play-completed bits
               + struct.pack("<2I", 0x7fffffff, 0x03ff1fff))   # shop: codes entered; hints 0..12, extras 16..25
    head = b"LSW1" + struct.pack("<HH", TAIL_VERSION, len(payload)) + payload
    t = head + struct.pack("<I", u32sum(head))
    return t + bytes(TAIL_SIZE - len(t))


def build_file():
    save = build_save()
    header = struct.pack("<I", struct.unpack_from("<H", save, POINTS)[0])
    return header + save + struct.pack("<I", u32sum(save)) + build_tail()


# ---------------------------------------------------------------- PARAM.SFO
def sfo(entries):
    """entries: (key, fmt, value bytes, max length); fmt 0x204 = utf-8 string, 0x404 = u32, 0x4 = binary."""
    keys = b"".join(k.encode() + b"\0" for k, _, _, _ in entries)
    keys += bytes(-len(keys) % 4)
    kt = 20 + 16 * len(entries); dt = kt + len(keys)
    idx, data, ko = b"", b"", 0
    for k, fmt, v, mx in entries:
        idx += struct.pack("<HHIII", ko, fmt, len(v), mx, len(data))
        data += v + bytes(mx - len(v)); ko += len(k) + 1
    return b"\0PSF" + struct.pack("<IIII", 0x101, kt, dt, len(entries)) + idx + keys + data


def build_sfo(slot_dir, points_pct):
    s = lambda t: t.encode() + b"\0"
    file_list = b"SAVEDATA.DAT".ljust(13, b"\0") + bytes(16 + 3)       # no hash: the file is not encrypted
    return sfo([
        ("CATEGORY", 0x204, s("MS"), 4),
        ("PARENTAL_LEVEL", 0x404, struct.pack("<I", 4), 4),
        ("SAVEDATA_DETAIL", 0x204, s("Time Played: 0:00:00.00"), 1024),
        ("SAVEDATA_DIRECTORY", 0x204, s(slot_dir), 64),
        ("SAVEDATA_FILE_LIST", 0x4, file_list.ljust(3168, b"\0"), 3168),
        ("SAVEDATA_PARAMS", 0x4, bytes(128), 128),                     # crypt mode 0 = plain
        ("SAVEDATA_TITLE", 0x204, s("Progress: %.1f%%" % points_pct), 128),
        ("TITLE", 0x204, s("LEGO Star Wars II"), 128),
    ])


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("savedata", help="PPSSPP's memstick/PSP/SAVEDATA folder")
    ap.add_argument("--slot", type=int, default=0, help="save slot number (default 0)")
    ap.add_argument("--force", action="store_true", help="overwrite an existing save in that slot")
    a = ap.parse_args()
    if not os.path.isdir(a.savedata): sys.exit("no such folder: %s" % a.savedata)
    slot_dir = "%sUSER%3u" % (GAME_ID, a.slot)
    out = os.path.join(a.savedata, slot_dir)
    if os.path.exists(os.path.join(out, "SAVEDATA.DAT")) and not a.force:
        sys.exit("%s already has a save; pick another --slot or add --force" % out)
    os.makedirs(out, exist_ok=True)
    data = build_file()
    open(os.path.join(out, "SAVEDATA.DAT"), "wb").write(data)
    open(os.path.join(out, "PARAM.SFO"), "wb").write(build_sfo(slot_dir, 100.0))
    print("wrote %s (%d bytes): Load Game -> slot %d" % (out, len(data), a.slot))


if __name__ == "__main__":
    main()
