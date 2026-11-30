#include "look_menu.h"

/* Slot order matches zvc_fl4_a7c.ko: slot N == index N-1.
 * Display names follow the upstream tags: code + short Chinese. */
static const char *const look_names[LOOK_COUNT] = {
    "ST 标准",         /* 1  zv1m2-st */
    "PT 人像",         /* 2  zv1m2-pt */
    "NT 中性",         /* 3  zv1m2-nt */
    "FL 胶片",         /* 4  zv1m2-fl */
    "FL2",             /* 5  sony-fl2 */
    "FL3",             /* 6  sony-fl3 */
    "IN 即刻",         /* 7  zv1m2-in */
    "SH 高调",         /* 8  zv1m2-sh */
    "ClassicChrome",   /* 9 */
    "ClassicNeg",      /* 10 */
    "NostalgicNeg",    /* 11 */
    "Astia",           /* 12 */
    "Velvia",          /* 13 */
    "ProNegHi",        /* 14 */
    "ProNegStd",       /* 15 */
    "Provia",          /* 16 */
    "GR_Positive",     /* 17 */
    "GR_Negative"      /* 18 */
};

#define HOLD_MS 2000u
#define ITEM_COUNT (LOOK_COUNT + 1)      /* 18 looks + 1 "off" entry */

const char *look_name(int index) {
    return index >= 0 && index < LOOK_COUNT ? look_names[index] : (const char *)0;
}

int look_menu_page_count(void) {
    return (ITEM_COUNT + LOOK_VISIBLE - 1) / LOOK_VISIBLE;
}

void look_menu_init(struct look_menu *m) {
    m->visible = m->page = m->sel = m->last = 0;
    m->selected = -1;
    m->touch_ready = m->touching = 0;
    m->btn = 0;
    m->last_sample = m->hold_started = 0;
    m->have_sample = m->released = m->pending = m->fired = 0;
}

unsigned look_menu_close(struct look_menu *m) {
    if (!m->visible) return 0;
    m->visible = m->touch_ready = m->touching = 0;
    m->selected = -1;
    m->btn = 0;
    return LOOK_CLOSED;
}

unsigned look_menu_hold(struct look_menu *m, unsigned now_ms, int pressed) {
    if (m->have_sample && now_ms - m->last_sample > 250u)
        m->pending = 0;               /* native screen gap: restart the hold */
    m->last_sample = now_ms;
    m->have_sample = 1;
    if (!pressed) {
        m->released = 1;
        m->pending = m->fired = 0;
        return 0;
    }
    if (!m->released || m->fired) return 0;
    if (!m->pending) {
        m->pending = 1;
        m->hold_started = now_ms;
        return 0;
    }
    if (now_ms - m->hold_started < HOLD_MS) return 0;
    m->fired = 1;
    if (m->visible) return look_menu_close(m);
    m->visible = 1;
    m->selected = -1;
    m->btn = 0;
    m->touch_ready = m->touching = 0;
    /* open on the page that holds the current look */
    int idx = m->sel > 0 ? m->sel - 1 : LOOK_COUNT;
    m->page = idx / LOOK_VISIBLE;
    return LOOK_OPENED | LOOK_REDRAW;
}

/* Top item index of the current page. */
int look_menu_top(const struct look_menu *m) {
    int max = look_menu_page_count() - 1;
    int page = m->page;
    if (page > max) page = max;
    if (page < 0) page = 0;
    return page * LOOK_VISIBLE;
}

/* Row (0..LOOK_VISIBLE-1) under a point, or -1. */
int look_menu_index_at(int top, int x, int y) {
    if (x < STRIP_X0 || x >= STRIP_X1) return -1;
    if (y < STRIP_Y0 || y >= STRIP_Y0 + LOOK_VISIBLE * STRIP_STEP) return -1;
    int row = (y - STRIP_Y0) / STRIP_STEP;
    if ((y - STRIP_Y0) % STRIP_STEP >= STRIP_CELL_H) return -1;
    int index = top + row;
    return index >= 0 && index < ITEM_COUNT ? index : -1;
}

/* Apply a linear item: 0..17 selects that look, 18 switches the look off. */
unsigned look_menu_pick(struct look_menu *m, int index) {
    if (index < 0 || index >= ITEM_COUNT) return LOOK_REDRAW;
    if (index < LOOK_COUNT) {
        m->sel = m->last = index + 1;
        return LOOK_APPLIED | LOOK_REDRAW;
    }
    m->sel = 0;
    return LOOK_APPLIED | LOOK_REDRAW;
}

unsigned look_menu_touch(struct look_menu *m, int down, int x, int y) {
    if (!m->visible) return 0;
    if (!down) {
        int btn = m->btn, row = m->selected;
        m->touch_ready = 1;
        m->touching = 0;
        m->btn = 0;
        m->selected = -1;
        if (btn == 1) {                     /* 上一页 */
            if (m->page > 0) m->page--;
            return LOOK_REDRAW;
        }
        if (btn == 2) {                     /* 下一页 */
            if (m->page + 1 < look_menu_page_count()) m->page++;
            return LOOK_REDRAW;
        }
        if (btn == 3) return look_menu_close(m);   /* 离开 */
        if (row < 0) return LOOK_REDRAW;
        return look_menu_pick(m, look_menu_top(m) + row);
    }
    if (!m->touch_ready) return 0;
    m->touching = 1;
    /* three full-width bands: any x lands, only y decides */
    if (y >= BTN_EXIT_Y0 - 2) m->btn = 3;
    else if (y >= BTN_NEXT_Y0 - 2) m->btn = 2;
    else if (y >= BTN_PREV_Y0 - 2) m->btn = 1;
    else {
        int index = look_menu_index_at(look_menu_top(m), x, y);
        m->selected = index < 0 ? -1 : index - look_menu_top(m);
    }
    return LOOK_REDRAW;
}
