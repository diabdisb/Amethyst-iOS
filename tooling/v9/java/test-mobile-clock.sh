#!/usr/bin/env bash
set -euo pipefail
agent="$1"
upstreamSource="${2:-}"
javaBin="${JAVA_HOME:?}/bin"
work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT
cat > "$work/Client.java" <<'JAVA'
package ca.weblite.objc;
public final class Client {
    public static Client getInstance() { return new Client(); }
    public Object send(String name, String selector, Object... args) {
        throw new UnsatisfiedLinkError("desktop-only bridge");
    }
}
JAVA
cat > "$work/Smoke.java" <<'JAVA'
import de.hysky.skyblocker.compatibility.MacCompatibility;
class Smoke {
    public static void main(String[] args) {
        if ("desktop-error".equals(args[0])) {
            try { MacCompatibility.is12HourClock(); }
            catch (UnsatisfiedLinkError expected) {
                if ("desktop-only bridge".equals(expected.getMessage())) return;
                throw expected;
            }
            throw new AssertionError("desktop path changed");
        }
        if (MacCompatibility.is12HourClock() != Boolean.parseBoolean(args[0])) {
            throw new AssertionError("wrong hour cycle");
        }
    }
}
JAVA
if [[ -z "$upstreamSource" ]]; then
    upstreamSource="$work/MacCompatibility.java"
    cat > "$upstreamSource" <<'JAVA'
package de.hysky.skyblocker.compatibility;
import ca.weblite.objc.Client;
public class MacCompatibility {
    public static boolean is12HourClock() {
        return ((String) Client.getInstance().send("NSDateFormatter",
            "dateFormatFromTemplate:options:locale:", "j", 0, null)).contains("a");
    }
}
JAVA
fi
"$javaBin/javac" --release 25 -d "$work/classes" "$upstreamSource" "$work/Client.java" "$work/Smoke.java"
run() { "$javaBin/java" -Xverify:all -cp "$work/classes" "$@"; }
run Smoke desktop-error
run "-javaagent:$agent=desktop" Smoke desktop-error
rm "$work/classes/ca/weblite/objc/Client.class"
run "-javaagent:$agent=ios" -Dair.ios.hourCycle=12 Smoke true
run "-javaagent:$agent=ios" -Dair.ios.hourCycle=24 Smoke false
run "-javaagent:$agent=ios" -Duser.language=en -Duser.country=US Smoke true
run "-javaagent:$agent=ios" -Duser.language=en -Duser.country=GB Smoke false

# If upstream replaces Cocoa with something platform-safe, leave it untouched.
cat > "$work/MacCompatibility.java" <<'JAVA'
package de.hysky.skyblocker.compatibility;
public class MacCompatibility {
    public static boolean is12HourClock() { return true; }
}
JAVA
"$javaBin/javac" --release 25 -d "$work/classes" "$work/MacCompatibility.java"
run "-javaagent:$agent=ios" -Dair.ios.hourCycle=24 Smoke true
printf 'Verified desktop isolation, both iOS clock modes, locale fallback, and unrecognized code left intact.\n'
