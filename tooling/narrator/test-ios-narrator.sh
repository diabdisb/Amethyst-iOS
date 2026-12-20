#!/usr/bin/env bash
set -euo pipefail
dir=$(mktemp -d)
trap 'rm -rf "$dir"' EXIT
javac --release 8 -cp "$1" -d "$dir" JavaApp/src/launcher/com/mojang/text2speech/Narrator{,Dummy}.java
javap -p -c -classpath "$dir" com.mojang.text2speech.Narrator > "$dir/bytecode"
# Exact invoke owner, method and descriptor used by Skyblock API 4.3.5.
sed -n '/static .* getNarrator();/,/static .* setJNAPath(/p' "$dir/bytecode" |
  grep -F 'InterfaceMethod org/slf4j/Logger.error:(Ljava/lang/String;Ljava/lang/Throwable;)V'
cat > "$dir/NarratorSmoke.java" <<'JAVA'
import com.mojang.text2speech.Narrator;
public class NarratorSmoke {
    public static void main(String[] args) {
        Narrator narrator = Narrator.getNarrator();
        if (narrator.active() || Narrator.EMPTY.active()) throw new AssertionError();
        narrator.say("legacy", false);
        narrator.say("modern", false, 1.0f);
        narrator.clear();
        narrator.destroy();
    }
}
JAVA
javac --release 8 -cp "$dir" -d "$dir" "$dir/NarratorSmoke.java"
# Legacy game versions may not have SLF4J. Don't include it in this launch.
java -Xverify:all -cp "$dir" NarratorSmoke
