# Air v9 source review: game controls, touch transport, app scenes

**Baseline:** Air recipe `e3eacbe`, including its v8/v9 patches, against upstream `76baae8bb3bd2bef1cd8a92428bfadd0ecfd0fca`. No v9 source was built or run on an iPhone for this audit.

## Confirmed defects and changes

| Path | Confirmed source behavior | Change |
| --- | --- | --- |
| GameController button mapping | An unfound button used an uninitialized mapping. A release reread the current map: default game X emits E (opens inventory), but X-up in the default menu emits right mouse-up instead of E-up. A duplicate Shift mapping released a still-held mapping. Disconnection unregistered callbacks but never sent release edges. | Resolve the map on down, retain it by physical button until up, reject missing keys, coalesce duplicate holds, and release owned keys on detach or background. Registered gamepads act as a single active pad with failover when it disconnects, rather than silently mixing simultaneous pads. |
| Stick and gyroscope | Thumbstick movement could stay pressed across grab changes because menu-mode handlers returned before releasing WASD. A long idle interval was fed into the next gyro/cursor delta. The on-screen joystick cached one direction across all instances. | Diff direction edges, poll the gamepad and process grab changes without needing a new stick event, reset on inactive scene, give joysticks per-instance state, keep touch cursor available without a paired pad, and ignore the first delta after a long gap. |
| TouchController static transport | The receiver could terminate while the game controller still had no window; the read buffer started with 256 zero bytes, data was appended, and the length was then truncated back into the zero prefix. The weak loop could also continue after owner destruction because Objective-C messages to nil return zero. | Use the existing display-link tick once the game window is attached, capped at four nonblocking reads per tick. Replace buffer content rather than appending. The receiver uses the pinned C API's queue/pop semantics and stops on detach. |
| Game exit and physical input | Timers/observer blocks/mouse callbacks kept a game view controller alive. Mouse disconnect left most handlers installed; a one-axis wheel callback sent movement on both axes. Hardware key cancellation did not reach the launcher's input bridge. | Weak observation/timers, explicit input detach before returning to launcher, full mouse callback unregister and per-axis wheel signals, and key-up on UIKit cancellation without cutting the original responder chain. |
| External/owned scenes | Connecting a second non-external scene could remove the render view without a destination. Returning could remove an unrelated first subview and leave a stale external UIWindow. Moving the pictured surface to AirPlay made the phone cease to be treated as the game owner. | Use only the actual external window, tag the note by its class, restore the player's surface safely, clear external ownership, take size from the actual render window and keep the phone's control scene responsible for focus/background. |
| Legacy control layouts | Runtime/editor index four bindings; v1 conversion could produce one entry, read per-button hold flags at the wrong level, or divide by missing/zero scale. | Normalize visible buttons to four entries (preserve bindings, pad unbound), read per-button flags with legacy document fallback, and default a missing scale. |
| In-game keyboard | The menu dismissed the keyboard through the same resign guard that intentionally blocks SDL's unsolicited dismissal. The TouchController packet selected first-responder status directly on a hidden field instead of using the existing show/hide methods. | Share one explicit keyboard toggle among menu, gesture, and binding, and route TouchController through its established helpers. |

## Reviewed source inventory

- Scene ownership/start and return: `SceneDelegate.{h,m}`, `SceneExternalDelegate.{h,m}`, `GameSurfaceView.{h,m}`, game entry/exit in `ios_uikit_bridge.m`, global scene/window access in `UIKit+hook.m`.
- Game surfaces: `SurfaceViewController.{h,m}` view setup/teardown, display link/keyboard, direct/indirect and synthesized touches, control bindings, update of resolution and external display; `SurfaceViewController+{ExternalDisplay,Navigation,LogView}.m`; explicit IME/resign paths in `TrackedTextField.m`.
- Input: `input/{ControllerInput,GyroInput,KeyboardInput}.{h,m}`, relevant SDL/GLFW dispatch/focus/Shift in `input_bridge_v3.m`, and `glfw_keycodes.h`. Renderer/windowing internals are a separate audit.
- Overlay controls: `customcontrols/{ControlButton,ControlDrawer,ControlJoystick,ControlLayout,ControlSubButton,CustomControlsUtils,NSPredicateUtilitiesExternal}.{h,m}` control creation, layout migration, digitized motion and cancellation; relevant map/edit paths in `CustomControlsViewController*.m`, `LauncherPrefContCfgViewController.m` and generated presets.
- TouchController: `TouchControllerBridge.{h,m}`, `TouchControllerPreferencesViewController.m`, the static XCFramework `Headers/ios.h` contract, and `SurfaceViewController.m` handshake/keyboard/status/pointer plumbing. The shipped static library and its Java/Fabric peer were not rebuilt or audited as source.

## Tests

Apply `input-lifecycle.patch` to the exact v9 overlay after `session-resume.patch`, use the updated `test_session_resume.py`, and run:
```sh
python3 ../tooling/v9/test_input_lifecycle.py .
python3 ../tooling/v9/test_session_resume.py .
python3 scripts/mobile_controls/test_shift_click.py .
python3 scripts/mobile_controls/test_air_touch_cancel.py Natives/SurfaceViewController.m
```
30 controller/timing/receive checks, 21 lifecycle/thread/scene checks, 38 existing Shift/input checks, and 7 existing touch-cancel cases passed on the Linux host. The fixtures compile the C logic and replay selected Objective-C bodies with C adapters; UIKit, GameController, CoreMotion, external displays, and the actual TouchController mod were not exercised. A full Xcode IPA build is still needed. The working patch passed `git diff --check` and exact-v9 `git apply --check`.

## Device acceptance checklist

1. On the iPhone 17 Pro Max, start the unchanged clean Fabric 26.3 instance, wait for the moving panorama, switch away for 10 seconds, and return. Confirm Minecraft's picture moves and its Options buttons work; Air overlay responses alone do not count. In a disposable world open inventory before switching, verify it survives, and test touch plus Shift-click.
2. On controller, press X to open inventory (default game map), release X after it opens, then close inventory. Hold movement while opening a menu or unplugging the pad; the character must stop. Verify duplicate Shift holds and that the on-screen joystick still works after pad removal. Switch away and back with gyro enabled; no one-frame camera jump.
3. In a separate TouchController-compatible profile with **static** mode, confirm its initialization sends capabilities, the Minecraft chat keyboard actually shows/hides, and controls still work after closing/reopening a game. Base Fabric without the mod is not a test of this transport.
4. If AirPlay hardware is available, attach/detach the display in-game, background the phone once while the display is attached, and confirm the picture/controls return internally with no stale overlay. Test the menu keyboard toggle and import a saved old control layout in an expendable profile before replacing any existing layout.

## Deferred / limits

- No assertion that a live app switch guarantees a new Vulkan present. UIKit and input recoveries do not recreate or repair Vulkan device/swapchain state.
- Mixed simultaneous touch/gamepad movement, duplicate action keys mapped between different hardware controllers, unusual HID/IME compositions, and mods doing their own focus handling require device-level behavioral tests. The one-pad policy is intentional for the single-player input route.
- The TouchController C header describes a too-small-buffer result that leaves a pending message; recognized inbound commands are far below 4 KiB, but an oversized or incompatible peer message is not handled by this patch. Negotiated protocol limits belong in the static transport/peer version rather than an unbounded allocation in the launcher.

