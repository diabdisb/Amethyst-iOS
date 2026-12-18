#!/usr/bin/env bash
# Pass the staged upstream source tree, tested agent JAR and local, official
# Minecraft client JAR(s). Optional FABRIC_LIBS is the Fabric loader profile's
# dependency directory (including fabric-loader). Never repack any game code.
set -euo pipefail
up=$(cd "$1" && pwd); agent=$(cd "$(dirname "$2")" && pwd)/$(basename "$2"); shift 2
test "$#" -gt 0
temp=$(mktemp -d)
trap 'rm -rf "$temp"' EXIT
mkdir -p "$temp/driver" "$temp/game"
cat > "$temp/Util.java" <<'JAVA'
package net.minecraft.util;
public class Util { public enum OS { OSX } public static OS getPlatform() { return OS.OSX; } }
JAVA
cat > "$temp/MenuProbe.java" <<'JAVA'
import java.nio.file.Path;
import java.lang.reflect.*;
public final class MenuProbe {
    public static void main(String[] args) throws Exception {
        String mode = args[0];
        ClassLoader loader = ClassLoader.getSystemClassLoader();
        if (!loader.getClass().getName().equals("net.kdt.pojavlaunch.PojavClassLoader"))
            throw new AssertionError("not using Air's system loader");
        if (mode.equals("knot")) {
            // Use Fabric's real (non-system) definition path, no mixins or mods.
            Class<?> type = Class.forName("net.fabricmc.loader.impl.launch.knot.KnotClassLoader");
            var ctor = type.getDeclaredConstructors()[0]; ctor.setAccessible(true);
            Class<?> env = Class.forName("net.fabricmc.api.EnvType");
            loader = (ClassLoader) ctor.newInstance(false, env.getField("CLIENT").get(null), null);
            Method delegate = type.getDeclaredMethod("getDelegate"); delegate.setAccessible(true);
            Object d = delegate.invoke(loader);
            Method add = d.getClass().getDeclaredMethod("addCodeSource", Path.class); add.setAccessible(true);
            add.invoke(d, Path.of(args[2]));
        } else {
            var add = loader.getClass().getMethod("addURL", java.net.URL.class);
            add.invoke(loader, Path.of(args[2]).toUri().toURL());
        }
        try {
            Class<?> c = Class.forName("com.mojang.blaze3d.platform.MacosUtil", true, loader);
            if (c.getClassLoader() != loader) throw new AssertionError("wrong classloader: "+c.getClassLoader());
            if (!c.getField("IS_MACOS").getBoolean(null)) throw new AssertionError("no OSX path");
            c.getMethod("disableCloseWindowMenuItem").invoke(null);
            c.getMethod("setCtrlClickEmulatesRightClick", boolean.class).invoke(null, true);
            c.getMethod("setFullscreenMenuVisibility", boolean.class).invoke(null, true);
            if (!args[1].equals("pass")) throw new AssertionError("negative control reached end");
        } catch (Throwable t) {
            if (args[1].equals("pass")) throw t;
            boolean found = false;
            for(Throwable cause=t; cause!=null; cause=cause.getCause()) {
                if(cause instanceof NoClassDefFoundError &&
                   String.valueOf(cause.getMessage()).contains("ca/weblite/objc")) found=true;
            }
            if (!found) throw t;
        }
    }
}
JAVA
javac --release 25 -d "$temp/game" "$temp/Util.java"
javac --release 25 -d "$temp/driver" "$temp/MenuProbe.java" "$up/JavaApp/src/launcher/net/kdt/pojavlaunch/PojavClassLoader.java"
target='com/mojang/blaze3d/platform/MacosUtil'
mkdir -p "$temp/game/$(dirname "$target")"
for client in "$@"; do
    unzip -p "$client" "$target.class" > "$temp/game/$target.class"
    for mode in vanilla knot; do
        cp="$temp/driver"
        if [[ $mode == knot ]]; then
            [[ -n ${FABRIC_LIBS:-} ]] || continue
            cp="$cp:$FABRIC_LIBS/*"
        fi
        args=(-Xverify:all -Djava.system.class.loader=net.kdt.pojavlaunch.PojavClassLoader)
        java "${args[@]}" -cp "$cp" MenuProbe "$mode" fail "$temp/game"
        java "${args[@]}" "-javaagent:$agent=ios" -cp "$cp" MenuProbe "$mode" pass "$temp/game"
        echo "PASS: $(basename "$client") $mode, without/with iOS guard"
    done
done
