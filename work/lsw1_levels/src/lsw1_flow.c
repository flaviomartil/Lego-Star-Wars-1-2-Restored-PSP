/* lsw1_flow.c - workstream A2: LSW1 level flow around Dexter's Diner (area 59), notes/A2.md.
 *
 *  F1 commit hook 0xf6b1c (the level loop's single "next area becomes current" point, analysis/save_flow.md 3.3):
 *     - an LSW1 level (>= 32) going to the Cantina (0xb0, every exit path:
 *       status exit, pause quit, ...) goes to the Diner (59) instead, with the Diner's FR set-up (fr_mode.c);
 *     - leaving the Diner through one of our doors: remember the story/free-play choice of the door menu.
 *  F2 area-start hook 0x12d9d4 (after fr_mode.c's FR2 at 0x12d9c4): tracks "inside an LSW1 level" and re-applies
 *     the door menu's mode that FR2's fr_exit() just overwrote.
 *  F3 hook 0x12dbe4 (area start, before the hub spawn test): in the Diner set the door locks once and spawn at the
 *     door of the level we came back from.
 *  F4 hook 0x125fe4 (door handler 0x125d3c, after the door set the next area): in the Diner a door of a locked
 *     level is refused, an unlocked one opens the stock hub door menu (0x10: story / free play) exactly like the
 *     Cantina hub does (0x126030..0x1260b0).
 *  F5 wraps of `jal 0x1475cc` (results) at 0xf603c / 0xf6c74: LSW2's own % increments / gold bricks undone for
 *     LSW1 levels, then the combined % is rebuilt (F1, lsw1_pct.c); free-play completion
 *     recorded (F1, notes/F1.md); newly completed story -> next level, Ep II/III ch1 (after Ep I ch1 only), story characters (C's
 *     lsw1_chars_story_unlock_name). The Ep IV bonus opens after True Jedi in all 17 chapters (level_unlocked).
 * Everything runs at a transition (door, area load, results); nothing per frame. */
#include "bh.h"
#include "bh_abi.h"
#include "lsw1_save.h"
#include "lsw1_gen.h"
#include "lsw1_flow_gen.h"
#include "chars_lsw1.h"
#include "fr_mode.h"                         /* work/diner/src: fr_on(), fr_diner_enter() */

extern volatile s32 GAME_next_level;          /* 0x0025c420 gp-0x6448 next area (-1 none)                  */
extern volatile s32 GAMEA2_cur_area_id;       /* 0x0025c41c gp-0x644c current area index                   */
extern volatile s32 GAMEA2_cur_level;         /* 0x0025c444 gp-0x6424 current level index                  */
extern u8 *volatile GAME_cur_area;            /* 0x0025c4a0 current area struct (+0x11c area, +0x120 level) */
extern volatile s32 GAME_freeplay;            /* 0x0025c330 gp-0x6538 */
extern volatile s32 GAME_mode_b;              /* 0x0025c334 gp-0x6534 */
extern volatile s32 GAME_fp_mode;             /* 0x0025c114 */
extern char GAME_start_spline_name[];         /* 0x002531dc */
extern u8 *GAME_find_door(u8 *area, const char *name);   /* 0x0011f710 */
extern char *GAME_strcpy(char *d, const char *s);        /* 0x000050ac */
extern void GAME_ui_enter(void);              /* 0x0014ed50 */
extern void GAME_ui_leave(void);              /* 0x00140d20 */
extern void GAME_menu_push(int id, int a, int b);        /* 0x000c2738 */
extern void GAMEA2_hub_cam_reset(void);       /* 0x001e7390 (no args; sets its own f12) */
extern u8 *GAMEA2_obstacle_find(u8 *area, const char *name);   /* 0x00187a1c (area struct, name) */
extern volatile s32 GAMEA2_hub_pick;          /* 0x0025e0d4 gp-0x4794 area picked by the hub door menu     */
extern volatile float GAMEA2_hub_f1;          /* 0x0025e0d8 gp-0x4790 */
extern volatile float GAMEA2_hub_f2;          /* 0x0025e0dc gp-0x478c */
extern volatile float GAMEA2_hub_f3;          /* 0x0025deac gp-0x49bc */
extern volatile s32 GAMEA2_hub_menu_flag;     /* 0x0025cfac gp-0x58bc */
extern u8 GAMEA2_save[];                      /* 0x0036e880 LSW2 SAVE */
extern volatile u16 GAMEA2_save_pct;          /* 0x0036ec50 SAVE+0x3d0 u16 completion %  */
extern volatile u8  GAMEA2_save_bricks;       /* 0x0036ec52 SAVE+0x3d2 u8 gold bricks    */
extern volatile u8  GAMEF1_results[];         /* 0x00253a90 results struct (0x1475cc s4)  */
void lsw1_pct_refresh(void);                  /* lsw1_pct.c (F1): rebuild the combined SAVE+0x3d0 */
extern volatile u32 GAME_players[8];          /* 0x002498dc player slot pointers (+0xf22 s16 char id)      */
extern volatile s16 GAME_slot_char[2];        /* 0x003839f8 per-player char ids (Free Play menu choice)    */
extern volatile u16 GAME_surface_tab[128];   /* 0x002533b8 terrain surface table, 32 x 8 bytes (+6 u16 flags, bit 2 = shiny) */
extern void GAME_party_setup(int c1, int c2, int level, int a, int b);   /* 0x00117b20 */
#define LVL_MOSEISLEY 2                       /* fr_mode.c: the Diner runs as a Mos Eisley area             */
#define AREA_FL_CUTSCENE 0x20                 /* area record +4 (fr_mode.c AREA_FLAGS)                      */
#define AREA_FL_STATUS   0x40


#define AREA_DINER   59
#define LEVEL_HUB    28   /* the Cantina's level: the engine's hub test is area +0x120 == 28 */
#define AREA_CANTINA 0xb0
#define AREA_KEEP1   195       /* shared status / ending areas used by levels with status_area -1 */
#define AREA_KEEP2   196
#define R_S6 22

/* ---------------------------------------------------------------- tables */
static const lsw1_level_info *row_of(int level)
{
    int i;
    if (level < 0) return 0;
    for (i = 0; i < lsw1_levels_count; i++) if (lsw1_levels[i].level == level) return &lsw1_levels[i];
    return 0;
}
static int area_level(int area)
{
    if (area < 0 || area >= LSW1_AREA_TOTAL) return -1;
    return *(volatile s8 *)(LSW1_AREA_REC(area) + 0x30);
}
/* 12-byte record of any level: LSW2 SAVE+0x1a0 for 0..31, ours above */
static u8 *rec_any(int level)
{
    if (level >= 0 && level < LSW1_FIRST_LEVEL) return GAMEA2_save + 0x1a0 + 12 * level;
    return lsw1_level_rec(level);
}
static int story_done(int level) { u8 *r = rec_any(level); return r && r[1]; }
static int in_list(const signed char *l, int v) { for (; *l >= 0; l++) if (*l == v) return 1; return 0; }
/* True Jedi of a level, story or free play: LSW2 rec+2 / rec+3 (LSW1 has one TJ flag, rec+2 of its 8-byte record). */
static int tj_done(int level) { u8 *r = rec_any(level); return r && (r[2] || r[3]); }
/* LSW1 bonus rule (LSW1 ELF results 0x262828..0x2628c8, notes/D3.md): every new True Jedi raises SAVE+2; when it
 * reaches the number of story chapters (17, 0x575950) the bonus record is unlocked (SAVE+0x1b0 = rec[20]+0). */
static int all_tj(void)
{
    int i;
    for (i = 0; lsw1_tj_levels[i] >= 0; i++) if (!tj_done(lsw1_tj_levels[i])) return 0;
    return i > 0;
}

/* LSW1 door rules (traced in the LSW1 ELF, notes/D3.md): new-game levels (Ep I ch1); a record unlocked by our
 * results code; the previous chapter's story done (results 0x262448/0x26260c: next chapter of the episode; this is
 * also the Maul / Dooku / Vader rule: open when ch5 / ch4 / ch5 of their episode is done); Ep II/III ch1 after the story of Ep I ch1 (0x2625b0..0x2625ec: level index 0 only);
 * the Ep IV bonus after True Jedi in all 17 story chapters (0x262828..0x2628c8). */
static int level_unlocked(int level)
{
    int i;
    u8 *r;
    if (in_list(lsw1_new_game_unlocked, level)) return 1;
    if (level >= LSW1_FIRST_LEVEL && (r = lsw1_level_rec(level)) && r[0]) return 1;
    if (level == lsw1_bonus_level) return all_tj();
    for (i = 0; i < lsw1_levels_count; i++) {
        const lsw1_level_info *p = &lsw1_levels[i];
        if (p->next_level == level && !p->is_ending && story_done(p->level)) return 1;
    }
    if (in_list(lsw1_first_story_unlocks, level)) return story_done(lsw1_first_story_level);
    return 0;
}

/* for lsw1_diner_info.c */
u8 *lsw1_rec_any(int level) { return rec_any(level); }
int lsw1_rec_unlocked(int level) { return level_unlocked(level); }
int lsw1_rec_tj(int level) { return tj_done(level); }
int lsw1_rec_all_tj(void) { return all_tj(); }
void lsw1_info_start(u8 *area);
void lsw1_kits_start(u8 *area);
void lsw1_info_menu(int level);
void lsw1_pages_pre(int level);
void lsw1_pages_post(int level);
void lsw1_superkit_before(void);          /* lsw1_statuskits.c */
void lsw1_superkit_after(void);

/* ---------------------------------------------------------------- state */
static s32 ctx_level = -1;        /* LSW1 level we are in (its areas, status, cutscenes) or -1          */
static s32 from_diner = -1;       /* level entered from the Diner                                        */
int lsw1_flow_is_lsw1(int lvl) { return lvl >= LSW1_FIRST_LEVEL || (lvl >= 0 && lvl == from_diner); }   /* for lsw1_extras.c */
static s32 door_pending = -1;     /* level whose door menu was opened in the Diner                      */
static s32 ret_level = -1;        /* level we return from: spawn at its door                            */
static s32 pend_valid, pend_freeplay, pend_mode_b, pend_fp_mode;
static s32 last_c1 = -1, last_c2 = -1;  /* characters of the last LSW1 play area left (Diner return party)  */
static s32 ret_party;                   /* 1 = the Diner load after an LSW1 exit sets up last_c1/c2 (issue #34) */

/* lsw1_statusmenu.c */
void lsw1_sm_results(int level);
void lsw1_sm_labels(int on);
void lsw1_grid_area(void);                     /* lsw1_grid2.c */
void lsw1_moves_side(int lsw1);                 /* lsw1_moves.c: LSW1's or LSW2's movement values */
void lsw1_fx_start(void); void lsw1_fx_frame(void);                /* lsw1_fx.c: effects only LSW1's code plays */
void lsw1_obsfx_start(u8 *area); void lsw1_obsfx_frame(void); void lsw1_vent_frame(void);   /* lsw1_obsfx.c: sounds of doors and lifts */
int  lsw1_flow_ctx(void) { return ctx_level; }
/* "Continue Story" on the status screen goes straight to the next chapter: a chapter reached that way is
 * still an LSW1 run (results, exit to the Diner), exactly as if its Diner door had been used. */
void lsw1_flow_continue_to(int level) { from_diner = level; }

/* A play area of an LSW1 level (not a cutscene or the status screen): the players there are the real party. */
static int area_is_play(int area)
{
    if (area < 0 || area >= LSW1_AREA_TOTAL) return 0;
    return !(*(volatile u32 *)(LSW1_AREA_REC(area) + 4) & (AREA_FL_CUTSCENE | AREA_FL_STATUS));   /* record +4 flags */
}
static s32 player_char(int i)
{
    u32 p = GAME_players[i];
    return p ? *(volatile s16 *)(p + 0xf22) : -1;
}

/* The play areas flown or driven (Podrace B/C/A, Gunship_A/B, Dogfight_A): the players there ARE the vehicles. */
static int area_is_vehicle(int area) { return (area >= 224 && area <= 226) || area == 265 || area == 266 || area == 268; }
extern s16 GAME_status_party[2]; /* 0x00253b1c: the pair a status screen arrived with (0x1475cc) */
extern s32 GAME_hub_chars[2];   /* 0x0024a4b0: the player's own hub pair (kept in the save); the engine builds the Cantina party from it (0x10006c) */

static int diner_now(u8 *area)
{
    return area && *(volatile s32 *)(area + 0x11c) == AREA_DINER && fr_on() && !bh_on();
}

/* ---------------------------------------------------------------- F1 commit */
/* hook 0x000f6b1c, displaced `lw a0,-0x644c(gp) ; lw a1,-0x6448(gp)` (cur, next; both re-read after us) */
void lsw1_credits_commit(int next, int lsw1);
void lsw1_areaid_next(void);                    /* lsw1_areaid.c */
void lsw1_commit_hook(u32 *regs)
{
    s32 next, cur = GAMEA2_cur_area_id;
    (void)regs;
    lsw1_areaid_next();
    next = GAME_next_level;
    if (next < 0 || bh_on()) return;
    lsw1_credits_commit(next, ctx_level >= 0 && row_of(ctx_level) && row_of(ctx_level)->is_ending);   /* lsw1_credits.c */
    if (door_pending >= 0) {
        if (cur == AREA_DINER && area_level(next) == door_pending) {
            from_diner = door_pending;
            pend_freeplay = GAME_freeplay; pend_mode_b = GAME_mode_b; pend_fp_mode = GAME_fp_mode;
            pend_valid = 1;
        }
        door_pending = -1;
    }
    /* The single point where an LSW1 level's exit (status exit, pause quit, ...) has picked the Cantina: enter the
     * Diner instead. fr_diner_enter() (fr_mode.c) runs FR's fr_enter() and sets GAME_next_level = 59 itself; this
     * runs once per exit because the next commit sees 59, not 0xb0 (and fr_enter() is a no-op while FR is on). */
    /* Remember the party while it exists: the exit below usually runs from the status area, where GAME_players are
     * null, so fr_enter()'s "keep the players' own characters" would set up a -1/-1 party (nobody spawns in the Diner). */
    if (ctx_level >= 0 && area_is_play(cur) && GAME_players[0]) {
        if (area_is_vehicle(cur)) { last_c1 = GAME_hub_chars[0]; last_c2 = GAME_hub_chars[1]; }   /* no pods / ships in the Diner */
        else { last_c1 = player_char(0); last_c2 = player_char(1); }
    }
    if (next == AREA_CANTINA && ctx_level >= 0) {
        ret_level = ctx_level;
        {   /* an episode ending (46-48, no door of its own) returns to the door of the chapter it follows */
            const lsw1_level_info *er = row_of(ctx_level);
            int i;
            if (er && er->is_ending)
                for (i = 0; i < lsw1_levels_count; i++)
                    if (lsw1_levels[i].next_level == ctx_level && lsw1_levels[i].door) { ret_level = lsw1_levels[i].level; break; }
        }
        fr_diner_enter();
        if (last_c1 >= 0) {   /* the same Free Play start fr_enter() does, with the saved party (on the status screen GAME_players is
                               * null or still holds the old records, pods included; in a play area last_c1/c2 were set just above) */
            GAME_slot_char[0] = (s16)last_c1; GAME_slot_char[1] = (s16)last_c2;
            GAME_party_setup(last_c1, last_c2, LVL_MOSEISLEY, -1, 1);
            /* leaving a status screen the engine puts the pair it arrived with back (0xf58e0: 0x253b1c -> 0x3707b0) after this */
            GAME_status_party[0] = (s16)last_c1; GAME_status_party[1] = (s16)last_c2;
            ret_party = 1;
        }
    } else if (next != AREA_DINER) ret_party = 0;
}

/* Issue #34: the party the player comes back to the Diner with. After the commit above, the same frame's level change
 * (0xf6dd8..0xf6e40: new level != old, free play on (gp-0x6534, set by FR)) raises the "set up the new level's party"
 * flag (gp-0x498c), so the Diner's area load 0x127ae8 calls the party set-up 0x117b20 again with the pair the area
 * file lists as players (0x19d1f8: "characters_start" ... ",player" -> 0x388128) or the hub's default 0x12/0xca,
 * and the chapter's characters were replaced (Invasion of Naboo: Qui-Gon/Obi-Wan -> 23/51). From the Cantina the old
 * level is the hub, the flag stays down and the load keeps the free-play list, which is why that entry was right.
 * LSW1 returns to the Diner with the characters played, so for this one load the engine's own call gets that pair:
 * wrap of its three `jal 0x117b20(c1, c2, level, area, 0)` (0x127c18 / 0x127c5c / 0x127c7c), a3 = the area loading. */
void lsw1_ret_party_pre(u32 *regs)
{
    if (!ret_party || (s32)regs[W_A3] != AREA_DINER || !fr_on() || bh_on()) return;
    regs[W_A0] = (u32)last_c1; regs[W_A1] = (u32)last_c2;
    ret_party = 0;
}

/* ---------------------------------------------------------------- automated hints */
/* wrap 0x000f56e0: the per-frame call of LSW2's automated tutorial hints 0x1444e0 (texts 600-611: "Walk up to friendly
 * characters and press [TAG]...", Free Play R/L, Force...). LSW2 shows 602 whenever a taggable friendly character that
 * is not a player is near; LSW1 levels (TC-14, the Diner crowd...) almost always have one, so the hint sat on screen
 * through every LSW1 level and the Diner. LSW1 has no automated hints: its tutorials come from each level's own script
 * (SetHint in ai/level1.scp, trigger areas, ids remapped by lsw1_install), which this does not touch.
 * In an LSW1 level (incl. its cutscenes/status) and in the Diner, the call runs with the current level record's
 * "no automated hints" bit (+0x2e & 4, tested at the top of 0x1444e0) set, so the engine takes its own no-hint path
 * (which also clears a hint already on screen); the byte is restored right after. LSW2 levels are unchanged. */
extern u8 *volatile GAME_cur_area;            /* 0x0025c4a0 current area struct (+0x130 level record)      */
extern s16 *volatile GAME_hint_cur;           /* 0x0025c6fc active hint record (+0 s16 text id), 0 = none  */
volatile s32 lsw1_autohint_off = 1;     /* 1 = fix active (default); tests write 0 through the debugger for an A/B */
static volatile u8 *hint_rec;
static u8 hint_saved;
/* The Diner is the hub. The engine's hub test is the area's level number (area +0x120 == 28, the Cantina's level; read
 * by 53 functions): area 59 is loaded under the last level played, so the Diner ran as that level (True Jedi meter,
 * studs counted for the level instead of going to the saved total SAVE +0x3cc). Reporting 28 only around the stud and
 * HUD calls was not enough (the owner still saw the meter), reporting it everywhere was (owner-tested: hub HUD, studs
 * 0 -> 140 to the total), except that no chapter door was entered: door detection reads the number before the door
 * handler runs. So once the Diner is loaded (no area change pending) it reports the hub's number every frame
 * (lsw1_hubnum_frame), and the two calls that detect and run doors see its own number again: 0xf53d8 (0x1a0860 ->
 * door handler 0x125d3c) and 0x13b648 (door triggers 0x12debc, called by the character update 0x13a5c4; wrapping the
 * whole character update kept stud pickups - which it also runs - on the level's number: the meter came back).
 * lsw1_diner_hub = 0 turns it off (A/B). */
volatile s32 lsw1_diner_hub = 1;
static u8 *hub_area; static s32 hub_real = -1;
static u8 *realnum_area; static s32 realnum_depth;
static void lsw1_hubnum_frame(u8 *area)
{
    if (!lsw1_diner_hub || !area || !diner_now(area) || GAME_next_level != -1) return;
    if (*(volatile s32 *)(area + 0x120) != LEVEL_HUB) {
        hub_real = *(volatile s32 *)(area + 0x120); hub_area = area;
        *(volatile s32 *)(area + 0x120) = LEVEL_HUB;
    }
}
void lsw1_realnum_pre(u32 *regs)
{
    u8 *area = GAME_cur_area;
    (void)regs;
    if (realnum_depth++ || !area || area != hub_area || hub_real < 0 || *(volatile s32 *)(area + 0x120) != LEVEL_HUB) return;
    *(volatile s32 *)(area + 0x120) = hub_real; realnum_area = area;
}
void lsw1_realnum_post(u32 *regs)
{
    (void)regs;
    if (--realnum_depth > 0) return;
    realnum_depth = 0;
    /* back to the hub's number unless the call started an area change (then the next area sets its own) */
    if (realnum_area && realnum_area == GAME_cur_area && GAME_next_level == -1) *(volatile s32 *)(realnum_area + 0x120) = LEVEL_HUB;
    realnum_area = 0;
}
int lsw1_obsfx_area(u8 *area) { return ctx_level >= 0 || diner_now(area); }
/* Tests only: a test writes a character pointer here and the next frame gives it one real hit through the engine's damage
 * call (0x137694 (0, chr, 1, 0), the call LSW1's hazards make), so an ending that needs a defeat (Vader_C's duel) is
 * reached the way a player reaches it. Zero (the default) does nothing. */
extern s32 GAMEL1V_damage(u8 *attacker, u8 *victim, s32 amount, u32 flags);
volatile u32 lsw1_test_hit, lsw1_test_hit_by;          /* victim, attacker (0 = a hazard) */
extern u8 *volatile GAMEL1_players[2];                  /* 0x2498dc (lsw1_area.h) */
extern u8 *volatile GAMEL1S_chars; extern volatile s32 GAMEL1S_nchars;   /* 0x25c558 / 0x25de9c (game_syms_setpiece.txt) */
/* Tests only: one collision ray per frame through the engine's ray test 0x65714 (= LSW1 0x19ce50, the one LSW1's
 * set pieces and camera use): a test writes from / ray (x, y, z each) and the radius into lsw1_test_ray, then 1 into
 * lsw1_test_ray_req; the next frame leaves the hit flag in lsw1_test_ray_req (2 = hit, 3 = clear) and the ray cut at
 * the hit in lsw1_test_ray[4..6]. Zero (the default) does nothing. */
extern char GAMEL1V_raycast_fn[];
volatile float lsw1_test_ray[8] __attribute__((aligned(16)));   /* from x y z r, ray x y z - */
volatile u32 lsw1_test_ray_req;
static float tray_o[4] __attribute__((aligned(16))), tray_v[4] __attribute__((aligned(16)));
static void test_ray(void)
{
    bh_args a = BH_ARGS0; bh_ret r; int k;
    for (k = 0; k < 3; k++) { tray_o[k] = lsw1_test_ray[k]; tray_v[k] = lsw1_test_ray[4 + k]; }
    tray_o[3] = 0.0f; tray_v[3] = 0.0f;
    a.f[0] = lsw1_test_ray[3]; a.i[0] = (u32)tray_o; a.i[1] = (u32)tray_v; a.i[2] = 0;
    bh_call((void *)GAMEL1V_raycast_fn, &a, &r);
    for (k = 0; k < 3; k++) lsw1_test_ray[4 + k] = tray_v[k];
    lsw1_test_ray_req = (r.v0 & 0xff) ? 2 : 3;
}
void lsw1_autohint_pre(u32 *regs)
{
    u8 *area = GAME_cur_area, *rec;
    (void)regs; hint_rec = 0;
    if (lsw1_test_hit) {      /* only onto a live character, from a current player or nobody: a hit left over across an
                               * area change would land on a freed character (seen: Vader_C's ending, windowed) */
        u8 *c = (u8 *)lsw1_test_hit, *by = (u8 *)lsw1_test_hit_by; lsw1_test_hit = 0;
        /* the victim: a current player, or (Kashyyyk_A's guards: a death needs a real hit, hp 0 alone is no death) any
         * entry of the live character array (gp-0x6310, count gp-0x49cc, stride 0xf68, as the engine's own loop 0x1351f8) */
        u8 *arr = GAMEL1S_chars; s32 n = GAMEL1S_nchars;
        int in_arr = arr && n > 0 && c >= arr && c < arr + n * 0xf68 && (u32)(c - arr) % 0xf68 == 0;
        if (area && GAME_next_level == -1 && (c == GAMEL1_players[0] || c == GAMEL1_players[1] || in_arr) &&
            (!by || by == GAMEL1_players[0] || by == GAMEL1_players[1])) GAMEL1V_damage(by, c, 1, 0);
    }
    if (lsw1_test_ray_req == 1 && area) test_ray();
    if (area && (ctx_level >= 0 || diner_now(area))) { lsw1_obsfx_frame(); lsw1_fx_frame(); lsw1_vent_frame(); }
    lsw1_hubnum_frame(area);
    if (!lsw1_autohint_off || !area || bh_on()) return;
    if (ctx_level < 0 && !diner_now(area)) return;
    rec = *(u8 *volatile *)(area + 0x130);
    if (!rec) return;
    hint_rec = rec + 0x2e; hint_saved = *hint_rec; *hint_rec = (u8)(hint_saved | 4);
    /* the engine's no-hint path keeps a hint that is already active (only timed hints expire): drop an automated
     * one (600-611); LSW1's scripted hints (remapped ids 698, 699, 1550..) stay */
    if (GAME_hint_cur && *GAME_hint_cur >= 600 && *GAME_hint_cur <= 611) GAME_hint_cur = 0;
}
void l1cmd_frame(void);                 /* lsw1_cmds.c: LSW1 door triggers + timed script commands */
void lsw1_autohint_post(u32 *regs)
{
    (void)regs;
    if (hint_rec) { *hint_rec = hint_saved; hint_rec = 0; }
    l1cmd_frame();
}

/* ---------------------------------------------------------------- F2 area start */
/* What the kinds of ground do: LSW1's table (0x3671d0) in its levels and the Diner, LSW2's everywhere else. Same numbers, other meanings:
 * 16 is ground with little grip in LSW1 (Kashyyyk_A, Rescue_C) and ice one slips on in LSW2; 9, 25 and 27 mirror the characters.
 * LSW2's bits: 1 deadly, 2 mirrors, 8 lean with the slope, 0x10 = LSW1 0x20, 0x40 no place to come back to (1, 0x80),
 * 0x80 costs a hit (0x100), 0x100 conveyor (0x200). LSW1's 0x10 is set but never used. Grip 1.0 unless listed. */
static void surfaces(int lsw1)
{
    static const u16 flags[32] = { 0, 0x41, 2, 8, 0, 0, 0, 0, 0, 2, 0xa, 0x43, 0x10, 0x10, 0, 8, 0, 0, 0x51, 0, 0, 0, 0x40, 0x80, 0x10, 0x12, 0, 2, 0x100, 0x140, 0, 0 };
    static u16 own_flags[32]; static float own_grip[32]; static u8 kept;
    volatile float *grip = (volatile float *)GAME_surface_tab; int i;
    if (!kept) { for (i = 0; i < 32; i++) { own_flags[i] = GAME_surface_tab[i * 4 + 3]; own_grip[i] = grip[i * 2]; } kept = 1; }
    for (i = 0; i < 32; i++) {
        if (!lsw1 && (i == 9 || i == 14 || i == 15 || i == 20 || i == 24)) continue;     /* the engine's own, set per area */
        GAME_surface_tab[i * 4 + 3] = lsw1 ? flags[i] : own_flags[i];
        grip[i * 2] = !lsw1 ? own_grip[i] : i == 16 ? 0.2f : i == 17 ? 0.0f : 1.0f;
    }
}
/* pre of jal 0x1d0e9c(area, 1) at the end of the area start 0x12f958, which has just set entries 9, 14, 15, 20 and 24 for LSW2 */
void lsw1_surfaces_area(u32 *regs)
{
    u8 *area = (u8 *)regs[W_A0];
    if (area) surfaces(*(volatile s32 *)(area + 0x11c) >= LSW1_FIRST_AREA || diner_now(area));
}

/* ---------------------------------------------------------------- LSW1 scene lights
 * LSW2's PSP engine lights every engine-lit static mesh with ONE light set a frame, looked up at the player (0x1d47a8:
 * 0xaa178 -> 0xa9368 with t0 = 0x10, i.e. only lights flagged for the scene, +0x5e, whose range reaches the player;
 * set: light colours +0x78/+0x84/+0x90, directions +0x9c/+0xa8/+0xb4, ambient +0xc0), made current by 0x1d4670.
 * The lookup doubles light colours (the Diner's sun 0.868 -> 1.736); 0x35748 halves the ambient, 0x357cc takes the
 * lights as they are and the GE clamps them at 1.0.
 * LSW1 (PS2, GS dump of the Diner's main room from two player positions 9.5 apart: every scenery vertex colour
 * identical) lights these materials (FUN_0011cd30's set +0x10) with the area's flagged lights wherever they are,
 * ranges ignored: vertex = material x 128 x (flagged ambient + 2 x flagged directional x max(0, N.d)) - the floor of
 * every sign cap / face is exactly material x ambient rec 0, the lit levels fit 2 x sun (residual 0.014).
 * So for LSW1's areas (pre of jal 0x1d4670 at 0x1d4838, a0 = the set): the ambient is the flagged ambient, the
 * flagged directionals the range left out are added, and every light is halved (GE light = half of LSW1's, as the
 * halved ambient already is; ms00 / gen_disp LIT2X double textured materials back). Characters keep their own
 * lookup (t0 = -1, 0x139bf0), untouched. Measured: sign caps 177 / 158 / 169 (lights clamped) -> 161 / 147 / 153,
 * PS2 159 / 141 / 150. lsw1_scene_lit = 0 turns it off (A/B). */
volatile s32 lsw1_scene_lit = 1;
/* The engine-lit STATIC lists (0x14b58, its jal 0x367d4 at 0x15078) are lit with whatever the live global light set
 * (0x81598) holds when they are built: in the Diner the last set made current - characters', then the HUD icons'
 * default (ambient 0.5, three axis lights tinted red / green / blue). PPSSPP GE frame dump of the episode hall: draws
 * 2264-6897 (every static lit mesh, the hall's sign caps among them) ran with that RGB set - lilac, changing with the
 * camera - while only the specials (0x13124) got the scene set, from the snapshot the scene draw takes of the global
 * (0x140c0: jal 0x36224 at 0x14228 copies it into *(DISP + 0x80)). So in LSW1's areas the static lists take a copy of
 * that snapshot (the same lights the specials and LSW1 use). Its cached GE light list (+0x34, built in the frame's
 * display-list memory by 0x36380) is cleared on every use, so it can never point into an older frame. */
static u8 scene_state[0x1a0] __attribute__((aligned(16)));
/* Only the LIGHTS come from the snapshot (ambient +0x38, directions +0x44 / +0x50 / +0x5c, colours +0x68 / +0x74 / +0x80,
 * +0x8c): the rest of the state (fade alpha +0xec / id +0x1e set by 0x15f40 for 0x2f824's faded draws, fog +0x2c / +0x2e
 * and its values) stays the live global's, so a faded object still fades and the fog is the one the static pass had. */
#define SL_LO 0x38
#define SL_HI 0x90
static u8 scene_lights[SL_HI - SL_LO] __attribute__((aligned(4)));
static s16 scene_light_id;
static u8 *scene_state_area; static u8 *scene_snap_src; static u32 snap_serial;
void lsw1_scenesnap_pre(u32 *regs) { scene_snap_src = (u8 *)regs[W_A0]; }
void lsw1_scenesnap_post(u32 *regs)
{
    u8 *area = GAME_cur_area;
    int k;
    (void)regs;
    if (!scene_snap_src || !area) return;
    if (!lsw1_scene_lit || !(*(volatile s32 *)(area + 0x11c) >= LSW1_FIRST_AREA || diner_now(area))) { scene_state_area = 0; return; }
    /* 0x367d4 skips an object whose recorded change count (+0x20) equals the state's: the snapshot copies the global's
     * count, so an object last set from the global (0x3e60c: the HUD's default RGB set) kept that light list when the
     * specials (0x13124) asked for the snapshot - the hall's sign caps drew lilac. Fresh ids each frame make every
     * object take the scene set on its first use. */
    snap_serial++;
    *(volatile u32 *)(scene_snap_src + 0x20) = 0x7e000000u | (snap_serial & 0xffff);
    *(volatile s16 *)(scene_snap_src + 0x24) = (s16)(0x7000 | (snap_serial & 0x7ff));
    for (k = 0; k < SL_HI - SL_LO; k += 4) *(u32 *)(scene_lights + k) = *(volatile u32 *)(scene_snap_src + SL_LO + k);
    scene_light_id = (s16)(0x7800 | (snap_serial & 0x7ff));     /* our light list: an id of its own */
    scene_state_area = area;
}
void lsw1_static_lights_pre(u32 *regs)
{
    u8 *area = GAME_cur_area, *gl = (u8 *)regs[W_A1];
    float *g = (float *)gl;
    int k;
    if (!lsw1_scene_lit || !area || area != scene_state_area || !g) return;
    if (!(*(volatile s32 *)(area + 0x11c) >= LSW1_FIRST_AREA || diner_now(area))) return;
    /* only while the global holds the engine's default set (ambient 0.5, lights (1, .5, .5) (.5, 1, .5) (.5, .5, 1)):
     * nothing was made current for this draw. A character's own set (made current by its draw) is kept. */
    if (g[0x38 / 4] != 0.5f || g[0x3c / 4] != 0.5f || g[0x40 / 4] != 0.5f || g[0x68 / 4] != 1.0f || g[0x6c / 4] != 0.5f || g[0x78 / 4] != 1.0f) return;
    for (k = 0; k < 0x1a0; k += 4) *(u32 *)(scene_state + k) = *(volatile u32 *)(gl + k);       /* the live state ... */
    for (k = 0; k < SL_HI - SL_LO; k += 4) *(u32 *)(scene_state + SL_LO + k) = *(u32 *)(scene_lights + k);   /* ... lit by the scene */
    /* a count of our own: follows the global's changes (fade, fog) and changes every frame (0x36270 resets the global's to -1
     * each frame: an object recorded last frame must not keep last frame's light list) */
    *(u32 *)(scene_state + 0x20) = (*(u32 *)(scene_state + 0x20) ^ 0x40000000u) + (snap_serial << 20);
    *(s16 *)(scene_state + 0x24) = scene_light_id;
    *(u32 *)(scene_state + 0x34) = 0; *(u32 *)(scene_state + 0x104) = 0;   /* cached GE lists: rebuilt in this frame's memory */
    *(u32 *)(scene_state + 0x164) = 0; *(u32 *)(scene_state + 0x17c) = 0;
    regs[W_A1] = (u32)scene_state;
}
void lsw1_scenelights_pre(u32 *regs)
{
    u8 *area = GAME_cur_area, *set = (u8 *)regs[W_A0], *rtl, *r;
    float *col, *dir;
    int k, s, have;
    if (!lsw1_scene_lit || !area || !set) return;
    if (!(*(volatile s32 *)(area + 0x11c) >= LSW1_FIRST_AREA || diner_now(area))) return;
    rtl = *(u8 **)(area + 0x113c);
    if (!rtl) return;
    col = (float *)(set + 0x78); dir = (float *)(set + 0x9c);
    for (s = 0; s < 9; s++) col[s] *= 0.5f;                         /* the lookup's 2x: half of LSW1's light, as the ambient */
    for (k = 0; k < 128; k++) {
        r = rtl + 4 + k * 0x8c;
        if (!*(volatile u16 *)(r + 0x5e)) continue;
        if (r[0x58] == 1) { float *c = (float *)(r + 0x24), *a = (float *)(set + 0xc0); a[0] = c[0]; a[1] = c[1]; a[2] = c[2]; }
        else if (r[0x58] == 4) {
            float *d = (float *)(r + 0x0c), *c = (float *)(r + 0x18);
            for (have = 0, s = 0; s < 3 && !have; s++)
                have = dir[s * 3] == d[0] && dir[s * 3 + 1] == d[1] && dir[s * 3 + 2] == d[2] && col[s * 3] + col[s * 3 + 1] + col[s * 3 + 2] > 0.0f;
            if (have) continue;
            for (s = 0; s < 3; s++) if (col[s * 3] + col[s * 3 + 1] + col[s * 3 + 2] <= 0.0f) break;
            if (s == 3) continue;                                        /* all three in use (none of LSW1's areas) */
            col[s * 3] = c[0]; col[s * 3 + 1] = c[1]; col[s * 3 + 2] = c[2];
            dir[s * 3] = d[0]; dir[s * 3 + 1] = d[1]; dir[s * 3 + 2] = d[2];
        }
    }
}
/* hook 0x0012d9d4 in 0x12d9c0(area), displaced `sw s7,0x88(sp) ; sw fp,0x8c(sp)`; s6 = area struct */
static void area_start_body(u32 *regs)
{
    u8 *area = (u8 *)regs[R_S6];
    s32 idx, lvl;
    const lsw1_level_info *row;
    if (!area) return;
    idx = *(volatile s32 *)(area + 0x11c);
    lvl = *(volatile s32 *)(area + 0x120);
    if (pend_valid) {                    /* first area after the Diner door: FR2's fr_exit() reset the modes */
        pend_valid = 0;
        GAME_freeplay = pend_freeplay; GAME_mode_b = pend_mode_b;
        if (pend_freeplay) GAME_fp_mode = pend_fp_mode;
    }
    if (bh_on()) { ctx_level = -1; return; }
    if (idx == AREA_DINER) { ctx_level = -1; from_diner = -1; last_c1 = last_c2 = -1; return; }
    row = row_of(lvl);
    if (row && (lvl >= LSW1_FIRST_LEVEL || lvl == from_diner)) ctx_level = lvl;
    else if (ctx_level >= 0 && (idx == AREA_KEEP1 || idx == AREA_KEEP2)) { /* keep */ }
    else { ctx_level = -1; from_diner = -1; }
}
void lsw1_area_start_hook(u32 *regs)
{
    area_start_body(regs);
    ret_party = 0;                      /* #34: the Diner's load (0x127ae8) is over: a set-up flag left unused ends here */
    lsw1_moves_side(ctx_level >= 0 || diner_now((u8 *)regs[R_S6]));
    lsw1_obsfx_start((u8 *)regs[R_S6]); lsw1_fx_start();
    lsw1_grid_area();                   /* the character grid shows the page of this game */
    lsw1_sm_labels(ctx_level >= 0);      /* text 55 / 56 = LSW1's hub strings inside an LSW1 level only */
}

int lsw1_diner_is_now(void) { return GAME_cur_area && diner_now(GAME_cur_area); }

/* ---------------------------------------------------------------- F3 Diner set-up */
/* hook 0x0012dbe4, displaced `lw a0,0x120(s6) ; ori a1,zero,0x1c` (hub spawn test; every path of 0x12d9c0 passes) */
void lsw1_diner_setup_hook(u32 *regs)
{
    u8 *area = (u8 *)regs[R_S6];
    const lsw1_level_info *row;
    if (!diner_now(area)) return;
    lsw1_info_start(area); lsw1_kits_start(area);               /* locks and lights of the doors */
    row = row_of(ret_level);
    ret_level = -1;
    if (row && row->door) {
        u8 *rec = GAME_find_door(area, row->door);
        if (rec) GAME_strcpy(GAME_start_spline_name, (const char *)rec);   /* applied by 0x125a44 at 0x12dd84 */
    }
}

/* ---------------------------------------------------------------- F4 Diner doors */
/* hook 0x00125fe4 in the door handler, displaced `lw a1,-0x63c8(gp) ; lw a2,0x11c(a1)`; a0 = next area the door
 * just set (gp-0x6448). The handler continues `beq a0,a2(cur area) -> return`, so a0 = cur area ends it. */
void lsw1_door_hook(u32 *regs)
{
    u8 *area = GAME_cur_area;
    s32 next = (s32)regs[W_A0], lvl, id;
    const lsw1_level_info *row;
    if (!diner_now(area)) return;
    lvl = area_level(next);
    row = row_of(lvl);
    if (!row || row->is_ending || !row->door) return;
    id = *(volatile s32 *)(area + 0x11c);
    regs[W_A0] = (u32)id;                           /* end the handler: the door itself loads nothing */
    if (!level_unlocked(lvl)) { GAME_next_level = -1; return; }
    /* the Cantina hub's own door-menu sequence 0x126030..0x1260b0 */
    GAME_ui_enter();
    GAMEA2_hub_pick = next;
    GAME_next_level = -1;
    GAMEA2_hub_f1 = 0.0f; GAMEA2_hub_f2 = 0.0f; GAMEA2_hub_f3 = 0.0f;
    GAMEA2_hub_cam_reset();
    GAMEA2_hub_menu_flag = 1;
    GAME_menu_push((*(volatile u8 *)(LSW1_LEVEL_REC(lvl) + 0x2e) & 4) ? 0x11 : 0x10, -1, -1);
    GAME_ui_leave();
    door_pending = lvl;
    lsw1_info_menu(lvl);
}

/* ---------------------------------------------------------------- F5 results */
static s32 res_level = -1;
static u8  res_story_was;
static u16 res_pct;
static u8  res_bricks;
/* wraps 0x000f603c / 0x000f6c74 `jal 0x1475cc(level, flag)` */
void lsw1_results_pre(u32 *regs)
{
    s32 lvl = (s32)regs[W_A0];
    const lsw1_level_info *row = row_of(lvl);
    u8 *r;
    res_level = -1;
    if (bh_on() || !row || row->is_ending || !(r = rec_any(lvl))) return;
    res_level = lvl;
    res_story_was = r[1];
    res_pct = GAMEA2_save_pct; res_bricks = GAMEA2_save_bricks;
    lsw1_pages_pre(lvl); lsw1_superkit_before();
}
static void lsw1_results_post_body(u32 *regs)
{
    s32 lvl = res_level;
    const lsw1_level_info *row = row_of(lvl), *nrow;
    u8 *r;
    int i;
    (void)regs;
    res_level = -1;
    if (lvl < 0 || !row || !(r = rec_any(lvl))) return;
    if (lvl >= LSW1_FIRST_LEVEL) { GAMEA2_save_pct = res_pct; GAMEA2_save_bricks = res_bricks; }  /* no LSW2 weights/bricks */
    /* F1 (notes/F1.md). Results 0x1475cc only runs for a finished level, and it records the story (0x148208: res+0x94
     * free play == 0) with no other completion test, so the same run in free play (res+0x94 != 0) is "free play done". */
    if (lvl >= LSW1_FIRST_LEVEL && GAMEF1_results[0x94]) lsw1_level_set_fp_done(lvl);
    if (lsw1_bonus_level >= 0 && all_tj()) {                 /* LSW1 0x2628c8: SAVE+0x1b0 (bonus rec+0) = 1 */
        u8 *b = lsw1_level_rec(lsw1_bonus_level);
        if (b) b[0] = 1;
    }
    if (res_story_was || !r[1]) return;
    /* newly completed story */
    nrow = row_of(row->next_level);
    if (nrow && !nrow->is_ending && nrow->level >= LSW1_FIRST_LEVEL) { u8 *n = lsw1_level_rec(nrow->level); if (n) n[0] = 1; }
    if (lvl == lsw1_first_story_level)                           /* LSW1 0x2625b0: Ep I ch1 opens Ep II/III ch1 */
        for (i = 0; lsw1_first_story_unlocks[i] >= 0; i++) { u8 *n = lsw1_level_rec(lsw1_first_story_unlocks[i]); if (n) n[0] = 1; }
    for (i = 0; i < lsw1_unlocks_count; i++) {
        if (lsw1_unlocks[i].level == lvl && lsw1_unlocks[i].names) {
            const char *const *nm;
            for (nm = lsw1_unlocks[i].names; *nm; nm++) lsw1_chars_story_unlock_name(*nm);
        }
    }
}
/* F1: the post-results work above, then one recompute so SAVE+0x3d0 = LSW2 + LSW1 points (lsw1_pct.c hook 0x110684).
 * Only for the runs handled here (LSW1 levels); LSW2 levels keep the stock increments. */
void lsw1_results_post(u32 *regs)
{
    int handled = res_level >= 0, lvl = res_level;
    lsw1_results_post_body(regs);
    if (handled) { lsw1_pct_refresh(); lsw1_pages_post(lvl); lsw1_superkit_after(); lsw1_sm_results(lvl); }
}


/* ---------------------------------------------------------------- E2: single-scene arena for LSW1 levels
 * review_D2 #1 (memory headroom). The boot arena split 0xf4778..0xf4830 gives each of the two area structs
 * 0x369b10 (A) and 0x36b5c8 (B = A+0x1ab8) half of the scene heap: A [+0x100 base, +0x104 cur, +0x108 end),
 * B the same at A+0x1bb8.. (stored as A+0x1bb8/+0x1bbc/+0x1bc0). Areas alternate between A and B (0xf3cb4) so
 * the next area can be streamed in while the current one plays (0x128d2c). LSW2's own level type bit 0x08
 * (level record +0x2e) switches that off for big single scenes (vanilla: hub 28, bonus 27, vehicle bonuses
 * 8/17/26, SpeederChase 20; ours already: e3_01 0x39, e3_03 0x18): at a level change 0x1279c0 (called from
 * 0xf6054 / 0x12e8b8) merges the arenas (A+0x108 = heap end, B's end = the old midpoint, gp-0x63c4/-0x63c8 = A),
 * 0xf3cf8 loads every area of the level into A, 0x128d84 skips the neighbour streaming, 0xf70bc skips B's unload;
 * leaving to a level without the bit splits the heap again (same code). These five sites are the bit's only
 * readers. 0x128154 unloads A's old area and resets its arena before each load, so play-area -> play-area
 * transitions work in one struct like vanilla's area -> Status ones.
 * Effect: every LSW1 area gets the whole scene heap (about 2 x 5.2 MB) instead of half of it, which also absorbs
 * this build's module growth (~146 KB less per half than vanilla); cost: no background streaming of the next
 * area (door transitions load in the fade, as in vanilla's flag-0x08 levels). LSW2 levels
 * keep their own types. Set once at boot (lsw1_sd_init_pre, savedata init in the boot function) on the moved
 * level table, so the type byte in the generated table stays the manifest's (verify_tables.py).
 * LSW1_SINGLE_ARENA=0 turns it off. */
#ifndef LSW1_SINGLE_ARENA
#define LSW1_SINGLE_ARENA 1
#endif
#define LEVEL_SINGLE_SCENE 0x08
/* Dexter's Diner (area 59, LSW1's map_e: 400 terrain groups, 185 moving platforms, 215 static entries) needs more room
 * than an LSW2 area record gives (u16 +0x4c max_ter_group 256, +0x4a max_ter_platform 128). fr_mode.c raised them only
 * when the free-roam set-up ran, so a Diner entered any other way kept 256 / 128: the terrain loader's index list
 * (terrain +0x1bb4, sized by +0x4c) then took 158 static + 128 platform indices = 286 > 256 and ran into the platform
 * entries behind it (crash at 0x668a0, depending on padding, i.e. on the code size), and platforms past the 128th had no
 * collision at all. Set both once at boot; the values cover 158 + 192 = 350 list entries. */
#define DINER_TER_GROUPS    400
#define DINER_TER_PLATFORMS 192
void lsw1_levels_boot(void)
{
#if LSW1_SINGLE_ARENA
    int l;
    for (l = LSW1_FIRST_LEVEL; l < LSW1_LEVEL_TOTAL; l++)
        *(volatile u8 *)(LSW1_LEVEL_REC(l) + 0x2e) |= LEVEL_SINGLE_SCENE;
#endif
    if (*(volatile u16 *)(LSW1_AREA_REC(AREA_DINER) + 0x4c) < DINER_TER_GROUPS) *(volatile u16 *)(LSW1_AREA_REC(AREA_DINER) + 0x4c) = DINER_TER_GROUPS;
    if (*(volatile u16 *)(LSW1_AREA_REC(AREA_DINER) + 0x4a) < DINER_TER_PLATFORMS) *(volatile u16 *)(LSW1_AREA_REC(AREA_DINER) + 0x4a) = DINER_TER_PLATFORMS;
}
