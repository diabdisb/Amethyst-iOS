# Air source review: follow-up to v9

This branch is separate from the Air v9 IPA build. It stages the second-pass
fixes against the exact v9 recipe and the same pinned upstream source.

## Coverage and limits

The [repository inventory](source-review/INVENTORY-COUNTS.md) counted 36,534
upstream entries and 461 recipe entries. The upstream inventory classifies
537 entries as first-party source and 35,590 as vendored-tree entries. The
rest include build inputs, tests, resources, prebuilt files and documentation.
Counts are not counts of audited lines or tests. We reviewed the functional
paths below and checked where external components enter the build; we did
not line-review all 537 first-party paths, audit vendor implementations,
or exercise the app on an iPhone. The accompanying inventory script is
reproducible from the exact trees.

## Fixes in the review branch

| Area | Confirmed problems addressed |
|---|---|
| Instance menus | Editing one instance could change global or another instance's graphics settings; unrelated settings edits turned inherited defaults into overrides. Cards could show the wrong renderer. Shader downloads and imports could fall back to the shared folder instead of the selected instance. Renamed or freshly imported packs could lose or select the wrong profile link. |
| Packs and loaders | Legacy imports could overwrite shared version data or report success after loader failure. Pack removal operated on stale names instead of ownership and could remove data. Removal now preserves the instance in a backup. Exports used synthetic launcher IDs where actual game or loader versions were required. |
| Java and accounts | Fixed quoted JVM argument handling, missing runtime loader files, split UTF-8 reads, repeated graphics settings, IPv6 quick-play addresses and profile-local Forge splash settings. Account replacement is written before cleanup, and a failed refresh no longer leaves the launcher disabled. |
| Files and downloads | Startup and folder switching could replace a real game directory; migration cleanup did not verify every source file. Stale download callbacks could interfere with a new attempt; history writes could race. |
| Mods and build | Prevented duplicate legacy update completion and made verified JAR replacement atomic. Fixed valid Fabric author objects and malformed metadata handling. Tightened IPA archive validation and separated the legacy build trigger from maintenance branches. |
| Rendering | Fixed shader lengths after include handling, SDL GL error propagation and retry, cross-file per-thread GL context dispatch, VirGL attribute types and deferred GL4ES retry. |
| Input and lifecycle | Fixed uninitialized/mismatched gamepad mappings, TouchController receive truncation and early exit, game surface lifetime, and AirPlay owner/teardown handling. |

### Findings and coverage by area

[Launcher UI](source-review/UI.md) · [Packs](source-review/PACKS.md) · [Java and accounts](source-review/JAVA-AND-ACCOUNTS.md) · [Native data](source-review/NATIVE-DATA.md) · [Build and mod updates](source-review/BUILD-AND-UPDATERS.md) · [Graphics](source-review/GRAPHICS.md) · [Input and scenes](source-review/INPUT-AND-SCENE.md)

## Verification

The exact v9 patched source was replayed with the review overlays. Portable
tests cover Java startup helpers, filesystem links and update/undo, real
packaging fixtures, graphics adapters, classpath selection, 30 input and
21 lifecycle cases, 38 Shift/input cases, and seven touch-cancel cases.
Source checks cover named-profile routing, import ownership and account save
ordering. These are host or source tests, not device tests. Foundation
fixtures require a macOS run. No IPA was built from this review branch.

Open work: full first-party coverage; actual shader-pack rendering and
direct Vulkan presentation recovery; OSMesa frame lifetime and SPIR-V
validation; online reconnect state; very large imports; independently
pinned runtime inputs; and remaining UIKit accessibility, localization and
behavioral tests. Current Vulkan HUD output can count display refresh ticks
rather than true game frame presents. A displayed FPS alone is not evidence
of measured rendering performance.

## Follow-up: text input, software frame lifetime, and profile paths

- [Text delivery](source-review/TEXT-DELIVERY-AUDIT.md): repeated equal keystrokes
  are no longer discarded by a timer, and nested callbacks for one edit are
  coalesced. The compiled host replay passed 17 checks. Real iPhone keyboards,
  composition and dictation are still unverified.
- OSMesa presentation queues one owned frame with captured dimensions rather
  than borrowing the mutable render buffer. Host mocks passed resize, stale
  queue, allocation failure and lifetime checks. This adds one RGBA copy per
  accepted frame; on-device cost and behavior are unmeasured. This does not
  change the raw Vulkan presentation path.
- Launch now uses the same game path resolver as the launcher menus. Pack
  managers use the saved profile key while a rename is only a draft. The
  existing profile and pack source checks passed; old on-device containers
  and real menu navigation still need verification.
- Independent read-only review identified additional world-import,
  migration, profile fallback and Vulkan concerns. Those are not claimed
  closed by these changes.

## Overnight validation candidate

- [World import](source-review/WORLD-IMPORT.md): local and online imports stage
  the new world separately. A same-name save is preserved rather than
  overwritten. Host fixtures passed for flat and wrapped worlds, concurrent
  duplicates, publication failure and interruption. Real on-device ZIP and
  storage behavior remain unverified.
- World, data pack and resource pack menus now resolve the saved profile and
  have no shared-folder fallback for a missing named profile. An isolated
  profile with no folder stays empty rather than listing the shared folder.
  This complements the saved-key fix for renames. Source contracts passed.
- A migration verifier walks relative directory names so normal aliases of the
  same root do not depend on identical absolute text. POSIX fixture passed;
  the Foundation fixture requires the macOS workflow.
- [Wallpaper idle](source-review/WALLPAPER-IDLE.md): custom launcher video
  stops under Minecraft and does not restart on a foreground switch until
  the launcher owns the window again. Gate and hook tests passed. No change
  to game FPS cap, render resolution, shader settings or Java heap; device
  power, thermals and memory were not measured.
- Native SDL Vulkan now retains the SDL-owned view rather than applying the
  launcher GL view-hide routine to it. This is narrower than all Vulkan
  rendering. The resolution check also coalesces repeated events into one
  queued main-thread check without changing its target, retry count, or
  frame settings. Host tests passed for route changes and 1,000 queued
  attempts; actual first frame, shader pack, visual quality and performance
  still require the iPhone.
