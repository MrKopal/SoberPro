/* Only for the disposable labwc smoke test. Use a standard XKB map because
 * sending a dynamically allocated keysym does not exercise XGrabKey. */
#define _GNU_SOURCE
#include "vk.h"
#include <sys/mman.h>
#include <unistd.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

extern void *xkb_context_new(int);
extern void *xkb_keymap_new_from_names(void *, void *, int);
extern char *xkb_keymap_get_as_string(void *, int);
static struct wl_seat *seat;
static struct zwp_virtual_keyboard_manager_v1 *mgr;

static void add(void *d, struct wl_registry *r, uint32_t id, const char *n, uint32_t ver) {
    if (!strcmp(n, "wl_seat"))
        seat = wl_registry_bind(r, id, &wl_seat_interface, 1);
    if (!strcmp(n, "zwp_virtual_keyboard_manager_v1"))
        mgr = wl_registry_bind(r, id, &zwp_virtual_keyboard_manager_v1_interface, 1);
}
static void del(void *d, struct wl_registry *r, uint32_t id) {}

int main(int argc, char **argv) {
    int code = argc < 2 ? 66 : !strcmp(argv[1], "F9") ? 67 : !strcmp(argv[1], "Escape") ? 1 : 0;
    if (!code) return 1;
    if (!getenv("SOBERPRO_NESTED_TEST") || !getenv("SOBER_HOST_WL") ||
        !getenv("LABWC_PID") || !getenv("WAYLAND_DISPLAY") || getenv("WAYLAND_SOCKET") ||
        !strcmp(getenv("SOBER_HOST_WL"), getenv("WAYLAND_DISPLAY"))) return 1;
    struct wl_display *d = wl_display_connect(NULL);
    if (!d) return 2;
    struct wl_registry *r = wl_display_get_registry(d);
    struct wl_registry_listener l = {add, del};
    wl_registry_add_listener(r, &l, NULL);
    wl_display_roundtrip(d);
    if (!mgr || !seat) return 3;
    struct zwp_virtual_keyboard_v1 *k =
        zwp_virtual_keyboard_manager_v1_create_virtual_keyboard(mgr, seat);
    char *map = xkb_keymap_get_as_string(xkb_keymap_new_from_names(xkb_context_new(0), NULL, 0), 1);
    int fd = memfd_create("test", 0);
    if (!map || fd < 0 || write(fd, map, strlen(map)+1) != strlen(map)+1) return 4;
    zwp_virtual_keyboard_v1_keymap(k, 1, fd, strlen(map)+1);
    wl_display_roundtrip(d);
    usleep(300000);
    for (int i=1; i>=0; i--) {
        struct timespec t;
        clock_gettime(CLOCK_MONOTONIC, &t);
        zwp_virtual_keyboard_v1_key(k, t.tv_sec*1000+t.tv_nsec/1000000, code, i);
        wl_display_roundtrip(d);
        usleep(70000);
    }
    return 0;
}
