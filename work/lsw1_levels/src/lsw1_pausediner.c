/* lsw1_pausediner.c - pause-menu entry "Dexter's Diner" in the Cantina hub and in free-roam Mos Eisley.
 * Owner 2026-12-09: the walk to the Diner (walkway -> spaceport -> Falcon) takes long, so the pause menu gets a
 * direct way in; the Falcon route stays.
 *
 * The pause menu is menu 4 of the menu table (record at 0x24a6d8: +0x10 draw/build 0x10ce10, +0x14 select 0x10cc44).
 * The build function runs every frame and adds its entries with 0xc2e24(menu, text, alpha); menu+0x90 is the running
 * entry index, menu+0x34 the selected entry, menu+0x68 "an entry was chosen".
 *   build : before the stock last entry is added, one more entry (text L1SM_TEXT_DINER = LSW1's "Dexter's Diner");
 *   select: when that entry was chosen: leave the pause (what "Resume" does, 0xf49ac(1)) and enter the Diner with
 *           fr_diner_enter() (fr_mode.c: FR set-up + next area 59), the same call an LSW1 level's exit uses.
 * Shown only in the hub level (0x1c) and while FR is on outside the Diner itself; never in bounty-hunter mode.
 *
 * The way back (issue #37): in the Diner the same slot holds "Mos Eisley Cantina" (LSW2's own text 55, the stock last
 * entry of LSW2's levels), directly below Wireless Lobby. Choosing it does what that stock entry does in a level
 * (0x10cc44: menu_push(9, 1, -1)): the confirm "Exit to Mos Eisley Cantina?". That confirm's Yes (0x10d33c) loads the
 * Cantina (exit_to(0xb0)) in a level, but quits to the title in the hub level, and the Diner is loaded under the hub
 * level (cur_area+0x120 == 0x1c), so Quit's own "Exit to Mos Eisley Cantina?" took the player to the title screen.
 * lsw1_pd_quit_select (menu 9's select) gives the Diner the level branch: Yes loads the Cantina. Leaving the Diner
 * ends free roam as any other exit does (fr_mode.c fr_area_hook -> fr_exit: studs banked, tables restored).
 * No per-frame work outside the open pause menu. */
#include "bh.h"
#include "lsw1_statusmenu_text.h"

extern void GAMEPD_pause_build(u8 *menu);                              /* 0x0010ce10 */
extern void GAMEPD_pause_select(u8 *menu);                             /* 0x0010cc44 */
extern void GAMEPD_menu_add(u8 *menu, const char *text, u32 alpha);    /* 0x000c2e24 */
extern void GAMEPD_unpause(u32 one);                                   /* 0x000f49ac */
extern volatile s32 GAMEPD_menu_alpha;                                 /* 0x0025b9d4 gp-0x6e94 */
extern void GAMEPD_quit_select(u8 *menu);                              /* 0x0010d33c menu 9 (quit confirm) select */
extern void GAMEPD_menu_push(s32 menu, s32 a, s32 b);                  /* 0x000c2738 */
extern void GAMEPD_exit_to(s32 area);                                  /* 0x0010ac90 load an area (next area + fade) */
extern s32  GAMEPD_sfx_id(const char *name);                           /* 0x0009bf08 */
extern volatile s32 GAMEPD_demo;                                       /* 0x0025c060 gp-0x6808: demo mode */
extern u8 *volatile GAME_cur_area;                                     /* 0x0025c4a0 (+0x11c area id, +0x120 level id) */
extern u32 GAMEC_text_ptrs[];                                          /* 0x0036ef68 text id -> string */
int  fr_on(void);                                                      /* fr_mode.c */
void fr_diner_enter(void);
int  bh_on(void);

#define LEVEL_HUB   0x1c
#define AREA_DINER  59
#define AREA_CANTINA 0xb0                /* 176, what 0x10d33c loads */
#define TEXT_CANTINA 55                  /* LSW2 "Mos Eisley Cantina" */
#define MENU_QUIT   9                    /* "Exit to Mos Eisley Cantina?" yes/no */

volatile s32 lsw1_pd_index = -1;        /* entry index of our entry in the pause menu being shown, -1 = absent */
volatile s32 lsw1_pd_cantina;           /* 1: that entry is "Mos Eisley Cantina" (in the Diner), 0: "Dexter's Diner" */

static int in_diner(void)
{
    u8 *area = GAME_cur_area;
    return area && !bh_on() && fr_on() && *(volatile s32 *)(area + 0x11c) == AREA_DINER;
}

static int pd_wanted(void)
{
    u8 *area = GAME_cur_area;
    if (!area || bh_on()) return 0;
    if (*(volatile s32 *)(area + 0x11c) == AREA_DINER) return 0;
    return *(volatile s32 *)(area + 0x120) == LEVEL_HUB || fr_on();
}

/* wrap 0x0010cf74 (pre): the build function's last `jal 0xc2e24`, which adds the stock last entry ("Quit" in the hub,
 * text 55 elsewhere); a0 = menu. Our entry is added first, so it sits directly above that one (owner 2026-12-09). */
void lsw1_pd_build_pre(u32 *regs)
{
    u8 *menu = (u8 *)regs[4];
    u32 text;
    lsw1_pd_index = -1;
    lsw1_pd_cantina = in_diner();
    if (lsw1_pd_cantina) text = GAMEC_text_ptrs[TEXT_CANTINA];
    else if (pd_wanted()) text = GAMEC_text_ptrs[L1SM_TEXT_DINER];
    else return;
    if (!text) return;
    lsw1_pd_index = *(volatile s32 *)(menu + 0x90);
    GAMEPD_menu_add(menu, (const char *)text, (u32)GAMEPD_menu_alpha & 0xff);
}

void lsw1_pd_select(u8 *menu)
{
    s32 sel = *(volatile s32 *)(menu + 0x34);
    if (lsw1_pd_index >= 0 && (lsw1_pd_cantina ? in_diner() : pd_wanted())) {
        if (*(volatile s32 *)(menu + 0x68) && sel == lsw1_pd_index) {
            if (lsw1_pd_cantina) {                      /* as the stock "Mos Eisley Cantina" entry (0x10cc44) */
                *(volatile s32 *)(menu + 0x50) = GAMEPD_sfx_id("MenuSelect");
                GAMEPD_menu_push(MENU_QUIT, 1, -1);
                return;
            }
            lsw1_pd_index = -1;
            GAMEPD_unpause(1);
            fr_diner_enter();
            return;
        }
        if (sel > lsw1_pd_index) {                      /* the stock entry below ours: the stock handler's own index */
            *(volatile s32 *)(menu + 0x34) = sel - 1;
            GAMEPD_pause_select(menu);
            if (*(volatile s32 *)(menu + 0x34) == sel - 1) *(volatile s32 *)(menu + 0x34) = sel;
            return;
        }
    }
    GAMEPD_pause_select(menu);
}

/* Menu 9 (the "Exit to Mos Eisley Cantina?" confirm) select, word 0x0024a778 (menu table record 9 +0x14, was 0x10d33c).
 * In the Diner, Yes takes 0x10d33c's level branch: exit_to(0xb0) with the "MenuSelect" sound. Everything else, and
 * every other place, is the stock handler. */
void lsw1_pd_quit_select(u8 *menu)
{
    if (in_diner() && !GAMEPD_demo && *(volatile s32 *)(menu + 0x68) && *(volatile s32 *)(menu + 0x34) == 0) {
        GAMEPD_exit_to(AREA_CANTINA);
        *(volatile s32 *)(menu + 0x50) = GAMEPD_sfx_id("MenuSelect");
        return;
    }
    GAMEPD_quit_select(menu);
}
