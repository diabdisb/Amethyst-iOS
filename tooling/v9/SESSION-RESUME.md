# Air v9 candidate: frozen Minecraft after leaving Air
**Status: source/host-tested; not tested on an iPhone.** No claim that focus events recover a lost GPU device. Renderer selection alone does not establish which path Minecraft actually chose.

## What was ported, and what was not

- In the pinned [Air source](https://github.com/herbrine8403/Amethyst-iOS-MyRemastered/tree/76baae8bb3bd2bef1cd8a92428bfadd0ecfd0fca), `sceneDidBecomeActive` and `sceneWillResignActive` are empty. Backgrounding sends Escape only when grabbing; v8 also clears held Shift. An October [lifecycle fix](https://github.com/herbrine8403/Amethyst-iOS-MyRemastered/commit/d763018163bdfbf76e73819f80b577fb5872a25e) is in the history, not in the shipped implementation. [Prisma Task 222](https://github.com/Gsjsjzhznsz/Prisma-Minecraft-iOS-Launcher/commit/af2f4cde) ported it; [223](https://github.com/Gsjsjzhznsz/Prisma-Minecraft-iOS-Launcher/commit/888112a6) added parking at swap, and [224](https://github.com/Gsjsjzhznsz/Prisma-Minecraft-iOS-Launcher/commit/b996e62d) added SDL focus recovery.
- This is a narrower adaptation. Resign/background coalesce for the attached game view; interruptions without a background callback also work. SDL gets actual, window-ID-addressed focus edges, stops advertising focus while inactive and resets held Shift. An inventory/title screen does **not** receive Escape; legacy GLFW retains its grabbed-only Escape once per transition. Positive existing size is re-announced only to ready GLFW, whose bridge actually implements it. No speculative SDL resize or silent swapchain replacement.
- Stop at the next bridged swap, before the SDL GL probes and before the shared GL/OSMesa dispatch. The UI thread never parks. A condition broadcast on activation or disconnect releases all waiting workers. Already-submitted GPU work is not cancelled.
- On reactivation only the **known host EGL surface** gets the existing UIKit presentation repair. The helper can hide an SDL Metal child; it is deliberately not run for native Vulkan or when layer ownership is unknown. A pure Vulkan frame goes straight from LWJGL to `vkQueuePresentKHR` and **does not** traverse this swap gate. Vulkan receives scene/SDL focus corrections only. EGL counters and display-link FPS are not evidence of renewed Vulkan frames.

## Host regression test
Apply after the v8 mobile/maintenance and inventory-shift patches, from the pinned application checkout:
```sh
git apply --check ../tooling/v9/session-resume.patch
git apply ../tooling/v9/session-resume.patch
python3 ../tooling/v9/test_session_resume.py .
python3 scripts/mobile_controls/test_shift_click.py .
```
The portable C11/pthread replay uses the checked-out callback bodies, replacing UIKit messages/properties with scene/window doubles. It covers duplicate callbacks, inactive-only interruptions, menu/no grab, two sleeping render workers and wake, main-thread nonblocking, unrelated/replaced/disconnected scenes, zero-size/ID, preserved upper SDL flag bits, GL-only surface repair and GLFW fallback. It also checks the actual dispatch from SDL GL to the shared GL/OSMesa swap boundary. It doesn't load UIKit, Metal, MoltenVK, SDL or Minecraft.

## Phone test (iPhone 17 Pro Max)
1. Use the same clean Fabric **26.3** instance and renderer as the v8 reproduction. Don't add Sodium, Iris, a shader pack, or change resolution between comparisons. Note the build and actual graphics API from the game log.
2. Wait until Minecraft's title panorama is moving. Open Notes for 10 seconds, then return to Air. The panorama must visibly move again; open Minecraft's **Options**, then **Done**, and check that the *game* changes screens. Air's overlay buttons or FPS counter alone do not count.
3. Repeat twice, including one 30-second switch. Then open Control Center and dismiss it without switching apps; repeat the motion and game-menu checks. A launch screen instead of the same session is a restart, not a pass.
4. In a disposable world, switch with inventory open; it should not close/reopen because of a synthetic Escape. After return, verify camera movement, touch and one Shift-click. If the game paused, manually resume. Test an older GLFW game separately if available.
5. If testing a second API, record OpenGL vs native Vulkan separately. Only test an API that already reached a moving title on that phone before switching. On failure retain `latestlog.txt` from that run, switch duration, title/world state and whether game input worked. Look for `[AirResume]` loss/gain with a nonzero SDL window ID (`queued=1` means queued, not processed), `hostEGL`, and the ordinary post-return render heartbeat. On native Vulkan a stationary EGL counter is expected; use visible *game* motion/interaction or a Vulkan-specific present trace.

