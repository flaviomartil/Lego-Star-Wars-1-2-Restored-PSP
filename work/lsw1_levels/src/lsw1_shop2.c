/* lsw1_shop2.c - workstream D1: Dexter's counter in the Diner (area 59) opens the shop with the LSW1 character list.
 * See notes/C.md "Shop trigger (D1)". All addresses are BOOT.BIN (gp = 0x262868).
 *
 * How the Cantina opens its shop (found here): the Cantina's area record (176) has a per-frame area callback at
 * record +0x1c (0x1569e8), called by 0x1263f0 every frame through cur_area+0x12c (the record pointer). At
 * 0x156c6c..0x156dec it opens shop mode 0xe when a human player (+0x20c & 0x80) stands idle (+0xd7d == -1) on the
 * ground (+0x291) on terrain type 0xe (+0x295 = the floor surface type written by 0xf8674/0x1335e0 from the floor
 * poly, not a "being served" state; the BH pad uses the same test with type 0x14). The barman (char 16) plays no
 * part in opening: he only hides the HUD when near. LSW1's Diner floor has no 0xe surface (its shop surface is 0x1b,
 * see below), and area 59's record has no callbacks at all, so nothing ever opened.
 *
 * What this file does (root cause: give the Diner the Cantina's own shop hook, set up once per Diner load):
 *  D1 hook 0x12fd74 (area start 0x12f958, just before the area-init callback record+0x14 is read; s2 = area):
 *     area 59 as the Diner (FR on, BH off): clear the Cantina's stale "shop_cam" pointers, and install
 *     lsw1_diner_tick as area 59's per-frame callback
 *     (record+0x1c), the slot the engine provides for exactly this. Any other load of area 59 (the stock
 *     Episode4Ending_A cutscene) puts the stock 0 back. Nothing is polled anywhere else.
 *  lsw1_diner_tick: a port of the Cantina's open logic (0x156c14..0x156dec) with LSW1's floor type. LSW1 opens its
 *     shop the same way (Diner frame 0x24f008: a human player on the ground (+0x27d), idle (+0x7db == -1), on floor
 *     type 0x1b (+0x281), then menu 0xc). map_e.ter has exactly one 0x1b quad, the grey-outlined pad (x -0.42..0.69,
 *     z 0..4.23); the PSP engine writes the floor type into +0x295 for any type, so the Cantina's test with 0x1b in
 *     place of 0xe is LSW1's test. (Issue #35: the earlier "COUNTERA/B locators + 0.4" box was a guess; those
 *     locators are where customers stand at the counter, and the shop opened from out in the room.)
 *     Same globals: shop-open flag, re-arm byte (step off the pad before it reopens),
 *     0.6 s cooldown. Per-frame because the stock trigger is per-frame; it runs only while the Diner is loaded.
 *     Opening = lsw1_shop_enter() (C: Dexter's LSW1 list and prices) + the Cantina's open sequence.
 *  The pages are LSW1's: hints, characters, extras, enter code. LSW2's shop (0x1df0e4..0x1e4b00) is LSW1's
 *     (0x2d99a8..0x2dede0) carried on: same shelf_top / shelf_bottom / shelf_6 / shop_cam splines, shop_* models, carousel
 *     and code entry, and the Diner's scene holds all of those. So the engine's own set-up 0x1e254c runs once on the Diner
 *     (from D1), its draws are called from area 59's record like the Cantina's (+0x24 3D, +0x28 HUD), and only the goods
 *     are LSW1's: shop_fill() writes the three pages' items, the jal shims below buy / show / accept codes for them.
 *  D2 hook 0x10d478 (shop exit, the single exit of mode 0xe: 0x10d51c / 0x10d668 / 0x10d6ec): lsw1_shop_leave().
 */
#include "bh.h"
#include "bh_abi.h"
#include "chars_lsw1.h"
#include "lsw1_save.h"
#include "lsw1_shop_gen.h"
#include "chars_lsw1_gen.h"

extern int  GAMED1_cur_screen(void);          /* 0x0010ac38 */
extern int  GAMED1_item_menu_top(void);       /* 0x000c639c */
extern void GAMED1_ui_enter(void);            /* 0x0014ed50 */
extern void GAMED1_ui_leave(void);            /* 0x00140d20 */
extern void GAMED1_menu_push(int id, int a, int b);     /* 0x000c2738 */
extern u8  *GAMED1_loc_find(void *ai, const char *name);   /* 0x000d85b4 */
extern volatile u32 GAMED1_players[8];        /* 0x002498dc */
extern u8   GAMED1_save[];                    /* 0x0036e880 */
extern u8   GAMED1_save_shadow[];             /* 0x00383e48 */
extern volatile float GAMED1_dt;              /* 0x0025de28 */
extern volatile s32 GAMED1_shop_open;         /* 0x0025ce80 */
extern volatile u8  GAMED1_shop_rearm;        /* 0x0025de2c */
extern volatile float GAMED1_shop_cooldown;   /* 0x0034bf58 */
extern volatile float GAMED1_hud_hide;        /* 0x0025dfa4 */
extern volatile s32 GAMED1_g65d0, GAMED1_g65d4;            /* 0x0025c298 / 0x0025c294 */
extern volatile float GAMED1_f48c0, GAMED1_f466c;          /* 0x0025dfa8 / 0x0025e1fc */
extern volatile u32 GAMED1_menu_handler;                                      /* 0x25d844 */
extern volatile float GAMED1_menu_f4fcc;                                      /* 0x25d89c input delay */
extern volatile s32 GAMED1_menu_page;                                         /* 0x25e294 */
extern volatile s32 GAMED1_car_idx[];                                          /* 0x3ab488 s32[7] */
extern volatile s32 GAMED1_shop_count;        /* 0x0025e28c */
extern u8 GAMED1_hint_items[], GAMED1_extra_items[], GAMED1_char_items[];      /* 0x3a8540 / 0x384a90 / 0x382180 */
extern u32 GAMED1_shop_letters[];             /* 0x3a80c0 shop_a.. shop_9 handles, 3 words each */
extern volatile s32 GAMED1_hint_count, GAMED1_extra_count;                     /* 0x25e010 / 0x25e290 */
extern volatile s32 GAMED1_hint_idx[7], GAMED1_extra_idx[7];                   /* 0x3ab410 / 0x3ab500 ([3] = in front) */
extern u32 GAMED1_studs[];                    /* 0x36ec4c */
extern volatile float GAMED1_item_pulse, GAMED1_item_pulse_len, GAMED1_stud_flash;   /* 0x25ce90 / 0x25ce8c / 0x25e138 */
extern volatile float GAMED1_code_msg, GAMED1_code_msg_len;                    /* 0x25cee0 / 0x25cee4 */
extern volatile s32 GAMED1_code_known, GAMED1_code_bounce, GAMED1_code_letter; /* 0x25ce88 / 0x25ceec / 0x25e2a8 */
extern u8 *volatile GAMED1_code_item;         /* 0x25d898 */
extern volatile s8 GAMED1_code_pos;           /* 0x25e2a0 */
extern volatile char GAMED1_code_text[6];     /* 0x257565 */
extern char GAMED1_code_page[];               /* 0x1e3724 */
extern u8 GAMED1_shop_sound_pos[];            /* 0x3ab394 */
extern u32 GAMEC_text_ptrs[];                 /* 0x36ef68 */
extern void GAMED1_shop_setup(void), GAMED1_shop_draw(void), GAMED1_shop_hud(void);  /* 0x1e254c / 0x1e2258 / 0x1e2288 */
extern volatile u32 GAMED1_level_icons;       /* 0x25c088 the Cantina level's all-icons scene */
extern u32  GAMED1_scene_load(void *cur, u32 end, const char *path);           /* 0x31650 */
extern u32 lsw1_chars_models[];               /* gen_chars.py: the loaded characters' own icon scenes, by character (was 0x381230); 0 = none */
static void scene_per_pass(u32 scene);
extern void GAMED1_after_icons(u8 *area);     /* 0x18e4c0 */
extern void GAMED1_lights_icon(float k);      /* 0x1d488c */
extern void GAMED1_stud_total(int which);     /* 0x13f25c the Cantina's total at the top (from 0x143bc4, hub level only) */
extern int  GAMED1_buy_item(u8 *page, int i), GAMED1_can_buy(void);            /* 0x1df90c / 0x1e22bc */
extern void GAMED1_hint_set(int id, int force);                                /* 0x140bac */
extern int  GAMED1_special_find(void *scene, void *handle, const char *name, int warn);   /* 0x15808 */
extern void GAMED1_sound(const char *name, const void *pos);                   /* 0x9c9fc */
void lsw1_extras_area(u8 *area);
void lsw1_crowd_start(void), lsw1_crowd_stop(void), lsw1_crowd_init(u8 *area), lsw1_crowd_frame(void);   /* lsw1_crowd.c */
int  l1_hint_text(int lsw1_id);               /* lsw1_hud.c: LSW1 text id -> installed id */
void l1_hint_show_text(int t, int force);

int fr_on(void);                              /* work/diner/src/fr_mode.c */

#define AREA_DINER  59
#define R_S2        18
#define MODE_SHOP   0xe
#define SCREEN_D    0xd                       /* 0x156c30: on this screen nobody counts as on the pad */
#define PAGE_CHARS  1                         /* grid page 1 = characters (items 0x382180, 0x1e3118) */
#define FLOOR_SHOP  0x1b                      /* LSW1 0x24f008: +0x281 == 0x1b (LSW2's Cantina: 0xe) */

static u8 *diner_rec;                         /* area 59's record while our callback is installed */

/* ------------------------------------------------------------------------------------------------ pad */
/* +0x295: the floor surface type under the char, written by 0xf8674 -> 0x1335e0 from the floor poly (the Cantina's 0xe
 * test reads it). The Diner's pad quad keeps LSW1's type 0x1b. */
static __attribute__((noinline)) int on_pad(const volatile u8 *p)
{
    return *(const volatile u8 *)(p + 0x295) == FLOOR_SHOP;
}
/* the Cantina's per-player test 0x156c6c..0x156d18 with LSW1's floor type (LSW1 0x24f008 makes the same test) */
static __attribute__((noinline)) int anyone_on_pad(void)
{
    int i;
    for (i = 0; i < 2; i++) {
        const volatile u8 *p = (const volatile u8 *)GAMED1_players[i];
        if (p && (*(const volatile u32 *)(p + 0x20c) & 0x80) && *(const volatile s8 *)(p + 0x291) != 0
              && *(const volatile s8 *)(p + 0xd7d) == -1 && on_pad(p))
            return 1;
    }
    return 0;
}

/* ------------------------------------------------------------------------------------------------ goods */
/* Item, 0x5c bytes: +0 name, +0x28 model name, +0x48 u16 id, +0x4a type (0 character, 1 hint, 3 extra), +0x4b bought,
 * +0x4c price, +0x50 model handle (12 bytes). */
#define IT_SIZE 0x5c
static u8 *hint_item(int i)  { return GAMED1_hint_items + i * IT_SIZE; }
static u8 *extra_item(int i) { return GAMED1_extra_items + i * IT_SIZE; }
static void scopy(char *d, const char *s, int max) { while (--max > 0 && s && *s) *d++ = *s++; *d = 0; }
static const char *l1_text(int lsw1_id)
{
    int t = l1_hint_text(lsw1_id);
    return t > 0 && GAMEC_text_ptrs[t] ? (const char *)GAMEC_text_ptrs[t] : "?";
}

/* LSW1 0x2d9b90 (extras) and 0x2da390.. (hints): the pages' items from LSW1's tables and the save block. `scene` only once
 * per load: model look-ups in the Diner's scene. Extras keep id 0: the engine's tests on the id (0x1e1914, 0x1e45bc) are
 * LSW2's red-brick conditions, which an id below 6 always passes; LSW1 has none. */
static __attribute__((noinline)) void shop_fill(void *scene)
{
    int i, k;
    for (i = 0; i < LSW1_SHOP_HINTS; i++) {
        u8 *it = hint_item(i);
        *(u16 *)(it + 0x48) = (u16)i; it[0x4a] = 1;
        *(u32 *)(it + 0x4c) = (u32)lsw1_shop_hints[i][1];
        it[0x4b] = !lsw1_shop_hints[i][1] || ((lsw1_save_shop[1] >> i) & 1);
        if (scene) for (k = 0; k < 3; k++) ((u32 *)(it + 0x50))[k] = GAMED1_shop_letters[i * 3 + k];   /* 0x1e2ae0: shop_a.. */
    }
    GAMED1_hint_count = LSW1_SHOP_HINTS;
    for (i = 0; i < LSW1_EXTRAS; i++) {
        u8 *it = extra_item(i);
        scopy((char *)it, l1_text(lsw1_extra_defs[i].text), 0x28);
        *(u16 *)(it + 0x48) = 0; it[0x4a] = 3;
        *(u32 *)(it + 0x4c) = (u32)lsw1_extra_defs[i].price;
        it[0x4b] = (LSW1_EXTRAS_OWNED >> i) & 1;
        if (scene) {
            scopy((char *)it + 0x28, lsw1_extra_defs[i].model, 0x20);
            GAMED1_special_find(scene, it + 0x50, lsw1_extra_defs[i].model, 1);
        }
    }
    GAMED1_extra_count = LSW1_EXTRAS;
}

static void carousel(volatile s32 *idx, int n)        /* 0x1e2c84..0x1e2d34: item n-3.. in slots 0..6, item 0 in front */
{
    int k;
    for (k = 0; k < 7; k++) idx[k] = n > 0 ? ((n + k - 3) % n + n) % n : 0;
}

/* Once per Diner load: the Cantina init's shop part (0x1527xx: jal 0x1e254c) with Dexter's character list in the grid. */
static __attribute__((noinline)) void shop_init(u8 *area)
{
    int i;
    for (i = 0; i < LSW1_CHARS_TOTAL; i++) scene_per_pass(lsw1_chars_models[i]);
    lsw1_shop_enter();
    GAMED1_shop_setup();
    shop_fill(*(void *volatile *)(area + 0x144));
    lsw1_shop_leave(); lsw1_shop_enter(); lsw1_shop_leave();     /* the set-up rewrote the character items and their count */
    carousel(GAMED1_car_idx, GAMED1_shop_count);
    carousel(GAMED1_hint_idx, LSW1_SHOP_HINTS);
    carousel(GAMED1_extra_idx, LSW1_EXTRAS);
}

/* ------------------------------------------------------------------------------------------------ buying, codes */
static __attribute__((noinline)) void shop_flash(void) { GAMED1_item_pulse = GAMED1_item_pulse_len; }
static __attribute__((noinline)) void shop_poor(void)  { GAMED1_stud_flash = 1.5f; }

/* jal 0x1e04d4 (was 0x1df90c(page items, index) -> 1 bought / nothing to do, 0 no, -1 too expensive). LSW1 0x2da9e8. */
int lsw1_shop_buy_item(u8 *page, int i)
{
    u8 *it = page + i * IT_SIZE; u32 price;
    if (!lsw1_shop_active || it[0x4a] == 0) return GAMED1_buy_item(page, i);
    if (it[0x4b]) return it[0x4a] == 1;
    price = *(u32 *)(it + 0x4c);
    if (*GAMED1_studs < price) { shop_poor(); return -1; }
    lsw1_save_shop[1] |= 1u << (it[0x4a] == 1 ? i : 16 + i);
    *GAMED1_studs -= price;
    it[0x4b] = 1;
    shop_flash();
    GAMED1_sound("Shop_BuyCheat", GAMED1_shop_sound_pos);
    return 1;
}

/* jal 0x1e30c4 (was 0x140bac(hint id, 1)): the text of the bought hint in front. */
void lsw1_shop_show_hint(int id, int force)
{
    if (!lsw1_shop_active) { GAMED1_hint_set(id, force); return; }
    l1_hint_show_text(l1_hint_text(lsw1_shop_hints[GAMED1_hint_idx[3] % LSW1_SHOP_HINTS][0]), force);
}

/* jal 0x1e24bc (was 0x1e22bc()): is the Buy prompt lit. LSW1 0x2de748. */
int lsw1_shop_can_buy(void)
{
    if (!lsw1_shop_active || GAMED1_menu_page == PAGE_CHARS) return GAMED1_can_buy();
    if (GAMED1_menu_page == 0) return !hint_item(GAMED1_hint_idx[3])[0x4b];
    return !extra_item(GAMED1_extra_idx[3])[0x4b];
}

static __attribute__((noinline)) void code_result(u8 *item, int ok)
{
    GAMED1_code_item = item; GAMED1_code_known = 0; GAMED1_code_bounce = ok;
    if (item) { shop_flash(); GAMED1_code_msg = GAMED1_code_msg_len; }
    GAMED1_sound(ok ? "Shop_BuyCheat" : "Shop_NotEnufMuny", GAMED1_shop_sound_pos);
}
static int code_is(const char *c) { int i; for (i = 0; i < 6; i++) if (GAMED1_code_text[i] != c[i]) return 0; return 1; }
static __attribute__((noinline)) int code_ready(void) { return GAMED1_menu_f4fcc - GAMED1_dt <= 0.0f; }

/* wrap 0x10d52c (jal 0x1e0cc4(menu), the shop's update): the code page's confirm is handled here with LSW1's codes
 * (LSW1 0x2dc3f8..0x2dc5bc: a character's code lets it be bought, an extra's code gives the extra) and hidden from the
 * engine, whose codes and save bits are LSW2's. */
void lsw1_shop_update_pre(u32 *regs)
{
    volatile s32 *m = (volatile s32 *)regs[4]; int i;
    if (!lsw1_shop_active || GAMED1_menu_handler != (u32)GAMED1_code_page || !m[0x68 / 4] || !code_ready()) return;
    if (m[0x70 / 4] || m[0x74 / 4] || m[0x78 / 4] || m[0x7c / 4]) return;
    m[0x68 / 4] = 0;
    GAMED1_code_text[(int)GAMED1_code_pos] = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"[GAMED1_code_letter];
    for (i = 0; i < LSW1_SHOP_CODES; i++) if (code_is(lsw1_shop_codes[i])) {
        lsw1_save_shop[0] |= 1u << i; code_result(GAMED1_char_items + i * IT_SIZE, 1); return;
    }
    for (i = 0; i < LSW1_EXTRAS; i++) if (code_is(lsw1_extra_defs[i].code)) {
        lsw1_save_shop[1] |= 1u << (16 + i); extra_item(i)[0x4b] = 1; code_result(extra_item(i), 1); return;
    }
    code_result(0, 0);
}

/* ------------------------------------------------------------------------------------------------ icons */
/* A scene's models are drawn once per frame, all in the first render pass that uses it, unless its display scene has bit
 * 0x10 (then per pass). The shelf (3D pass) shows characters that can also be the HUD portrait: without the bit the
 * portrait was drawn with the shelf, and the HUD's glass disc over it. The engine sets the bit the same way for the one
 * scene it shares like this (0x127ae8, vehicle_things.gsc). */
static void scene_per_pass(u32 sc)
{
    u32 ds;
    if (sc && (ds = *(volatile u32 *)(sc + 0x1b8)) != 0) *(volatile u32 *)(ds + 0x74) |= 0x10;
}
/* jal 0x12f344 (was 0x18e4c0(area), area load 0x12edf8, right after the engine's own "all icons" step 0x12f300..0x12f340,
 * which is for area 176 and flag 0x40 areas). Dexter's characters page shows every character's icon, so the Diner gets the
 * same scene in the same slot (area+0x154: 0x110b5c takes the icons from it, 0x127ee8 frees it). Once per Diner load. */
#define ICONS_ROOM 0x400000                    /* 1.4 MB scene + what the rest of the area load takes */
void lsw1_area_icons(u8 *area)
{
    if (fr_on() && !bh_on() && *(volatile s32 *)(area + 0x11c) == AREA_DINER && !*(volatile u32 *)(area + 0x154)
        && !GAMED1_level_icons && *(volatile u32 *)(area + 0x108) - *(volatile u32 *)(area + 0x104) > ICONS_ROOM)
        scene_per_pass(*(volatile u32 *)(area + 0x154) = GAMED1_scene_load(area + 0x104, *(volatile u32 *)(area + 0x108), "stuff\\icons\\starwars_icons_all.gsc"));
    GAMED1_after_icons(area);
}

/* ------------------------------------------------------------------------------------------------ draws */
void lsw1_kits_draw(void);                  /* lsw1_diner_kits.c */
/* area 59 record +0x24 / +0x28 while it is the Diner (Cantina: 0x153674 -> 0x1e2258, 0x157aac -> 0x1e2288). The four
 * goods on the top shelf are always there; the character among them is drawn by the shop's availability rules. */
void lsw1_diner_windows(u8 *area);          /* lsw1_look.c */
void lsw1_diner_draw(u8 *area)
{
    int was = lsw1_shop_active;
    lsw1_diner_windows(area);
    lsw1_kits_draw();
    GAMED1_lights_icon(1.0f);                 /* the goods are engine-lit models and no general light of the scene
                                                  * reaches the shelf: the light set of the engine's own icon models   */
    lsw1_shop_active = 1; GAMED1_shop_draw(); lsw1_shop_active = was;
}
void lsw1_info_tick(void);
void lsw1_info_draw(void);
void lsw1_kits_tick(void);                  /* lsw1_diner_kits.c */
void lsw1_kits_hud(void);
void lsw1_diner_hud(u8 *area)
{
    volatile u32 *fl = diner_rec ? (volatile u32 *)(diner_rec + 4) : 0; u32 was;
    bh_args a = BH_ARGS0; bh_ret r;          /* 0x13f25c overwrites s0-s6 */
    (void)area;
    if (fl) { was = *fl; *fl = was | 2; bh_call((void *)GAMED1_stud_total, &a, &r); *fl = was; }      /* 0x13f25c draws for areas with bits 0x42 */
    GAMED1_shop_hud();
    lsw1_info_draw();
    lsw1_kits_hud();
}

/* ------------------------------------------------------------------------------------------------ open */
static __attribute__((noinline)) void open_floats(void)
{
    GAMED1_f48c0 = 0.0f;                      /* 0x156de8 */
    GAMED1_f466c = 1.0f;                      /* 0x156dec */
}
static __attribute__((noinline)) void shop_open(void)
{
    int i;
    lsw1_shop_enter();                        /* C: Dexter's list, LSW1 prices, page-1 items + count       */
    if (GAMED1_shop_count <= 0) { lsw1_shop_leave(); return; }
    for (i = 0; i < 0x408; i += 4)            /* 0x156d84..0x156db4: shadow copy for "save changes?"        */
        *(volatile u32 *)(GAMED1_save_shadow + i) = *(volatile u32 *)(GAMED1_save + i);
    GAMED1_shop_open = 1;                     /* 0x156dc4 */
    GAMED1_ui_enter();                        /* 0x156dc0 */
    GAMED1_ui_leave();                        /* 0x156dc8 */
    GAMED1_menu_push(MODE_SHOP, -1, -1);      /* 0x156dd8 */
    GAMED1_g65d0 = 0; GAMED1_g65d4 = 0;       /* 0x156de0 / 0x156de4 */
    open_floats();
    shop_fill(0);
    GAMED1_menu_handler = 0;                  /* 0x1e0d88: 0 = start on the main menu                          */
}

static __attribute__((noinline)) int cooldown_running(void)
{
    if (!(GAMED1_shop_cooldown > 0.0f)) return 0;
    if (!GAMED1_item_menu_top()) GAMED1_shop_cooldown = GAMED1_shop_cooldown - GAMED1_dt;   /* 0x156d4c..0x156d6c */
    return 1;
}

/* Area 59's per-frame area callback (record +0x1c, called by 0x1263f0 with a0 = area) while it is the Diner. */
void lsw1_diner_tick(u8 *area)
{
    int on;
    (void)area;
    lsw1_crowd_frame();                                                    /* lsw1_crowd.c */
    lsw1_info_tick();                                                      /* lsw1_diner_info.c */
    lsw1_kits_tick();
    if (GAMED1_shop_open) { GAMED1_hud_hide = 1.0f; return; }               /* 0x156c14..0x156c24 */
    on = GAMED1_cur_screen() != SCREEN_D && anyone_on_pad();               /* 0x156c28..0x156d18 */
    if (GAMED1_shop_rearm) { if (!on) GAMED1_shop_rearm = 0; return; }     /* 0x156d1c..0x156d34 */
    if (cooldown_running()) return;                                        /* 0x156d38..0x156d6c */
    if (GAMED1_cur_screen() != -1 || !on) return;                          /* 0x156d70..0x156d80 */
    shop_open();                                                           /* 0x156d84..0x156dec */
}

/* ------------------------------------------------------------------------------------------------ hooks */
/* D1: hook 0x0012fd74 in area start 0x12f958, displaced `lw a0,0x12c(s2) ; lw a0,0x14(a0)` (s2 = area; reached on
 * every area start, right before the area-init callback record+0x14 is read and called at 0x12fd84). */
void lsw1_shop_area_init(u32 *regs)
{
    u8 *area = (u8 *)regs[R_S2], *rec;
    if (!area) return;
    lsw1_extras_area(area);                   /* lsw1_extras.c: LSW1's extras count here or not */
    if (lsw1_shop_active) lsw1_shop_leave();  /* never left open across a load */
    if (diner_rec) { *(volatile u32 *)(diner_rec + 0x18) = *(volatile u32 *)(diner_rec + 0x1c) = *(volatile u32 *)(diner_rec + 0x24) = *(volatile u32 *)(diner_rec + 0x28) = 0; diner_rec = 0; lsw1_crowd_stop(); }   /* stock area 59: no callback */
    if (*(volatile s32 *)(area + 0x11c) != AREA_DINER || !fr_on() || bh_on()) return;
    rec = *(u8 *volatile *)(area + 0x12c);
    if (!rec) return;
    shop_init(area);
    GAMED1_shop_rearm = 0;
    lsw1_crowd_start();
    *(volatile u32 *)(rec + 0x18) = (u32)lsw1_crowd_init;
    *(volatile u32 *)(rec + 0x1c) = (u32)lsw1_diner_tick;
    *(volatile u32 *)(rec + 0x24) = (u32)lsw1_diner_draw;
    *(volatile u32 *)(rec + 0x28) = (u32)lsw1_diner_hud;
    diner_rec = rec;
}

/* D2: hook 0x0010d478 (entry of the shop-exit routine), displaced `addiu sp,sp,-0x20 ; ori a0,zero,1`. */
void lsw1_shop_exit_hook(u32 *regs)
{
    (void)regs;
    if (lsw1_shop_active) lsw1_shop_leave();
}
