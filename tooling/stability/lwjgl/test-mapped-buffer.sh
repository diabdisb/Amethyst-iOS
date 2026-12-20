#!/usr/bin/env bash
# Host test through the actual 3.4.1 Java GL30C binding and MemoryUtil. A tiny
# JNI shim returns an owned test pointer, so no GPU or iOS is needed.
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
reference="$(cd "$(dirname "$1")" && pwd)/$(basename "$1")"
jdk="${JAVA_HOME:?point JAVA_HOME at a complete JDK 25}"
temp="$(mktemp -d)"
trap 'rm -rf "$temp"' EXIT
cp "$reference" "$temp/patched.jar"
mkdir -p "$temp/src/org/lwjgl/system" "$temp/src/org/lwjgl/opengl" "$temp/classes"
cat >"$temp/src/org/lwjgl/system/Library.java" <<'JAVA'
package org.lwjgl.system;
public class Library { public static void initialize() {} }
JAVA
cat >"$temp/src/org/lwjgl/opengl/GL.java" <<'JAVA'
package org.lwjgl.opengl;
public class GL { public static void initialize() {} }
JAVA
cat >"$temp/src/MapSmoke.java" <<'JAVA'
import java.nio.*;
import org.lwjgl.opengl.GL30C;
import org.lwjgl.system.MemoryUtil;

public final class MapSmoke {
    private static void require(boolean condition, String name) {
        if (!condition) throw new AssertionError(name);
    }
    public static void main(String[] args) {
        System.load(args[0]);
        ByteBuffer allocated = ByteBuffer.allocateDirect(32).order(ByteOrder.nativeOrder());
        long address = MemoryUtil.memAddress(allocated);
        // Even before patching, a failed native map returns null and a
        // matching old view is reused without resolving the missing method.
        require(GL30C.glMapBufferRange(0, 0, 32, 0, allocated) == null, "null");
        require(GL30C.glMapBufferRange(0, address, 32, 0, allocated) == allocated, "reuse");
        ByteBuffer plain = GL30C.glMapBufferRange(0, address, 32, 0);
        require(plain.isDirect() && plain.capacity() == 32, "ordinary mapping overload");
        ByteBuffer view;
        try {
            view = GL30C.glMapBufferRange(0, address, 32, 0, null);
        } catch (NoSuchMethodError e) {
            if ("baseline".equals(args[1]) && e.getMessage().contains("MemoryUtil.wrap")) {
                System.out.println("BASELINE: reproduced MemoryUtil.wrap NoSuchMethodError from actual GL30C");
                return;
            }
            throw e;
        }
        require("fixed".equals(args[1]), "baseline no longer reproduces");
        require(view.isDirect() && view.capacity() == 32 && view.limit() == 32 && view.position() == 0, "view metadata");
        require(view.order() == ByteOrder.nativeOrder(), "native byte order");
        require(MemoryUtil.memAddress(view) == address, "view must alias returned native address");
        view.putInt(0, 0x12345678);
        require(allocated.getInt(0) == 0x12345678, "mapped writes must reach backing memory");
        ByteBuffer shorter = GL30C.glMapBufferRange(0, address, 16, 0, view);
        require(shorter != view && shorter.capacity() == 16, "length mismatch must create a view");
        ByteBuffer offset = GL30C.glMapBufferRange(0, address + 4, 16, 0, shorter);
        require(offset != shorter && offset.capacity() == 16 && MemoryUtil.memAddress(offset) == address + 4,
                "address mismatch must create a view");
        require(GL30C.glMapBufferRange(0, address + 4, 16, 0, offset) == offset, "repeated mapping must reuse");
        java.lang.ref.Reference.reachabilityFence(allocated);
        System.out.println("PASS: Java GL30C map-range path: null and matching reuse, direct/native-order alias, then length and offset changes");
    }
}
JAVA
cat >"$temp/map.c" <<'C'
#include <jni.h>
#include <stdint.h>
/* Java's MemoryUtil queries primitive ABI/allocator metadata at class init.
 * Allocator entrypoints are unused: the fixture owns a ByteBuffer, and the
 * mapping must not allocate or free the memory it wraps. */
JNIEXPORT jint JNICALL Java_org_lwjgl_system_MemoryAccessJNI_getPointerSize(JNIEnv *e, jclass c) {
    (void)e; (void)c; return (jint)sizeof(void *);
}
#define UNUSED_ALLOCATOR(name) \
JNIEXPORT jlong JNICALL Java_org_lwjgl_system_MemoryAccessJNI_##name(JNIEnv *e, jclass c) { \
    (void)e; (void)c; return 0; \
}
UNUSED_ALLOCATOR(malloc)
UNUSED_ALLOCATOR(calloc)
UNUSED_ALLOCATOR(realloc)
UNUSED_ALLOCATOR(free)
UNUSED_ALLOCATOR(aligned_1alloc)
UNUSED_ALLOCATOR(aligned_1free)
JNIEXPORT jobject JNICALL Java_org_lwjgl_system_jni_JNINativeInterface_nNewDirectByteBuffer(
        JNIEnv *env, jclass cls, jlong address, jlong size) {
    (void)cls;
    return (*env)->NewDirectByteBuffer(env, (void *)(uintptr_t)address, size);
}
JNIEXPORT jlong JNICALL Java_org_lwjgl_opengl_GL30C_nglMapBufferRange(
        JNIEnv *env, jclass cls, jint target, jlong offset, jlong length, jint flags) {
    (void)env; (void)cls; (void)target; (void)length; (void)flags;
    return offset; /* Test only: Java passes a valid live host direct-buffer address. */
}
C
case "$(uname -s)" in
  Darwin) include=darwin; link=-dynamiclib; lib="$temp/MapSmoke.dylib";;
  Linux) include=linux; link=-shared; lib="$temp/MapSmoke.so";;
  *) echo 'Smoke supports Darwin or Linux' >&2; exit 2;;
esac
"${CC:-cc}" "$link" -fPIC -I"$jdk/include" -I"$jdk/include/$include" "$temp/map.c" -o "$lib"
"$jdk/bin/javac" -cp "$reference" -d "$temp/classes" "$temp/src/MapSmoke.java" "$temp/src/org/lwjgl/system/Library.java" "$temp/src/org/lwjgl/opengl/GL.java"
"$jdk/bin/java" --enable-native-access=ALL-UNNAMED -Xverify:all -cp "$temp/classes:$reference" MapSmoke "$lib" baseline
"$jdk/bin/java" "$here/PatchMappedBuffer.java" "$temp/patched.jar"
"$jdk/bin/java" --enable-native-access=ALL-UNNAMED -Xverify:all -cp "$temp/classes:$temp/patched.jar" MapSmoke "$lib" fixed
python3 - "$reference" "$temp/patched.jar" <<'PY'
import sys, zipfile
with zipfile.ZipFile(sys.argv[1]) as original, zipfile.ZipFile(sys.argv[2]) as fixed:
    assert original.namelist() == fixed.namelist(), 'archive paths changed'
    delta = [p for p in original.namelist() if original.read(p) != fixed.read(p)]
    assert delta == ['org/lwjgl/system/APIUtil.class'], delta
    print('PASS: only the APIUtil class changed in the archive')
PY
