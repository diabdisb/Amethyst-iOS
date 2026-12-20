# Air stability candidate — release gates

Use the exact profile and device where possible: SkyBlock Enhanced 5.4.17,
Minecraft 26.2 Fabric, iPhone with iOS 27.3. Verify each gate independently.
The logs identify different failures at different stages; a single successful
boot does not verify them all.

| Gate | What must pass |
|---|---|
| Startup | Three fresh starts reach menu without a HotSpot freeze/preemption crash. Test standard developer signing as before; no change to device security settings. |
| Narrator and Skyblocker | Both remain installed; startup shows mobile clock selection and no Cocoa bridge load. |
| LWJGL | OpenGL particle streaming enabled; join Hypixel and travel through lobby and island. No missing mapped-buffer method and actual particles are visible. |
| MarketGuard | Enable the mod, join a lobby, warp to the island and return; the encounter database opens and can read previous entries on the next launch. |
| Plain ANGLE | Mandatory Minecraft cloud, mod UI and instanced box programs compile, link, and render. Treat this as failing until a buffer-texture readback passes on the actual backend. |
| App switches | For each renderer under test, perform Home → Air ten times; no lost surfaces, stale picture or audio-only state. A Vulkan device-loss result does not count as a pass. |
| Pacing | Collect a stationary sample and repeat two identical warps at identical resolution and settings. Compare median and high-percentile frame times, not peak FPS. |

The host SQLite smoke test exercises JNI loading, WAL, prepared statements,
UTF-8, reopen and integrity against the exact JDBC classes. It cannot prove
iPhoneOS binary compatibility, provisioning, or successful in-game use.
