/*
 * Air retains its 3.3.3 APIUtil shim in the 3.4.1 runtime. Repair only the
 * mapped-buffer compatibility wrapper in that exact mixed ABI.
 */
import java.io.*;
import java.lang.classfile.*;
import java.lang.classfile.attribute.CodeAttribute;
import java.lang.constant.*;
import java.net.*;
import java.nio.file.*;
import java.security.*;
import java.util.*;
import java.util.zip.*;

final class PatchMappedBuffer {
    static final String API = "org/lwjgl/system/APIUtil.class";
    static final String MEMORY = "org/lwjgl/system/MemoryUtil.class";
    static final String ORIGINAL_API = "2fb67bbd9e59784e62c00d109e8ff8737c889a7a705f04c613beb3e2f5088f67";
    static final String MEMORY_341 = "ce18238bbc16d498119a98c2ad690cfbbb6477704ca37b52772e912a54543cc7";
    static final ClassDesc UTIL = ClassDesc.of("org.lwjgl.system.MemoryUtil");
    static final ClassDesc BYTE_BUFFER = ClassDesc.of("java.nio.ByteBuffer");
    static final MethodTypeDesc MAPPED = MethodTypeDesc.of(BYTE_BUFFER, BYTE_BUFFER, ConstantDescs.CD_long, ConstantDescs.CD_int);
    static final MethodTypeDesc CREATE = MethodTypeDesc.of(BYTE_BUFFER, ConstantDescs.CD_long, ConstantDescs.CD_int);
    static final MethodTypeDesc ADDRESS = MethodTypeDesc.of(ConstantDescs.CD_long, BYTE_BUFFER);
    static final MethodTypeDesc CAPACITY = MethodTypeDesc.of(ConstantDescs.CD_int);

    static String hash(byte[] bytes) throws Exception {
        return HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(bytes));
    }
    static byte[] requireEntry(ZipFile jar, String path) throws IOException {
        ZipEntry e = jar.getEntry(path);
        if (e == null) throw new IOException("Archive is missing " + path);
        try (InputStream in = jar.getInputStream(e)) { return in.readAllBytes(); }
    }
    static byte[] repair(byte[] api, ClassLoader resources) throws Exception {
        if (!hash(api).equals(ORIGINAL_API)) throw new IOException("Unrecognized Air 3.3.3 APIUtil shim");
        ClassFile cf = ClassFile.of(ClassFile.ClassHierarchyResolverOption.of(
            ClassHierarchyResolver.ofResourceParsing(resources).cached()));
        ClassModel model = cf.parse(api);
        int[] matches = {0};
        byte[] next = cf.transformClass(model, ClassTransform.transformingMethods(
            m -> m.methodName().equalsString("apiGetMappedBuffer") &&
                 m.methodType().equalsString(MAPPED.descriptorString()),
            (m, e) -> {
                if (!(e instanceof CodeAttribute)) {
                    m.with(e);
                    return;
                }
                ++matches[0];
                m.withCode(c -> {
                    Label fresh = c.newLabel();
                    // Preserve the legacy overload's existing buffer-reuse semantics.
                    c.aload(0).ifnull(fresh)
                     .aload(0).invokestatic(UTIL, "memAddress", ADDRESS)
                     .lload(1).lcmp().ifne(fresh)
                     .aload(0).invokevirtual(BYTE_BUFFER, "capacity", CAPACITY)
                     .iload(3).if_icmpne(fresh)
                     .aload(0).areturn()
                     .labelBinding(fresh)
                     // The same 3.4.1 API as the non-reuse OpenGL overload:
                     // null on a zero pointer, native-order direct view otherwise.
                     .lload(1).iload(3).invokestatic(UTIL, "memByteBufferSafe", CREATE).areturn();
                });
            }
        ));
        if (matches[0] != 1 || !cf.verify(next).isEmpty()) throw new IOException("Mapped-buffer class verification failed; matches=" + matches[0] + ", " + cf.verify(next));
        return next;
    }
    static byte[] replace(ZipFile src, Path dest, ClassLoader resources) throws Exception {
        byte[] core = requireEntry(src, MEMORY);
        if (!hash(core).equals(MEMORY_341)) throw new IOException("Not the pinned Air 3.4.1 MemoryUtil; do not modify");
        byte[] api = repair(requireEntry(src, API), resources);
        try (ZipOutputStream out = new ZipOutputStream(Files.newOutputStream(dest))) {
            Set<String> names = new HashSet<>();
            for (ZipEntry entry : Collections.list(src.entries())) {
                String name = entry.getName();
                if (!names.add(name)) throw new IOException("Duplicate library entry " + name);
                if (name.matches("(?i)META-INF/[^/]+\\.(SF|RSA|DSA|EC)")) {
                    throw new IOException("Refusing to rewrite a signed Java archive");
                }
                ZipEntry copy = new ZipEntry(name);
                if (entry.getLastModifiedTime() != null) copy.setLastModifiedTime(entry.getLastModifiedTime());
                out.putNextEntry(copy);
                if (name.equals(API)) out.write(api);
                else if (!entry.isDirectory()) {
                    try (InputStream in = src.getInputStream(entry)) { in.transferTo(out); }
                }
                out.closeEntry();
            }
        }
        return api;
    }
    public static void main(String... args) throws Exception {
        if (args.length != 1) throw new IllegalArgumentException("Usage: java PatchMappedBuffer.java <staged lwjgl-341/lwjgl.jar>");
        Path bundleJar = Path.of(args[0]).toRealPath();
        Path tmp = Files.createTempFile(bundleJar.getParent(), "air-lwjgl-341-", ".jar");
        try {
            byte[] after;
            try (ZipFile src = new ZipFile(bundleJar.toFile());
                 URLClassLoader resources = new URLClassLoader(new URL[]{bundleJar.toUri().toURL()},
                                                               ClassLoader.getPlatformClassLoader())) {
                after = replace(src, tmp, resources);
            }
            Files.setPosixFilePermissions(tmp, Files.getPosixFilePermissions(bundleJar));
            Files.move(tmp, bundleJar, StandardCopyOption.ATOMIC_MOVE, StandardCopyOption.REPLACE_EXISTING);
            System.out.println("[LWJGL ABI] mapped-buffer wrapper fixed; APIUtil " + hash(after) + ", archive " + bundleJar);
        } finally {
            Files.deleteIfExists(tmp);
        }
    }
}
