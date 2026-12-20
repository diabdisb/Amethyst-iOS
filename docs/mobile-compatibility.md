# Air mobile compatibility

Some Java mods equate a Darwin JVM with desktop macOS. Air deliberately
keeps the JVM platform identity used by existing Minecraft and mod loaders.
Compatibility belongs at the affected capability, not in a global OS rename
and not in an attempt to load a desktop binary on iOS.

| Desktop assumption | Air behavior |
|---|---|
| Minecraft's AppKit menu calls | Skip only the three desktop-window menu operations on iOS. |
| Skyblocker reads clock format through the macOS Cocoa bridge | Use the iOS hour cycle supplied by Foundation when available; otherwise use Java's regional hour cycle. No Cocoa bridge is loaded. |
| SkyBlock API hooks the fallback in Mojang Narrator | Keep the compatible logging call in the iOS stub; do not promise speech support. |
| MarketGuard uses Xerial SQLite JDBC | Source-built iPhoneOS adapter for the verified 3.53.4.0 driver. Requires a native build with normal Apple signing; the clock-only IPA does not include it. |

The JDK 25 agent is activated only by Air's game startup and only changes
specific class/method signatures. It requires the Skyblocker method to still
call the legacy Cocoa bridge before adapting it. Other methods and desktop
launches stay unchanged. Do not add catch-all loader hooks or report an
unsupported feature as working. For native libraries, build for iPhoneOS and
ship through normal bundle signing; never alter signature checks.

Run `tooling/v9/java/test-mobile-clock.sh <agent.jar> [<tagged MacCompatibility.java>]`
with `JAVA_HOME` pointing to JDK 25. It checks both clock settings, both locale
fallbacks, desktop isolation, and behavior when an upstream class stops using
the Cocoa bridge. With the tagged source, it exercises the actual method
from Skyblocker 6.12.0-beta.2+26.2. The native preference and full game launch
still require an on-device smoke test.


## SQLite reconstruction and packaging

`tooling/ios-sqlite/build.py` pushes no files or secrets. It builds Xerial's
pinned JNI and SQLite source on a Mac with the iPhoneOS SDK. Codemagic builds and includes
the framework with an existing identity from `AIR_IOS_SIGN_IDENTITY` or seals
the export ad hoc for a separate normal signing step. The pipeline verifies
the packaged framework. The finished app still needs normal provisioning/signing;
this does not enable unsigned code, alternate extensions, or use desktop JNI.

The iOS agent scopes the override to the exact upstream Java loader bytes and
to that loader's two property-read instructions. A different ABI or explicit
user-provided SQLite paths are left alone. If a pack shades or modifies these
bytes, compare the actual provider before adding support. The current native
framework has not yet been built by an Apple runner or tested on an iPhone.
