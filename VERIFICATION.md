# SoberPro 2.1 verification

Tested on Fedora 45 with Python 3.15.2, PyQt 6.11.0, Qt 6.11.2, Flatpak 1.18.6
and Sober 1.8.0. Tests used temporary homes and private displays except for the
approved Sober runtime checks and desktop upgrade. The live installation was upgraded
from 1.2 through 2.0.0 to 2.1.0. All original settings and database rows matched the migrated copies.
The installed files matched all 35 manifest digests. Both desktop entries validated.
Launching from the new desktop entry opened one window, registered F8 and accepted
commands from both launchers. The toggle was restored. Simulated hotkey delivery was
tested only on the private labwc display.

## Results

- All 88 SoberPro and legacy tests passed on an isolated KWin/XWayland display.
  Includes storage, migrations, theme switching, mock APIs, rate limits, offline
  UI, the actual Join button to the subprocess boundary, cancellation, stale
  callbacks, repeated requests, server hopping, rejoin, wrong servers, frozen
  clients, spawn failure, PID monitoring and a local Discord RPC peer.
- Filter tests cover exact counts, zero, closed ranges, min/max, occupancy,
  dynamic capacities, shared preferences, cancellation, stale callbacks, retries,
  page boundaries, empty pages, cursor loops, deduplication and changed populations.
  Quick panel tests exercise navigation, filter retention after switching, double
  clicks, dismissal during preflight, theme changes and preset selection. Geometry
  tests use synthetic monitor layouts with different origins and scaling.
- Two public test profiles returned real names, avatars and status fields.
  The list endpoints returned HTTP 403. Contact search, privacy, missing presence,
  ranking and exact join checks used fixtures. No signed-in friend join was tested.
  During a public MM2 scan 109 of 150 unique rows had exactly two players. The
  fourth page returned HTTP 429. The release auto-loads two pages per batch.
- The initial 1.2 baseline passed 26 tests in the same display environment. The
  sandbox alone cannot connect to the host X display or bind Discord test sockets.
  During development a combined test exposed a Qt animation callback during
  teardown. Removing that callback and stopping animation on shutdown resolved
  the reproduced fault in repeated runs.
- Clean isolated wheel installation succeeded. Reinstalled 1.2 from the snapshot,
  upgraded in a disposable home, verified the archive included settings, launched
  the installed app, toggled through the old command, checked the new command and
  SQLite, uninstalled, checked retained assets and reinstalled 1.2. Desktop file
  validation and ShellCheck ran on the generated desktop entry and wrappers.
- Headless labwc 0.20.2 and wlroots 0.20.2 passed 71 checks. A simulated Sober
  XWayland client received all 25 windowed and 25 fullscreen clicks. Checked
  pointer alignment, focus changes, compositor pixels, SHAPE, F8 after reconnect,
  repeated process lifecycles, 61 mode switches and GUI IPC. During 30 seconds
  of pointer movement the application used about 3.3% of one CPU with 132512 KiB
  RSS at both samples. This is a short test, not a physical gaming benchmark.
  The private session logged portal startup and keymap warnings.
  F9 opened the gameplay panel from the hidden application over windowed and
  fullscreen XWayland clients. F9 and Escape dismissed it, restored game focus
  and brought back the follower. The client received 12 distinct pointer clicks
  across the four before/after probes. Counting raw Qt press callbacks was
  unreliable, including before opening the panel. The test verifies distinct
  native press timestamps and all button releases.
- Two theme tests initially missed asynchronous palette changes under load with
  a fixed 400 ms wait. They now await the expected color for up to 2.5 seconds.
  This changes only the test timing. The production theme watcher is unchanged.
- The 2.0 upgrade test exercised database preservation and a pre-existing F9
  crosshair shortcut. The archive installer checks the exact payload digest.
  Four Bats cases cover help, interpreter and flag errors, spaces and modified
  archives. ShellCheck covers the launchers and both installation scripts.
- Anonymous Roblox requests returned 12 search results and icon entries, a valid
  PNG, two ascending 50-server pages and a descending 50-server page. The offscreen
  UI showed 12 games and 50 public servers. A repeat produced HTTP 429, surfaced
  the limit in the UI and succeeded after cooldown. Availability can vary.
- Checked the local Sober log format against 13 observed connection transitions.
  No historical user sessions were imported. The provider configuration reader
  recognized documented flags in the installed JSON file with warning comments.
  Backup and restoration tests used disposable files only.

## Live switching check

With explicit account-visible test consent, the installed session manager launched two
different public Murder Mystery 2 jobs at place 142823291. The first launch
started from zero Sober instances. Before switching, the harness verified the
original wrapper and approved the normal restart. It compared each target against
the game log only after the network connection marker and with the expected wrapper.
Each join had a single matching Flatpak instance. The final normal close targeted
only the test process and the final Flatpak query returned zero instances.

| Operation | Close | Window startup | Connection after window | Result |
| --- | ---: | ---: | ---: | --- |
| Cold launch | n/a | 4.20 s | 2.04 s | Exact place and job confirmed |
| Switch | 0.45 s | 3.68 s | 1.54 s | Exact new place and job confirmed |

These are single observations. The live test instantiated the installed 2.1
Qt widgets and session manager with history disabled in a temporary library.
It invoked the Quick Overlay action with the first Sober window active, verified
the F9 binding, opened Server Hop, selected exact count 2 and clicked Join.
The two pages contained 73 eligible results among 100 unique jobs, with capacity
12. The selected job still had two players on its fresh public page before close.
No claim is made about population after connecting. The harness approved consent
only for the owned test instance. The overlay reopened on the new game with the
exact filter intact. No keyboard events were sent into the live game. Key delivery
was exercised in the isolated labwc test. See [the investigation](RESEARCH.md).

## Reproduction

Run from the project root using an interpreter with PyQt6, QtTest and python-xlib.
The install checks require a usable X display with SHAPE and a private runtime
directory. The optional public check does not launch Sober.

```sh
python3 -B -m unittest -v tests.test_core tests.test_theme tests.test_install tests.test_services tests.test_application tests.test_migration tests.test_switching tests.test_quick tests.test_servers tests.test_friends
shellcheck install.sh packaging/install-archive.sh.in
bats tests/install.bats
python3 -B -m tests.live_roblox
```

The nested labwc test requires XWayland, wlrctl, grim, wtype, wlr-randr,
the Qt Wayland plugin and a test-only F8 helper. Set XML to the local path of
[virtual-keyboard-unstable-v1.xml](https://github.com/atx/wtype/blob/master/protocol/virtual-keyboard-unstable-v1.xml).
Compile with Wayland client and xkbcommon development packages installed.
Only run the helper through the private test compositor.

```sh
work=$(mktemp -d)
wayland-scanner client-header "$XML" "$work/vk.h"
wayland-scanner private-code "$XML" "$work/vk.c"
cc -I"$work" tests/f8.c "$work/vk.c" -lwayland-client -lxkbcommon -o "$work/f8"
TEST_F8="$work/f8" python3 -B tests/run_nested.py --headless --stress 30
```

## Remaining limits

Physical Void glibc/runit, a native Xorg session, mixed-DPI displays, a live DMS
desktop, real Discord artwork and a full Sheriff gameplay session were not tested.
No claim of server geography, measured client latency or server FPS is made.
An independent third-party process can still start Sober outside the application lock.
Automatic restart requires a single verified X11 window. Use manual closure for
a native Wayland-only client. A process that ignores close is left alone.
