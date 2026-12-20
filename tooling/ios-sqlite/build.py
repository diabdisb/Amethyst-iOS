#!/usr/bin/env python3
"""Build a pinned xerial sqlite-jdbc native adapter for iPhoneOS or host smoke test."""
import argparse
import hashlib
import os
import pathlib
import plistlib
import shutil
import subprocess
import sys
import tarfile
import tempfile
import urllib.request
import zipfile

ARTIFACTS = {
    "release.tar.gz": ("https://codeload.github.com/xerial/sqlite-jdbc/tar.gz/refs/tags/3.53.4.0",
                       "9dded7305b4f3bab596d6a40eaab0cf0d3afad60006eb80073492103b06b081c"),
    "sqlite-3530400.zip": ("https://www.sqlite.org/2026/sqlite-amalgamation-3530400.zip",
                          "1e71ddf93849c6a6ecf58b827c0692073d2dd7ee40196158068f7b29f422e87d"),
    "sqlite-jdbc.jar": ("https://repo.maven.apache.org/maven2/org/xerial/sqlite-jdbc/3.53.4.0/sqlite-jdbc-3.53.4.0.jar",
                        "bcb1f51e36f940867e83342f9efbf5968ac44a6bef4d397bb4af7b17b45cd2fb"),
    "slf4j.jar": ("https://repo.maven.apache.org/maven2/org/slf4j/slf4j-api/2.0.17/slf4j-api-2.0.17.jar",
                  "7b751d952061954d5abfed7181c1f645d336091b679891591d63329c622eb832"),
}
XERIAL_TAG = "sqlite-jdbc-3.53.4.0"
MAKEFILE_FLAGS = [
    "SQLITE_HAVE_ISNAN", "HAVE_USLEEP=1", "SQLITE_ENABLE_COLUMN_METADATA",
    "SQLITE_CORE", "SQLITE_ENABLE_FTS3", "SQLITE_ENABLE_FTS3_PARENTHESIS", "SQLITE_ENABLE_FTS5",
    "SQLITE_ENABLE_RTREE", "SQLITE_ENABLE_PERCENTILE", "SQLITE_ENABLE_STAT4",
    "SQLITE_ENABLE_DBSTAT_VTAB", "SQLITE_ENABLE_MATH_FUNCTIONS", "SQLITE_THREADSAFE=1",
    "SQLITE_DEFAULT_MEMSTATUS=0", "SQLITE_DEFAULT_FILE_PERMISSIONS=0666", "SQLITE_MAX_VARIABLE_NUMBER=250000",
    "SQLITE_MAX_MMAP_SIZE=1099511627776", "SQLITE_MAX_LENGTH=2147483647", "SQLITE_MAX_COLUMN=32767",
    "SQLITE_MAX_SQL_LENGTH=1073741824", "SQLITE_MAX_FUNCTION_ARG=127", "SQLITE_MAX_ATTACHED=125",
    "SQLITE_MAX_PAGE_COUNT=4294967294", "SQLITE_DISABLE_PAGECACHE_OVERFLOW_STATS",
    "SQLITE_OMIT_LOAD_EXTENSION",
]

def run(*args):
    subprocess.run([str(a) for a in args], check=True)

def output(*args):
    return subprocess.check_output([str(a) for a in args], text=True).strip()

def require_asset(cache, name):
    url, expected = ARTIFACTS[name]
    path = cache / name
    if not path.exists():
        with urllib.request.urlopen(url, timeout=50) as response:
            data = response.read()
    else:
        data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != expected:
        raise RuntimeError(f"Source hash mismatch: {name}")
    if not path.exists(): path.write_bytes(data)
    return path

def exact_replace(content, before, after):
    if content.count(before) != 1: raise RuntimeError(f"Pinned source did not match: {before[:45]!r}")
    return content.replace(before, after)

def jni_header_dir(args):
    if args.jni_headers:
        return args.jni_headers.resolve()
    if os.environ.get("JAVA_HOME"):
        return pathlib.Path(os.environ["JAVA_HOME"]) / "include"
    if sys.platform == "darwin":
        return pathlib.Path(output("/usr/libexec/java_home")) / "include"
    if shutil.which("javac"):
        return pathlib.Path(shutil.which("javac")).resolve().parents[1] / "include"
    raise RuntimeError("Install a JDK or pass --jni-headers")

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("output", type=pathlib.Path)
    p.add_argument("--cache", required=True, type=pathlib.Path)
    p.add_argument("--host-smoke", action="store_true", help="Build a Linux host adapter; never package it as iOS")
    p.add_argument("--jni-headers", type=pathlib.Path)
    p.add_argument("--min-ios", default="14.0")
    signing = p.add_mutually_exclusive_group()
    signing.add_argument("--sign-identity", help="Apple development/distribution identity in the build keychain")
    signing.add_argument("--external-signing", action="store_true",
                         help="Seal staging framework ad hoc; installation still requires normal Apple signing")
    a = p.parse_args()
    if a.host_smoke:
        if sys.platform != "linux": p.error("--host-smoke requires Linux")
    elif sys.platform != "darwin":
        p.error("iPhoneOS framework requires macOS + Xcode; no cross-SDK substitute")
    if not a.host_smoke and not a.external_signing and (not a.sign_identity or a.sign_identity == "-"):
        p.error("Select a real signing identity or explicitly prepare for external signing")
    if a.host_smoke and (a.external_signing or a.sign_identity):
        p.error("Do not sign a Linux host smoke test")
    a.output = a.output.resolve()
    a.cache = a.cache.resolve()
    a.cache.mkdir(parents=True, exist_ok=True)
    if a.output.exists(): p.error("Output folder already exists; choose a new one")
    assets = {name: require_asset(a.cache, name) for name in ARTIFACTS}
    with tempfile.TemporaryDirectory(prefix="air-sqlite-build-") as d:
        d = pathlib.Path(d)
        with tarfile.open(assets["release.tar.gz"]) as t:
            for member in t.getmembers():
                # Only regular files from the hash-pinned upstream tree.
                if member.isfile() and member.name.startswith(XERIAL_TAG + "/"):
                    relative = pathlib.Path(member.name).relative_to(XERIAL_TAG)
                    if ".." in relative.parts: raise RuntimeError("Unsafe archive name")
                    dest = d / "src" / relative
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    dest.write_bytes(t.extractfile(member).read())
        src = d / "src"
        with zipfile.ZipFile(assets["sqlite-3530400.zip"]) as z:
            for name in ("sqlite3.c", "sqlite3.h", "sqlite3ext.h"):
                (d / name).write_bytes(z.read("sqlite-amalgamation-3530400/" + name))
        # Match Xerial's built-in extension registration and compile option. Do
        # not enable loadable SQLite extensions in this signed iOS adapter.
        sqlite = (d / "sqlite3.c").read_text()
        sqlite = exact_replace(sqlite, "\nopendb_out:\n",
            "\n  if(!db->mallocFailed && rc==SQLITE_OK){ extern int RegisterExtensionFunctions(sqlite3 *); rc = RegisterExtensionFunctions(db); }\nopendb_out:\n")
        mark = "static const char * const sqlite3azCompileOpt[] = {"
        sqlite = exact_replace(sqlite, mark, mark + '\n  "JDBC_EXTENSIONS",')
        for extension in sorted((src / "src/main/ext").glob("*.c")):
            sqlite += "\n" + extension.read_text()
        (d / "sqlite3.c").write_text(sqlite)
        # Preserve JNI symbol/ABI while returning the unsupported result if a
        # caller explicitly requests dynamic extension loading.
        native = src / "src/main/java/org/sqlite/core/NativeDB.c"
        native = exact_replace(native.read_text(),
            "return sqlite3_enable_load_extension(db, enable ? 1 : 0);",
            "return enable ? SQLITE_ERROR : SQLITE_OK;")
        (d / "NativeDB.c").write_text(native)
        javac = ["javac"] if shutil.which("javac") else ["java", "-m", "jdk.compiler/com.sun.tools.javac.Main"]
        if sys.platform == "darwin" and os.environ.get("JAVA_HOME"):
            javac = [pathlib.Path(os.environ["JAVA_HOME"]) / "bin" / "javac"]
        run(*javac, "-proc:none", "-cp", assets["slf4j.jar"], "-sourcepath", src / "src/main/java",
            "-d", d / "classes", "-h", d, src / "src/main/java/org/sqlite/core/NativeDB.java")
        (d / "org_sqlite_core_NativeDB.h").rename(d / "NativeDB.h")
        jni = jni_header_dir(a)
        if not (jni / "jni.h").is_file(): raise RuntimeError("Missing jni.h in " + str(jni))
        common = ["-O2", "-std=gnu11", "-fPIC", "-fvisibility=hidden", "-I", str(d),
                  "-I", str(jni), "-I", str(jni / ("linux" if a.host_smoke else "darwin"))]
        if a.host_smoke:
            cc = [os.environ.get("CC", "cc")]
        else:
            sdk = output("xcrun", "--sdk", "iphoneos", "--show-sdk-path")
            cc = ["xcrun", "--sdk", "iphoneos", "clang"]
            common += ["-arch", "arm64", "-isysroot", sdk, "-miphoneos-version-min=" + a.min_ios]
        run(*cc, *common, *["-D" + flag for flag in MAKEFILE_FLAGS], "-c", d / "sqlite3.c", "-o", d / "sqlite3.o")
        run(*cc, *common, "-c", d / "NativeDB.c", "-o", d / "NativeDB.o")
        stage = d / "output"
        stage.mkdir()
        notices = stage / "SQLiteNotices"
        notices.mkdir()
        for name in ("LICENSE", "LICENSE.zentus", "NOTICE"):
            shutil.copyfile(src / name, notices / f"xerial-{name}.txt")
        if a.host_smoke:
            run(*cc, "-shared", "-o", stage / "libairsqlitejdbc3534.so",
                d / "NativeDB.o", d / "sqlite3.o", "-lm", "-lpthread", "-Wl,--no-undefined")
        else:
            framework = stage / "AirSQLiteJDBC.framework"
            framework.mkdir()
            binary = framework / "AirSQLiteJDBC"
            run(*cc, *common, "-dynamiclib", "-Wl,-undefined,error",
                "-Wl,-install_name,@rpath/AirSQLiteJDBC.framework/AirSQLiteJDBC",
                "-o", binary, d / "NativeDB.o", d / "sqlite3.o")
            (framework / "Info.plist").write_bytes(plistlib.dumps({
                "CFBundleDevelopmentRegion": "en", "CFBundleExecutable": "AirSQLiteJDBC",
                "CFBundleIdentifier": "com.air-devs.air.sqlitejdbc3534", "CFBundleInfoDictionaryVersion": "6.0",
                "CFBundleName": "AirSQLiteJDBC", "CFBundlePackageType": "FMWK",
                "CFBundleShortVersionString": "3.53.4", "CFBundleVersion": "3.53.4",
                "CFBundleSupportedPlatforms": ["iPhoneOS"], "MinimumOSVersion": a.min_ios,
            }))
            if output("xcrun", "lipo", "-archs", binary) != "arm64":
                raise RuntimeError("Framework binary is not thin arm64")
            if "platform IOS" not in output("xcrun", "vtool", "-show-build", binary):
                raise RuntimeError("Framework binary was not linked for iPhoneOS")
            exports = output("xcrun", "nm", "-gU", binary)
            for name in ("_JNI_OnLoad", "_JNI_OnUnload", "_Java_org_sqlite_core_NativeDB__1open_1utf8"):
                if not any(line.endswith(" " + name) for line in exports.splitlines()):
                    raise RuntimeError("Missing expected exports: " + name)
            run("codesign", "--force", "--sign", "-" if a.external_signing else a.sign_identity, framework)
            run("codesign", "--verify", "--strict", framework)
        shutil.copytree(stage, a.output)
    print(a.output)

if __name__ == "__main__":
    main()
