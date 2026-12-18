package net.kdt.pojavlaunch;

import java.io.File;
import java.io.FileInputStream;
import java.io.IOException;
import java.io.InputStream;
import java.net.JarURLConnection;
import java.net.URISyntaxException;
import java.net.URL;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.Enumeration;

/** Select dispatch for the resolved game library, never the profile ID or loader name. */
final class AirSignedJna {
    private static final String JNA_SHA256 = "66d4f819a062a51a1d5627bffc23fac55d1677f0e0a1feba144aabdd670a64bb";
    private AirSignedJna() {}

    static void configure(ClassLoader gameParent, String bundlePath) throws IOException {
        // Only local, unambiguous JNA. Never initialize Native to discover its version:
        // <clinit> would already have tried the embedded desktop dispatch.
        Enumeration<URL> entries = gameParent.getResources("com/sun/jna/Native.class");
        File jar = null;
        while (entries.hasMoreElements()) {
            URL entry = entries.nextElement();
            if (!"jar".equals(entry.getProtocol())) return;
            URL src = ((JarURLConnection) entry.openConnection()).getJarFileURL();
            if (!"file".equals(src.getProtocol())) return;
            File candidate;
            try {
                candidate = new File(src.toURI()).getCanonicalFile();
            } catch (URISyntaxException | IllegalArgumentException e) {
                return;
            }
            if (jar != null && !jar.equals(candidate)) {
                System.out.println("[JNA] Ambiguous game JNA jars; not forcing packaged dispatch");
                return;
            }
            jar = candidate;
        }
        if (jar == null || !JNA_SHA256.equals(sha256(jar))) return;
        // BUNDLE_PATH is supplied by Natives/main.m. Use this bundle's exact Frameworks
        // directory, not an instance, caches directory, or path supplied by a modpack.
        if (bundlePath == null || !new File(bundlePath).isAbsolute()) {
            throw new IOException("Missing iOS app bundle path for JNA 5.13.0");
        }
        File frameworks = new File(bundlePath, "Frameworks");
        File dispatch = new File(frameworks, "libairjnidispatch513.dylib");
        if (!dispatch.isFile()) {
            throw new IOException("Missing packaged iOS JNA dispatch in Frameworks; reinstall the complete IPA");
        }
        System.setProperty("jna.boot.library.path", frameworks.getAbsolutePath());
        System.setProperty("jna.boot.library.name", "airjnidispatch513");
        // If signature/architecture checks reject this image, report the error; don't
        // try the system name or unpack a macOS executable into an iOS temp directory.
        System.setProperty("jna.nosys", "true");
        System.setProperty("jna.noclasspath", "true");
        System.out.println("[JNA] Selected packaged iOS dispatch for resolved JNA 5.13.0 (ABI 6.1.6)");
    }

    private static String sha256(File file) throws IOException {
        MessageDigest hash;
        try {
            hash = MessageDigest.getInstance("SHA-256");
        } catch (NoSuchAlgorithmException e) {
            throw new AssertionError(e);
        }
        try (InputStream input = new FileInputStream(file)) {
            byte[] buf = new byte[16384];
            int n;
            while ((n = input.read(buf)) != -1) hash.update(buf, 0, n);
        }
        StringBuilder hex = new StringBuilder(64);
        for (byte b : hash.digest()) {
            hex.append(Character.forDigit((b & 255) >>> 4, 16));
            hex.append(Character.forDigit(b & 15, 16));
        }
        return hex.toString();
    }
}
