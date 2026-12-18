# Air iOS JVM startup checks

In the v9 recipe **remove the old Python snippet that inserts the menu agent
inside the JNA 5.13 check**; keep the existing JAR build, test and IPA hash check.
After all v8 source edits, run:

    python3 tooling/v9/java/patch-java.py air-src
    root="$PWD/tooling/v9/java"
    temp="$(mktemp -d)"
    (cd "$temp" && cc -std=gnu99 -Wall -Wextra -Werror -I "$root" "$root/test-preflight.c" -o tests && ./tests)

The agent is installed on game launches with a selected Java 25+ runtime, not
on standalone JAR launches or Java 8/17/21. It only changes a known static
method with the exact class, name and descriptor. Neither a specific Fabric
ID nor a particular JNA ABI is a precondition. A missing agent file produces a
native startup error rather than invoking JLI. This does not validate ZIP
contents, manifests, custom agents' bytecode, or their runtime behavior.
The separate pack diagnostics patch handles Fabric's desktop error dialog.

## Actual-class regression (Java 25)

With legally obtained client JARs, the staged Air sources, a compiled
air-desktop-menu-guard.jar and optionally the Fabric libraries directory:

    FABRIC_LIBS=/absolute/path/to/loader-libs bash tooling/v9/java/verify-real-menu.sh \
      air-src /path/to/air-desktop-menu-guard.jar /path/to/26.3.jar /path/to/26.4.jar

This executes the original Mojang MacosUtil class with the original Air
PojavClassLoader, then the real Fabric KnotClassLoader if provided. A tiny test
platform detector selects OSX, and the Cocoa bridge is deliberately absent.
Unguarded controls must hit that missing bridge; all three guarded desktop
menu calls must complete. This is not a test of a whole modpack, mixins, SDL,
the native iOS entry, or gameplay. No Minecraft binaries are redistributed.
