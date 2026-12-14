# SoberPro 2.0 engineering notes

## Baseline and recovery

The previous PyQt6 release stored configuration in the sobercrosshair XDG directory.
The original controller combines
X11 polling, hotkeys, launch status, autosave and IPC. The editor owns the existing theme
watcher and image controls. The 1.2 launcher verifies windows and URL handoff but has no
connection-level confirmation. The installer uses a manifest and atomic per-file writes.

## Reference audit

Shallow clones in temporary storage were inspected as references only. No third-party
source or artwork was vendored. License observations apply to the inspected revisions.

| Project and revision | Evidence and design consequence |
| --- | --- |
| [Sober](https://github.com/vinegarhq/sober/tree/af9fd19) | Issue tracker with README and SVG. No public client implementation or upstream license file in this checkout. The installed Flatpak identifies the client as proprietary. |
| [RoSuite](https://github.com/0xmortuex/RoSuite/tree/0557c56) | README declares MIT, no separate LICENSE found. Manifest V3, background worker, content modules. The server browser builds instance URIs. The ping utility times a web request, which cannot measure the player's path to a particular game server. |
| [Soberix](https://github.com/JADRT22/soberix/tree/571dd21) | MIT. Reviewed activity.py, history.py, launcher.py and GUI join handling. Reducing a rejoin URI to just the place loses the target instance. |
| [Pigment](https://github.com/SpeeNotPee/Pigment/tree/2670097) | MIT. Reviewed Rust activity, sober and roblox_api modules. Place IDs in join events differ from universe IDs in metadata. SoberPro rejects malformed job IDs instead of falling back to matchmaking. |
| [game-presence](https://github.com/gnirris/game-presence/tree/776d66c) | No license grant located. game_detector.py watches recent Sober log changes and implements Discord IPC. SoberPro uses only Sober's Flatpak status and logs. |
| [Bloxstrap](https://github.com/bloxstraplabs/bloxstrap/tree/9b92a01) | MIT. ActivityWatcher.cs distinguishes joining, network connection and leaving. Windows bootstrapping and client modification are outside the Linux integration. |
| [Flathub manifest](https://github.com/flathub/org.vinegarhq.Sober/tree/24a0e0c) | No separate license file. Read command and socket declarations. Verified the installed 1.8.0 desktop launcher uses URI forwarding and exposes a config action. |
| [pypresence](https://github.com/qwertyquerty/pypresence/tree/e941a58) | MIT. Inspected IPC discovery, payloads and base client. QtNetwork already supports local sockets. |
| [wtype](https://github.com/atx/wtype) | MIT. Used protocol XML only to compile the existing private labwc test helper under a temporary directory. |

[RoPro](https://ropro.io/) describes a Chromium extension with playtime, search and
server filters. Its internal implementation was not available for this review. A local
desktop client can offer analogous public game features without account permissions.

## Integration contracts

- [Roblox deep links](https://create.roblox.com/docs/production/promotion/deeplinks)
  identify the instance with gameInstanceId. SoberPro links use
  `roblox://experiences/start?placeId=…&gameInstanceId=…`. A successful Flatpak
  command or window proves only delivery or startup. The UI waits up to 90 seconds
  for a newly observed place and job pair. It reports mismatches explicitly. Servers
  can expire or fill before connection. No automatic retries of launches.
- [Games](https://create.roblox.com/docs/cloud/reference/domains/games) and
  [thumbnails](https://create.roblox.com/docs/cloud/reference/domains/thumbnails)
  provide public data. Anonymous omni-search and place-to-universe lookups were
  verified live. Treat them as changeable web endpoints. Free-text searches return
  up to 12 results. Bare IDs try a place first. Explicit universe and place prefixes
  resolve ambiguity. Subplace links keep their original destination.
- Public server cursors are opaque. The service sorts globally by player count.
  Filters, hopping and random selection operate on the displayed page. Region, age,
  client latency and FPS have no verified user-specific source here. The implementation
  discards player tokens, ping and fps fields. No external IP lookup.
- [Flatpak](https://docs.flatpak.org/en/latest/flatpak-command-reference.html) queries
  use the exact application ID. [Sober configuration](https://vinegarhq.org/Sober/Configuration/)
  is displayed through a small allowlist. Management delegates to the native settings
  action. Restoration validates the backup, checks for running instances and saves
  a fresh private copy of the current file before an atomic replacement. No ACL or
  persistent Flatpak permission changes.
- [XWayland](https://wayland.freedesktop.org/docs/html/ch05.html) provides the X11
  window observations and SHAPE functionality used by the existing overlay. It cannot
  enumerate native Wayland clients via X11. A native Wayland-only backend would need
  compositor-specific support. SoberPro keeps Qt xcb and requests X11 per Sober launch.
- [Qt workers](https://doc.qt.io/qt-6/qrunnable.html) return data by queued signals.
  The network and local work pools are independent. Cached results expire, public
  server rows are fetched fresh, requests have 6-second socket timeouts and at most
  three attempts. A 429 pauses that host according to Retry-After or for one minute.
  PNG downloads are size-bounded and restricted to HTTPS Roblox CDN hosts.
- [Discord RPC](https://docs.discord.com/developers/topics/rpc) uses a user-owned
  socket in the runtime directory. The opt-in handshake requires a public application
  ID. No shared application credentials. Activity fields are separately selectable.
  The local RPC mock verifies framing and acknowledgements. A real Discord client may
  reject the app ID or artwork. Sober can independently publish its own status.

## Module map and storage

| Files under soberpro | Responsibility |
| --- | --- |
| __main__, launcher, x11, overlay, library, ui | Existing process controller, CLI, Flatpak, matching, moving overlay, presets and editor |
| application, widgets, visuals, theme | Window composition, navigation, artwork, charts, KDE/Qt and DMS |
| roblox, workers, discovery | HTTPS, bounded workers, game and server UI |
| sober, tracking, control_pages | Flatpak polling, current-log observations, diagnostics, backup and preferences |
| database, analytics, library_pages | Versioned SQLite, local calendar intervals, history, dashboard and favourites |
| presence, settings | Discord IPC and validated XDG preferences |

The original editor remains the same widget tree under its own page. Its signals reach
the same controller. X11 verification and the 8 ms overlay timer have no network or
SQLite dependencies. The optional shell has a startup fallback to the original editor.
SoberPro has its own desktop ID, WM_CLASS, IPC directory and XDG paths. A hidden
legacy entry and launcher preserve existing shortcuts on upgrade. The installer
checks file hashes, backs up the old files and copies v2 settings and assets
without overwriting new preferences. SQLite backup includes committed WAL data.
Source data remains available for rollback. Archive distribution uses a fixed
allowlist and reproducible metadata to exclude private files and local caches.
New optional keys have defaults. SQLite uses PRAGMA user_version, single-thread access,
short transactions, and refuses newer schemas. Unknown or inaccessible storage disables
persistence. The installer checks the interpreter for SQLite and reuses compatible environments.

Observed sessions require a running Flatpak instance, a current Sober log and a connection
marker after a valid place and job. The reader tails at most 1 MiB per poll, rejects stale
join timestamps, ignores IPs and does not persist raw log lines. Elapsed time is monotonic.
A heartbeat every ten seconds limits crash overcount. Local calendar boundaries split
sessions at midnight, Monday and month changes. Unknown experiences are grouped by
place until a universe is known. A restart during play can split a visit into two sessions.
Very short visits between polls, log rotation, blocked /proc access or changed log
formats can result in missing observations. These are local estimates, not Roblox account totals.

## Existing-instance switching investigation

The affected code treated a second `flatpak run` with file forwarding as if it were
IPC. It could even report a successful handoff while the second wrapper was still
starting. A baseline test expected this second spawn. That expectation has been
replaced with a regression against overlapping clients. The cold launch argument
builder, including X11 permissions and the single intact URI argument, is unchanged.

### Evidence on this machine

- Fedora 45, Flatpak 1.18.6, system Sober 1.8.0 stable, refresh 2026-11-22_6e519c0,
  deployed commit 1a6c532f7b03. Both desktop entries register roblox and roblox-player.
  The exported command uses `--file-forwarding org.vinegarhq.Sober -- @@u %u @@`.
  SingleMainWindow is true. DBusActivatable is absent. No Sober D-Bus service file
  was exported. [Desktop Entry Specification](https://specifications.freedesktop.org/desktop-entry/latest-single/)
  distinguishes the single-window hint from D-Bus activation.
- Inspected session bus names and matching services before and while a real Sober
  menu was running. No matching name, owner or activatable service was found.
  Introspection at /org/vinegarhq/Sober failed. Calling org.freedesktop.Application.Open
  with auto-start disabled and a public MM2 instance URI returned “Destination does
  not exist”. The original process survived and no matching game connection occurred.
  This is evidence for this build only. No private interface was probed.
- [OpenURI](https://flatpak.github.io/xdg-desktop-portal/docs/doc-org.freedesktop.portal.OpenURI.html)
  v5 on this desktop reported SchemeSupported for both schemes. Both default handlers
  resolved to sobercrosshair.desktop, which sends a launch command into our own IPC.
  Calling a generic opener here risks recursion. With isolated XDG paths and a
  recording replacement for Exec, gio open and xdg-open each started an independent
  handler process for each scheme. The test did not submit real player tickets or
  redirect the user's desktop. Portal OpenURI itself was not used for a live launch.
- Roblox documents gameInstanceId on its deep links. The roblox-player handler
  also accepts browser launches, which can carry private values. The latter is passed
  through unchanged and never generated. Neither scheme documents a guarantee that a
  running Sober process must consume the request. Roblox's [TeleportService](https://create.roblox.com/docs/projects/teleport)
  can select an instance from an experience's own code. It is not a desktop API
  for moving an arbitrary signed-in client between public servers.
- Upstream [1423](https://github.com/vinegarhq/sober/issues/1423) describes the
  second-launch failure and was closed after inactivity. [240](https://github.com/vinegarhq/sober/issues/240)
  discusses rejecting a second instance. [2404](https://github.com/vinegarhq/sober/issues/2404)
  was marked a duplicate of [1846](https://github.com/vinegarhq/sober/issues/1846).
  These are reports and proposals. [2613](https://github.com/vinegarhq/sober/issues/2613)
  demonstrates why a zero exit status alone is insufficient evidence of a join.
- [server-hop-rs](https://github.com/jakeayy/server-hop-rs/tree/c0553e5) calls a
  process-wide stop helper before joining and uses an authentication-dependent flow.
  No license grant was located. Neither mechanism was used. Soberix's launch_url
  preserves the link but starts another Flatpak command. No supported existing-client
  transport was found in the references, published Sober documentation or live interfaces.

### Selected implementation

SessionManager in launcher.py is shared by the GUI, server browser, history, desktop
handler and CLI. It serializes requests, guards callbacks with a generation and takes a
user-runtime lock across SoberPro displays. The native settings command also checks
for an existing client. The Backend protocol in switching.py separates delivery from
connection evidence. A simulated native backend tests this boundary. Only RestartBackend
is enabled in production.

1. Validate the target, prepare an immutable argument tuple, check installation and
   instance counts, then ask for consent. Opt-in automatic restart covers only exact
   in-app server selections. A plain launch with Sober already open still attaches.
2. Recheck the Flatpak instance ID, wrapper PID, sandbox PID and single normal Sober
   window after the prompt. Attach [pidfds](https://man7.org/linux/man-pages/man2/pidfd_open.2.html)
   before requesting [WM_DELETE_WINDOW](https://www.x.org/docs/ICCCM/icccm.pdf).
   The game may refuse. No signal or forced termination is used.
3. [QSocketNotifier](https://doc.qt.io/qt-6/qsocketnotifier.html) wakes the event loop
   when each process exits. Immediately check Flatpak and X11 again. If stale records
   remain, retry only while present for up to four seconds. A new instance aborts the
   request. There is no unconditional sleep. External programs launching Sober cannot
   participate in SoberPro's lock.
4. Launch once, preserving place and job. Confirm a window, then compare the observed
   place and job from the new wrapper. Cancel discards pending callbacks. It cannot
   undo a close already sent or terminate a newly launched game. Timeouts are 20 seconds
   for closing, 60 for window detection and 90 for connection. All are reported separately.
   Reported times include observation latency. Server availability can change between
   selection and connection. No automatic fallback to a different game or server.
5. The overlay process, preferences, shortcut and PNG stay loaded. The original focus
   poll hides the overlay when the old window disappears and maps it over the new
   active window. X11 SHAPE, a matching window and Linux pidfd support are required
   for automated restart. Ambiguous or native Wayland-only clients require manual closure.

## Development branch only

The F9 panel uses a separate X11 passive grab while Sober or the panel is active.
X11 and XWayland must expose the game window. During recovery the KDE service
advertised CreateSession, BindShortcuts, ListShortcuts and ConfigureShortcuts on
[GlobalShortcuts](https://flatpak.github.io/xdg-desktop-portal/docs/doc-org.freedesktop.portal.GlobalShortcuts.html).
Registration is session-based and the preferred key may be reassigned. Running
the portal in addition to a passive grab could toggle the panel twice.
No portal registration or compositor rules were installed. Clear the panel binding
and use the executable with the quick argument as a KDE custom shortcut or a
[labwc Execute binding](https://labwc.github.io/labwc-config.5.html) if grabs fail.
The small focusable panel hides on dismissal and requests focus via EWMH.

Roblox server discovery uses sortOrder, excludeFullGames and opaque cursors.
The development browser filters observed player counts locally. It reads one
page per request, caps a scan at 30 pages, reports partial results and uses the
same API cache as the overlay. Strict population filters recheck a single page
before the join. A server moving off that page may be conservatively rejected.
The user can refresh. The service cannot guarantee occupancy at connection time.

## Contacts experiment

[Roblox Connections](https://create.roblox.com/docs/cloud/reference/features/friends)
lists cookie authentication for paginated friends. Both anonymous list endpoints
returned 403 for the public Roblox profile. The public user, avatar and
[presence](https://create.roblox.com/docs/cloud/reference/domains/presence)
lookups did return data in the test. A known status need not disclose a job.
This branch offers a local directory, without importing any credentials or
claiming a friendship. A disclosed public non-full job and an unchanged presence
are required. The bounded check can reject a valid target outside the page.
No live friend join was attempted. Respect 403 and do not infer hidden data.
