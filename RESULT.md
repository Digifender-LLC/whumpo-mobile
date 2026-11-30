# Whumpo Expo v11 — 1.5.0

v11 keeps the OLED Whumpo design and adds coordinated keyboard compaction, the restored rear-card globe, and the Settings Help button. The sidebar’s 100 dp bottom fade is unchanged. The immutable v10 reference is `v10-snapshot/`; its 1785 files are checked against `artifacts/v10-snapshot-sha256.json`.

**Every current delivered screenshot is from the rebuilt native Whumpo development client, never Expo Go.** Android uses the installed APK in `artifacts/android/app-debug.apk`; iOS uses the simulator app in `artifacts/ios/Whumpo-simulator-debug.app.zip`. These development clients load this project’s JavaScript from local Metro 8619. They are not standalone release distributions, and the simulator app is not an iPhone device build.

## Notes A–D

| Request | Result and evidence |
|---|---|
| A1 Rear layer tucks behind main card | Implemented: upward translation, fading and reveal-height collapse. `K-01`, `K-02` and both motion contact-sheet pairs. |
| A2 Today title / organization choreography | Implemented: the same tappable 48 dp chip moves into the title slot; menu/review controls stay fixed. Native alignment checks and `K-01`. |
| A3 Greeting fades and collapses | Implemented; its natural measurement is independent of the collapsing wrapper. Restored after dismissal, including enlarged text. |
| A4 Card remains above composer | Implemented: UI-thread viewport/IME measurements bound the card; the status and review action stay outside the scrollable body. The body has a soft 12 dp continuation fade. Default resting card minimum 240 dp is retained. Native bounds/pixel measurements below. |
| A5 Tabs animate out and return | Implemented: wrapper fades, slides and collapses; 48 dp child targets stay mounted. Hidden controls leave the accessibility tree. |
| A Reverse / interruption / reduction | Native keyboard progress drives one continuous mapping. Android interruption/restoration is exercised. Reduced motion uses 120 ms opacity crossfades with no additional translations/scales. Accessibility hiding remains until the closed endpoint is restored. |
| A Partner / support / history search | Partner collapses its large introduction and scrolls to the latest draft. Support uses a pushed native screen and the shared keyboard-aware composer. History search follows the IME viewport; its original bottom fade is untouched. Interactive iOS / on-drag Android dismissal is configured. `K-03`, `K-04`, native flow. |
| B Rear globe | Restored Lucide Globe in Website’s hue, 32 dp glyph / 44 dp column, aligned with the front title column. The reveal starts at 68 dp and grows with text. `K-05`, `K-08`. |
| C Settings Help | Restored 48 dp CircleHelp header control labeled Help. Removed the duplicate Settings Help row; About remains. More’s Help row is retained. `K-06` and native navigation checks. |
| D1 Send feedback / Return | 40 dp circular face, stable 48 dp target, .94 press scale 100 ms / release 80 ms, light haptic when reduction is off, native disabled semantics. Single-line Return saves a local draft; multiline Return inserts a line. **Partial:** hardware Shift+Enter on an otherwise single-line field is not implemented; see gaps. |
| D2 Draft / approval feedback | Local draft bubbles enter briefly, scroll into view, and explicitly say Draft · not sent. Draft and approval announcements are implemented; approval feedback stays neutral. iOS and the Android continuation verify draft/approval outcomes; the full Android UIAutomator run has the blocker below. |
| D3 Header restraint | Today has one organization chip. Reviews, Activity and Website retain simple back/title headers. |
| D4 Predictive back | Existing Android predictive-back configuration is enabled; pushed screens use native default stack animations. Sidebar platform-back dismissal is verified. Full physical-device predictive-gesture behavior is not claimed. |
| D5 Loading skeletons | Static, accessible skeletons for Reviews and Activity, without shimmer or loops. `L2-30`, `L2-36`; error/retry states retained. |
| D6 Placeholder / disabled contrast | Verified: placeholder 6.62:1 on `#2A2A2A`; 6.09:1 on the actual `#303030` composer. Disabled arrow 6.09:1. Existing secondary-text token already meets the requirement. |
| D7 Badge clipping /9+ | Visual numeral caps at 9+, exact count remains accessible. 42-count component test and native 200%/214% chrome checks; the synthetic native workspace contains two approvals. |
| D8 Floating-control insets | Today, Partner and More reserve floating-control heights and safe areas; keyboard scenes also reserve native IME height. Long content scrolls. |
| D9 Compact endpoint hook | A noninteractive `compact-mode-*` testID reports the settled shared-value endpoint. Native flow checks hidden/restored content, chip alignment, card/action bounds and restoration of the resting card height. |

## Native measurements and contrast

Measurements below are from the final native PNGs (`artifacts/v11-keyboard-raster.json`). Pixel edges include antialiasing; native accessibility bounds independently measure the Android card/composer gap at 15.62 dp and the send target at 48 × 48 dp.

| Measured item | Android | iOS | Target |
|---|---:|---:|---:|
| Card → composer, keyboard open | 16.76 dp | 16.67 pt | 16 |
| Card → composer, enlarged text + keyboard | 16.76 dp | 16.67 pt | 16 |
| Gold send face, raster diameter | 39.62 × 39.62 dp | 39.67 × 40.00 pt | 40 × 40 |
| Gold send face, fitted radius | 19.81 dp | 19.92 pt | 20 |
| Send face right / bottom inset | 7.62 / 7.62 dp | 8.00 / 8.00 pt | 8 / 8 |
| More tile interior height | 150.86 dp | 151.33 pt | 152 outer bounds |
| More tile left edge | 24.38 dp | 24.33 pt | 24 |
| Canvas / tile surface | #000000 / #303030 | #000000 / #303030 | Exact tokens |

The Android closed card measures 240 dp high before and after keyboard dismissal. The longer one-approval iOS state grows to 247 pt; its body viewport measures 134.67 pt against 133.67 pt of intrinsic content (`v11-ios-resting-guarded.log`). The compact organization chip retains its 48 dp target and aligns with the fixed header buttons. At enlarged text, the body can scroll while the status/action footer stays visible; `K-07` shows this deliberate continuation fade, and `K-08` exposes the enlarged rear-card text and globe.

The complete source-driven color/hue table is `artifacts/contrast-table.md`. Gold remains action/selection only. Pending states are labeled, informational/approved/draft states are neutral, and green is restricted to labeled sample checks.

| Pair | Ratio |
|---|---:|
| White / OLED black |21.00:1|
| Secondary text / Surface `#303030` |6.09:1|
| Placeholder / `#2A2A2A` |6.62:1|
| Disabled arrow / composer Surface |6.09:1|
| Black / action gold |11.81:1|
| Selected rim / black |4.43:1|
| Selected rim / selected fill |3.03:1|

## Visual passes and corrections

1. Reviewed native main/depth sheets and default/large typography. Restored globe/Help and corrected greeting-height feedback, which could leave the greeting collapsed after keyboard dismissal. Long centered headers now fit their reserved slot.
2. Reviewed actual transition frames rather than endpoints alone. Replaced delayed layout estimates with native IME progress/height and UI-thread viewport bounds. The navigator itself stays full size; resizing it caused an iOS animation-idle stall. The support dialog field was behind Android’s IME, so support drafting moved into the existing native screen stack.
3. Reviewed both platforms’ menus, typing, approval outcomes and enlarged text. Excluded generated images/build/test output from Metro so capturing evidence cannot trigger Fast Refresh. Native multiline testing exposed repeated/stale measurement notifications; callbacks now guard before dispatching state and reject stale text layouts. Conversation scroll state is scoped by organization. Android keyboard dismissal clears focus while retaining the draft.
4. A final iOS resting-state assertion exposed a 6 pt shortfall after one approval: intrinsic text measurements made while compact could be ignored. Intrinsic body/footer measurements are now reconciled when compact mode ends. Duplicate integer-height callbacks are rejected before writing shared values; an intermediate continuous-update attempt produced Android accessibility-idle failures despite static pixels, and was rejected. The one-approval iOS native test asserts that the full body fits. The original full Android idle-state blocker is discussed in the issue #73 section below; its cause remains unidentified.
5. Final review uses the current native main/L2/K frames and six actual video frames per direction. Card height restores, the rear globe shares the front icon/title columns, the action row clears the composer, and controls retain one Lucide family. The original sidebar fade remains unchanged. Historical rejected attempts remain in logs and iteration directories; they are not counted as passing tests.

Final canonical frames and overview sheets: `compare/v11-final/android/` and `compare/v11-final/ios/`. Before/after files use **v10 left / v11 right**. Base filenames are Android; `-ios` files are iOS. Motion contact-sheet timestamps include resting endpoints and interactive dragging; they are not animation-duration or release-performance benchmarks.

## Verification

- Jest: **42 tests / 7 suites pass**, including keyboard state mapping, reduced motion, Settings Help, rear Globe, line-measurement guards and badge capping. `artifacts/v11-jest.log`.
- ESLint and TypeScript pass. Expo Doctor: **20/20 checks pass**. Corresponding `artifacts/v11-lint.log`, `v11-typecheck.log`, `v11-expo-doctor.log`.
- Android native keyboard checks pass at default and 200%: hidden/restored title, greeting, rear layer and tabs; chip alignment; action/composer bounds; exact resting card-height restoration. `artifacts/v11-keyboard-android.json`.
- iOS native XCTest runs pass for the keyboard/support flow, multiline typing through two approvals, enlarged keyboard layout, and motion/Return behavior: five passing tests, zero failures across the five final result bundles (including the resting-card regression). The final summaries are `v11-ios-core-wrap-summary.json`, `v11-ios-polish-wrap-summary.json`, `v11-ios-large-wrap-summary.json`, `v11-ios-motion-wrap-summary.json` and `v11-ios-resting-guarded-summary.json` under `artifacts/`.
- The already loaded native Android session navigates and creates a local draft with Metro stopped (`artifacts/loaded-offline.json`, `artifacts/v11-loaded-offline.log`); this is not standalone cold-start proof.
- Native raster geometry and contrast checks pass. Source-dependent Android blur and reduced-motion icon checks pass; these are diagnostics, not frame-rate benchmarks.

- Final full Android UIAutomator flow: the earlier idle blocker at the one-approval Today state was not reproduced and its cause is unidentified; a later full run passed 133 checks (see the issue #73 section). The explicit continuation passes **60 checks**, covering the remaining approval/resolved/reset/pin/account/settings/support/privacy/large-text paths (`artifacts/v11-flow-continuation.json`). This is not a full-run pass.
- Five final iOS result summaries report zero failures. Android and iOS retain actual native open/close videos and six-frame contact sheets; Android interruption returns to the closed endpoint.
- The final set contains **140 native frames** (68 Android, 72 iOS), including all requested main/L2/K views. Native binary/frame/source provenance and immutable-snapshot checks are recorded in `artifacts/v11-native-provenance.json`. Its verification metadata preserves the failed full Android status.

The reference Android viewport is 1080×2340 / density 420 (411.43 dp); iOS is iPhone 16 Pro, 402×874 pt at 3×. Android enlarged text uses `font_scale 2.0`; iOS’s retained `200pct` filenames use Dynamic Type accessibility-large, approximately 214%.

`artifacts/v11-native-provenance.json` binds delivered frames and final source hashes to the installed native APK/iOS executables. `artifacts/v11-sidebar-fade-preserved.json` verifies the unchanged fade invocation. The native blur diagnostic changes the underlying source screen while keeping history foreground/dim/fade constant; platform kernels still differ visually.

## Android full-flow verification (issue #73)

**Two separate findings; do not conflate them.**

1. *Cold-boot startup blocker (reproduced, device/runtime).* On a freshly booted private emulator the full `scripts/verify_flow.py` run stopped in `device.py` `launch()` with `Native Whumpo app did not become ready`, before any approval. `dumpsys window` showed `mCurrentFocus=Window{... Application Not Responding: com.android.systemui}` over the dev launcher (`artifacts/v11-systemui-anr.txt` captures the focused dialog; the quoted `am_anr` event is not in that file). The modal System UI dialog held window focus. This explains the startup failure only.
2. *Post-first-approval “could not get idle state” (NOT reproduced).* The reported error at the Today transition after the first approval was not observed in any run in this work. Three full-flow runs reached and passed that transition (`Review 1 decision`, `Reviews, 1 approval` → Today with one decision left) with no `artifacts/v11-uiautomator-idle-failure.txt` ever written. No causal link between the startup ANR and the post-approval error is claimed or demonstrated; the cause of the original post-approval report is therefore **undetermined** (app, harness and runtime were not separable from the evidence available). Earlier gfxinfo idle observations are not offered as proof.

**Harness changes (`scripts/device.py`).**
- `fresh_tree(remote)` clears the remote XML, requires an explicit `dumped to:` confirmation and raises `UiAutomatorIdleError` on `could not get idle state` *before* reading XML. `nodes()` uses it, so stale XML can never be returned.
- `settle_system_ui()` (run at the start of `launch()`) handles only the System UI ANR: it dumps to a unique cleared path through `fresh_tree`, refuses a tree containing `com.whumpo.expomock` nodes or lacking the “System UI” text and `android:id/aerr_wait`, and re-reads focus immediately before tapping Wait. An app ANR, an unverifiable dialog, a failed/idle dump, or a focus change between dump and tap is never tapped and fails (if the dialog merely cleared by itself it re-evaluates). A mocked-adb check covered: idle dump, no-confirmation dump, focus swapped to the app after the dump, app ANR, app-owned tree (all zero taps), and the valid path (one tap on Wait).
- New in this diff: `check()`/`click()` poll fresh trees until a 30 s deadline (replacing single-read assertions that raced asynchronous transitions); the idle error is never retried, raw output saved to `artifacts/v11-uiautomator-idle-failure.txt`. No arbitrary sleeps/retries or continuation script.

**Result on the earlier tested script revision (Q-84 qualification: the repaired scripts have no device run).** `.venv/bin/python scripts/verify_flow.py` (private adb 5619, Metro 8619, emulator 5621) exited **0**; `artifacts/v11-flow-rerun3.log` records the tested hashes below and ends `PASS 133 checks` / `exit=0`. Separately, the retained `artifacts/flow-verification.json` (same timestamp as rerun 3) reports `passed: true`, 133 checks. Hashes of that tested revision: `device.py` sha256 `ba47476b…` (full `ba47476b33ee9465cf9b0aa4771acb2939cb21e8766445c75e4bd12619230d84`), `verify_flow.py` sha256 `a1484b4f…` (full `a1484b4fd5727ae32c905817046d84da5b6d44ecfc46b49f072372e48cb51d74`). An immediately preceding run failed earlier, at the P-01 send-button raster measurement (`artifacts/v11-flow-rerun1-send-raster.log`): the emulator still had a soft keyboard up from an earlier aborted session and the clipped composer produced no gold-send match. It was not an idle-state error and the next run from the same revision passed; that leftover-IME sensitivity was not investigated further. `artifacts/v11-flow-final.log`, `v11-flow-delivered.log` and `v11-flow-rerun.log` (10:53, an earlier pass before the last `device.py` edit at 11:18:59) are earlier-revision evidence only; `v11-flow-rerun3.log` (same timestamp as `flow-verification.json`) records those hashes, not the later repaired `device.py`/`verify_flow.py` (the ANR Wait tap is now single-attempt, never replayed, and focus-guarded on the device), which have not been run on a device; the raw evidence stays outside the PR.

**Reproduction attempt on the original harness (this revision's review round).** On a freshly booted private emulator, the unmodified `f5d793f` scripts (`git archive` copy, same installed APK, Metro 8619) were run through the full `verify_flow.py` path three times (`artifacts/repro/orig-flow.log`, `orig-flow-2.log`, `orig-flow-3.log`). None produced `could not get idle state`; each failed earlier on a single-read `check()` taken immediately after an asynchronous transition (`Missing More` after hardware Return, twice; `Unexpected Weekly approvals` after closing history once). Those are harness races fixed by the polling `check()`/`settled()` in this diff, not the reported idle failure. The corrected revision then passed again (`artifacts/v11-flow-rerun3.log`: `PASS 133 checks`, `exit=0`; `artifacts/flow-verification.json` `passed: true`) with no System UI ANR on that boot. The reported post-approval idle error therefore remains **unreproduced** on this host/emulator; no app, harness or runtime cause is claimed for it. The owner accepted this gap (Ask Q-84).

**Execution-time rerun (this visit).** `artifacts/v11-flow-rerun3.log` records the script hashes before execution (`device.py` ba47476b…, `verify_flow.py` a1484b4f…, identical to the final hashes above), then the full `verify_flow.py` run on the existing private emulator with Metro 8619: `PASS 133 checks`, `exit=0`, zero `idle state` lines, no `v11-uiautomator-idle-failure.txt`, and `artifacts/flow-verification.json` `passed: true`. This is a fourth full-path run (three on the corrected harness) that passes the first-approval Today transition; the original idle error was still not observed, so its root cause remains undetermined. Metro was stopped afterward; the emulator was left as found.

**Owner decision (Ask Q-84, answered).** The owner accepted the harness hardening (fail-fast `UiAutomatorIdleError`, fresh-tree polling checks, System UI ANR handling) together with the passing full Android flow. The issue's requirement to establish a root cause is superseded for this run. The original post-approval `could not get idle state` failure remains unreproduced and its cause undetermined (app, harness and runtime not separable). This is an accepted known gap, not a resolved claim. Raw run logs and JSON are kept outside the repository and are not part of the PR.

Limits: the post-approval idle error remains unexplained. If it recurs the harness fails fast and preserves the raw output. Manual TalkBack behavior was not checked.

## Dependencies, build and limitations

Added only **react-native-keyboard-controller 1.22.7**, matched with `npx expo install` for SDK 58. MIT notice: `assets/licenses/keyboard-controller-MIT.txt`. Its installed package footprint was 6780 KiB; no toolchain/SDK/JDK/global package was added or changed. Details are in `DEPENDENCIES.md`.

Android APK grows by 1,683,421 bytes relative to v10; the iOS app zip grows by 395,859 bytes. These are debug/development artifacts, not signed store distributions.

Hardware Shift+Enter is the remaining optional polish gap: RN 0.88’s portable TextInput key event does not expose modifier flags. A dedicated platform adapter was not added. Single-line Return, multiline editing/scrolling, and the accessible Insert a new line action are provided. Nothing sends or publishes externally.

All workspace content and evidence are synthetic. Approvals, drafts and most preferences are session-local; organization/pinned-navigation choices persist locally. Support drafting does not contact support. Attachment choices create sample tokens. Physical-device haptics, manual TalkBack/VoiceOver exploration, other phone geometries and iOS mid-opening gesture interruption were not exhaustively tested. Android’s system keyboard color remains OS-controlled. Native curve tracking takes precedence over nominal 240/180 ms timing tokens, including user-controlled interactive dismissal.

## Commands and environment

Representative commands actually used (full outcomes in `artifacts/v11-*.log`):

```sh
df -h /System/Volumes/Data
npm ci
npx expo install react-native-keyboard-controller
source scripts/native-env.sh
npx expo prebuild --no-install
pod install --project-directory=ios
emulator -avd whumpo-client-api36-arm64-local-20261111 -port 5620 -read-only -no-snapshot -no-window -no-audio -no-boot-anim
adb -P 5619 connect localhost:5621
adb -P 5619 -s localhost:5621 shell wm size 1080x2340
adb -P 5619 -s localhost:5621 shell wm density 420
npx expo run:android --device emulator-5620 --no-bundler
adb -P 5619 -s localhost:5621 install -r -t artifacts/android/app-debug.apk
RCT_METRO_PORT=8619 npx expo run:ios --scheme Whumpo --device "$WHUMPO_SIM_UDID" --no-bundler --no-install --output .native-build/ios-debug
npx expo start --dev-client --port 8619 --localhost
npm run lint
npm run typecheck
npm test
npx expo-doctor
.venv/bin/python scripts/capture_android_fast.py PASS
.venv/bin/python scripts/capture_ios.py PASS
.venv/bin/python scripts/verify_flow.py
.venv/bin/python scripts/verify_keyboard_android.py
.venv/bin/python scripts/verify_keyboard_raster.py
.venv/bin/python scripts/keyboard_contacts.py PLATFORM VIDEO
.venv/bin/python scripts/verify_snapshots.py
```

The Android Gradle assembly succeeded; Expo CLI’s post-build install lost the private emulator alias. Explicit reconnect/install of the produced APK succeeded. iOS compiled successfully with 0 errors and 2 build-phase warnings. SDK 58’s no-bundler CLI prints its default 8081 URL; no server was opened there. Native launch helpers connect only to Metro 8619. Android frames use the required emulator-console screenshot helper; only its 30 px physical letterbox is removed. Comparisons/crops do not repaint app content.

## Cleanup and restoration

Cleanup **passed** (`artifacts/v11-cleanup.json`, `artifacts/v11-cleanup.log`). Metro 8619, private adb 5619 and the owned emulator’s 5620/5621 ports are closed. The disposable iOS simulator is shut down/deleted. wm size/density overrides are reset; the read-only AVD reports physical 1080×2400 / density 420. Its saved font scale 2.0, animator setting null and transition scale 1.0 were restored and verified before shutdown.

Removed this project’s node_modules, .expo, .venv, .native-cache, .native-build, Android build/Gradle/C++ outputs, iOS Pods/build products and exact project-owned DerivedData. Native XCTest bundles were removed after exporting screenshots, logs and result summaries. Installed toolchains and protected/shared repositories/caches remain. Cleanup observed **153 GiB free** on the Data volume; The post-staging free-space reading is retained in the same cleanup report; local Git objects are preserved as requested.

Cold takeover starts at `HANDOFF.md`. All retained v6–v10 snapshots remain byte-identical; v2–v5 Compose references remain in the protected external project. The handoff lists storage/deletion tradeoffs, every script, decisions/rejected options, source/token/navigation maps, known gaps and a first-30-minutes checklist. The local `main` baseline contains the current source and evidence with no remote or push. Run `git log -1 --oneline` and `git status --short` to inspect it.

Restore dependencies and the local development server with:

```sh
npm ci
npx expo start --dev-client --port 8619 --localhost
```

For native rebuilding, source `scripts/native-env.sh`, regenerate with `npx expo prebuild --no-install`, install Pods, and use the commands above with a newly created disposable simulator. The saved simulator UUID is provenance only after cleanup.

**Post-review hardening (not re-run on a device).** After the retained full run, review found two harness defects, both fixed without changing the flow: System UI ANR handling now sends the Wait tap as one device-side shell command that re-checks the exact verified focus line (window token included) immediately before `input tap`, so the host ADB reconnect cannot open a gap; if focus changed, nothing is sent (exit 87) and the handler re-evaluates from a fresh dump (regression check: `python3 scripts/test_device_guard.py`, which runs the real guard command against fake `dumpsys`/`input` and confirms zero input after focus loss, one tap otherwise, and no replay on tap error; a millisecond on-device window between the guard and the tap remains, since `input tap` cannot be window-scoped). It also compares the full focus line (including the window token) before and after the dump and discards the XML and re-evaluates if it changed, and requires an exact System UI window title; `verify_flow.py` creates `artifacts/` before any device command and uses it for the failure and result writes (the idle-failure diagnostic write is best-effort so it cannot replace the typed idle error). The scripts therefore differ from the hashes recorded for `v11-flow-rerun3.log` (the `v11-flow-rerun3.log` hashes are those of commit `8ddc683`; `7f6428de…` was only an intermediate `device.py` revision during review and is not the current file, whose hash changes with every hardening round, so no current hash is recorded here — compute it with `shasum -a 256 scripts/device.py`). By owner decision (Q-84) the full flow was not re-run on the shared device; the 133-check pass applies to the earlier script revision only. A further review round made the guard require `dumpsys window` to exit successfully (exit 88, nothing tapped) before matching focus, and made `settle_system_ui()` send Wait once per ANR window: after one injection it only polls while that same focus line persists and fails at the deadline. The tap is focus-guarded, not window-scoped: Android still receives a global coordinate tap. `scripts/test_device_guard.py` covers the failing-`dumpsys` case and the one-injection case through `settle_system_ui()`.

**Further post-review hardening (not re-run on a device).** The ANR handler now keeps a set of System UI ANR windows that already received a successful Wait tap, so focus moving A→B→A never re-taps A; a `dumpsys window` output containing the AOSP `DUMP TIMEOUT` marker is rejected (exit 88 in the guarded tap, `RuntimeError` in `focus_line()`) even when it exits 0 and shows the expected focus line. `scripts/verify_flow_continuation.py` now splits `verify_flow.py` at the current report/reset markers (it previously looked for a stale expression and would have run `pm clear` and deleted `flow-verification.json`), has a `main()` entry point, and writes only `artifacts/v11-flow-continuation.json`. All covered device-free by `python3 scripts/test_device_guard.py`.

**Focus and continuation hardening (not re-run on a device).** The Wait-tap guard and `focus_line()` now take `mCurrentFocus` only from the default display (`Display: mDisplayId=0`) section of `dumpsys window`, identically on the host and in the single device-side shell command; a missing section, no focus record, or two different records on that display is rejected (exit 88 / `RuntimeError`, zero taps), and a dialog focused only on another display never authorizes a tap. `verify_flow_continuation.py` replaced its `assert`s with unconditional `SplitError` checks (each marker must occur exactly once and in order, so `python -O` cannot disable them), and deletes any earlier `artifacts/v11-flow-continuation.json` before any screenshot or device action so a failed rerun cannot leave a stale pass; `flow-verification.json` is untouched. Covered device-free by `python3 scripts/test_device_guard.py` (also under `python3 -O`). Q-84 still applies: no Android rerun; the original post-approval idle failure remains unreproduced and its cause undetermined.

**Null-focus ANR repair and private-emulator qualification (issue #73, Q-83/Q-84/Q-85).** The demonstrated race was ANR → Wait tap → `mCurrentFocus=null` → the same ANR window returning: `settle_system_ui()` treated any non-ANR focus line, including `null`, as recovery. After a Wait tap it now keeps polling until a concrete non-ANR `mCurrentFocus=Window{…}` holds focus (`concrete_focus()`), still bounded by the single monotonic deadline, and a window that already received a Wait tap is never tapped again (A→null→A, A→B→A). Fail-fast `UiAutomatorIdleError`, fresh-tree/state polling and the existing ANR guards are unchanged. Covered device-free by `.venv/bin/python scripts/test_device_guard.py` (ANR→null→same ANR: one tap, fails at the deadline; null alone never claims recovery; null then a concrete window recovers without a second tap).

*Private endpoints.* `scripts/device.py` keeps the all-default 5619/5620/5621/8619 mode and accepts `WHUMPO_ADB_PORT`, `WHUMPO_EMULATOR_CONSOLE_PORT`, `WHUMPO_EMULATOR_TRANSPORT_PORT` and `WHUMPO_METRO_PORT`; `WHUMPO_EVIDENCE_ROOT` redirects `screenshots/` and `artifacts/` (including the continuation report) to a sandbox. Any override is an isolated run: all four ports must be private (none of 5037, 5586/5587, 5600–5603 or the defaults, no collisions), so a partial override is refused before any subprocess. It also requires `WHUMPO_EMULATOR_PID` and `WHUMPO_ADB_PID` (the private adb server started with `adb -L tcp:<port>` before the run). `verify_endpoint()` runs on every `adb()` attempt, before the reconnect and again before the command, so ownership is never cached: the emulator process must be the only listener on the console and transport ports, must have been started with `-port <console>`, and the private adb port must be held by exactly the recorded adb server pid (another run's adb, an unrelated listener, nobody, or a replaced server is refused before `start-server`, `connect` or `pm clear`). `emulator_console.py` and `cleanup_native.py` use the same validated endpoint. Use only an emulator started for the run.

*Run (final scripts, second disposable emulator; supersedes the earlier run text).* A second copy of `whumpo-client-api36-arm64-local-20261111` (`-port 5630 -read-only -no-snapshot -no-window -no-audio -no-boot-anim`, emulator pid 16192, private adb server pid 16187 started as `adb -L tcp:5639`, transport 5631, Metro 8629 pid 16193; preflight found all four ports free) ran the full `verify_flow.py` on base `8fdd601` plus this change with `WHUMPO_EVIDENCE_ROOT` in a sandbox outside the repository: **`passed: true`, `PASS 133 checks`, exit 0**, zero `idle state` lines, no System UI ANR or idle-failure artifact. Python 3.13.18 with Pillow 13.0.0 (disposable venv outside the checkout). APK sha256 `1fbd6838…`. Script sha256 prefixes of the exact scripts that ran, verified identical before/after the run and equal to the checkout: `device.py` `fd7a8fb91f44`, `verify_flow.py` `5e8e30b26a0e`, `verify_keyboard_android.py` `143dc9509aca`, `emulator_console.py` `747c2cdc2281`, `cleanup_native.py` `c810948ec987`, `verify_flow_continuation.py` `149dfeb23756` (full list: `script-and-apk.sha256` in the evidence sandbox). `test_device_guard.py` (device-free, `3fbe3ef5…` during the run) received only a later assertion update for the keyboard report call (`646d2238…`); it does not run on the device. Settings at start: font_scale 2.0, animator scale unset, transition/window 1.0, wm 1080x2400/420; they were restored and read back identical. The run stopped only its own Metro, emulator and adb; ports 5630/5631/5639/8629 were verified closed; the existing emulator, ports 5619–5621 and the checkout's screenshots/artifacts were untouched (checkout status identical before/after). Raw evidence stays outside Git at `/private/tmp/whumpo-73-verify.ytKw5l0j/evidence`. Also run: `test_device_guard.py` (Python 3.13, normal and `-O`), lint, typecheck, Jest 11 suites / 53 tests, `git diff --check origin/main`. Earlier 133-check evidence has different script hashes and is historical. The original post-approval idle error is still unreproduced and its cause undetermined (accepted gap, Q-84); the null-focus repair has device-free coverage, and the first-approval Today transition passed on this run.

*Runtime prerequisite (PR #76).* Pillow 13.0.0 needs Python ≥3.11; the qualification used a disposable Python 3.13.18 venv with Pillow 13.0.0 outside the checkout (the handoff's `python3.15` path is only an example of a supported interpreter; any Python 3.11+ works), and `shot()` now runs the capture helper with `sys.executable`. The dependency change is not Android flow evidence.

*Repair after review (reconnect, evidence root, keyboard report).* (1) `device.reconnect()` is the single reconnect path: legacy defaults start the private adb daemon explicitly before `connect` (also used by `cleanup_native.py`, which stays legacy-only), while an isolated run never invokes `start-server`; if the launcher-recorded adb server (`WHUMPO_ADB_PID`) disappears or is replaced, ownership verification fails the run. (2) An isolated endpoint now requires `WHUMPO_EVIDENCE_ROOT`, an existing directory outside the checkout, validated at import and in `verify_endpoint()`; `verify_flow.py` proves endpoint ownership before it creates or deletes any evidence, so a rejected invocation leaves the prior report intact. (3) `verify_keyboard_android.py` creates `OUT/artifacts` before device work and writes its report there. Device-free regressions in `test_device_guard.py` cover all three. **The script hashes and 133-check record above predate this repair and are historical; the final scripts have not been re-qualified on an emulator in this revision.**


*Evidence confinement (review repair).* `device.confine()` resolves every evidence path (symlinks followed; relative paths are relative to the evidence root, never the cwd) and an isolated run raises `PermissionError` if it leaves the sandbox; `artifacts_dir()`, `shot()` and the diagnostics writers use it, so an `artifacts`/`screenshots` symlink can no longer redirect a delete or write (`test_device_guard.py` keeps an external file intact). `capture_android*.py` and `capture_polish_android.py` write into the checkout and call `refuse_isolated()` before any side effect. `verify_flow_continuation.py` now calls `verify_endpoint()` before creating the artifacts directory or deleting its prior report; a rejected invocation (no `WHUMPO_EMULATOR_PID`) preserves earlier reports, covered by a subprocess regression.