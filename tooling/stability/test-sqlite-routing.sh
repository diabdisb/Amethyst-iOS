#!/usr/bin/env bash
# Linux smoke: run the exact released JDBC Java classes through the Java agent
# with a host-built counterpart. No provisioning, app, or iPhone is involved.
set -euo pipefail
root="$(cd "$(dirname "$0")/../.." && pwd)"
jdk="${JAVA_HOME:?set JAVA_HOME to a JDK 25}"
work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT
assets="${1:-$work/assets}"
if [[ -n "${AIR_SQLITE_SMOKE_LIB:-}" ]]; then
  host="$AIR_SQLITE_SMOKE_LIB"
else
  python3 "$root/tooling/ios-sqlite/build.py" "$work/host" --cache "$assets" --host-smoke
  host="$work/host/libairsqlitejdbc3534.so"
fi
mkdir -p "$work/classes" "$work/test" "$work/bundle" "$work/scratch"
cp "$host" "$work/bundle/AirSQLiteJDBC"
printf 'Premain-Class: air.compat.DesktopMenuGuard\n' >"$work/manifest"
"$jdk/bin/javac" --release 25 -d "$work/classes" "$root/tooling/DesktopMenuGuard.java" "$root/tooling/ios-sqlite/SqliteAdapter.java"
"$jdk/bin/jar" --create --file "$work/agent.jar" --manifest "$work/manifest" -C "$work/classes" .
"$jdk/bin/javac" --release 25 -d "$work/test" "$root/tooling/ios-sqlite/Smoke.java"
python3 "$root/tooling/ios-sqlite/test-provider.py" "$assets/sqlite-jdbc.jar"
"$jdk/bin/java" -Xverify:all -javaagent:"$work/agent.jar=ios" \
  -Dair.ios.sqlite3534.path="$work/bundle" -Dorg.sqlite.tmpdir="$work/scratch" \
  -cp "$work/test:$assets/sqlite-jdbc.jar:$assets/slf4j.jar" Smoke
