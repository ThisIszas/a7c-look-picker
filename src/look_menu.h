#ifndef A7C_LOOK_MENU_H
#define A7C_LOOK_MENU_H

/* Pure control/state logic for the on-camera look picker. No camera symbols. */

#define LOOK_COUNT 18
#define LOOK_VISIBLE 7          /* rows per page in the left strip */
#define STRIP_X0 0
#define STRIP_X1 152
#define STRIP_Y0 8
#define STRIP_STEP 42
#define STRIP_CELL_H 38

/* Buttons under the strip, full width so no x-axis aiming is needed:
 * 上一页 / 下一页 stacked, then the exit key filling the bottom-left corner. */
#define BTN_PREV_X0 4
#define BTN_PREV_X1 148
#define BTN_PREV_Y0 302
#define BTN_PREV_Y1 344
#define BTN_NEXT_X0 4
#define BTN_NEXT_X1 148
#define BTN_NEXT_Y0 348
#define BTN_NEXT_Y1 390
#define BTN_EXIT_X0 4
#define BTN_EXIT_X1 148
#define BTN_EXIT_Y0 396
#define BTN_EXIT_Y1 474

struct look_menu {
    int visible, page;
    int sel;                      /* 0 = look off, 1..18 = kernel slot */
    int last;                     /* last non-zero sel, for the toggle */
    int selected;                 /* row highlighted under the finger, -1 none */
    int touch_ready, touching;
    int btn;                      /* 0 none, 1 prev, 2 next, 3 exit */
    unsigned last_sample, hold_started;
    int have_sample, released, pending, fired;
};

enum look_change {
    LOOK_REDRAW = 1,
    LOOK_OPENED = 2,
    LOOK_CLOSED = 4,
    LOOK_APPLIED = 8
};

void look_menu_init(struct look_menu *m);
const char *look_name(int index);      /* index 0..17 -> display name */
unsigned look_menu_hold(struct look_menu *m, unsigned now_ms, int pressed);
int look_menu_top(const struct look_menu *m);
int look_menu_page_count(void);
int look_menu_index_at(int top, int x, int y);
unsigned look_menu_pick(struct look_menu *m, int index);
unsigned look_menu_touch(struct look_menu *m, int down, int x, int y);
unsigned look_menu_close(struct look_menu *m);

#endif
