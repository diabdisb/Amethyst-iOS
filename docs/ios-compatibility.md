# Minecraft Java on Air for iPhone: compatibility checks

## Current evidence
- Air v4 passed package verification on Apple Silicon and Intel. On an iPhone 17 Pro Max running iOS 27.3, vanilla 26.4.1 loaded the bundled JNA and created an SDL window, then failed at the macOS-only Cocoa menu step. A separate Fabric 26.4.1 run used the old JNA fallback and failed before window creation. Neither is a playable claim.
- [Air PR #178](https://github.com/herbrine8403/Amethyst-iOS-MyRemastered/pull/178) is the source of the signed JNA packaging approach. [Air issue #169](https://github.com/herbrine8403/Amethyst-iOS-MyRemastered/issues/169) records a separate desktop-menu workaround for vanilla 26.3 and later rendering limits. Do not copy the shadow class into launcher.jar: it can conflict with mod-loader class ownership.
- [Amethyst PR #293](https://github.com/AngelAuraMC/Amethyst-iOS/pull/293) adds Java 25 and LWJGL 3.4.1 support for earlier Minecraft 26.x; it is not evidence that 26.4 or arbitrary modpacks work.
- v5 limits its desktop menu guard to exact known method signatures and enables it via the vanilla iOS 26.4-family launcher path. Signing and platform checks stay in place.

## Release gate
1. For a new Minecraft release, confirm its recorded version, required Java version, platform-native dependencies, and compatible graphics bindings. Keep the last working profile available; do not silently substitute Latest Release.
2. Run Java-only compatibility fixtures on Linux first; build an IPA when native or automatic launch integration changes. Compare package contents and record the recipe commit.
3. On the iPhone, test vanilla launch, title screen, new world, controls, and save/reopen. Repeat with matching Fabric Loader alone, Fabric API, and a representative pack in isolated profiles, adding one variable at a time. Track Forge and NeoForge separately rather than inheriting a Fabric result.
4. Record the device, iOS version, Minecraft version, loader, pack and renderer. Mark download, menu, world and save/reopen individually. A CI success is not a phone pass; one pack is not all packs.

For a Java-only test the fast path builds a small JAR on Linux; Air's existing custom JVM arguments can load it for a temporary comparison without signing another IPA. Keep it separate from a profile's mods and remove the test argument when testing the integrated IPA.
