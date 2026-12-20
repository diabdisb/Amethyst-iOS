package air.compat;

import java.io.IOException;
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassTransform;
import java.lang.classfile.CodeModel;
import java.lang.classfile.CodeTransform;
import java.lang.classfile.Instruction;
import java.lang.classfile.instruction.ConstantInstruction;
import java.lang.classfile.instruction.InvokeInstruction;
import java.lang.constant.ClassDesc;
import java.lang.constant.MethodTypeDesc;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;

final class SqliteAdapter {
    static final String TARGET = "org/sqlite/SQLiteJDBCLoader";
    private static final String FIXED_LOADER =
        "a7104837c388686359dde1dc4defc92a70538cd523aaa816647aff6b3f52a101";
    private static final String FIXED_NATIVE_DB =
        "7bc736fb8ed9b06873f00230827f7faee14561f39ed7d7dce21a1e539e40fc55";
    private static final String PATH_KEY = "org.sqlite.lib.path";
    private static final String NAME_KEY = "org.sqlite.lib.name";
    private static final String LIBRARY = "AirSQLiteJDBC";
    private static final ClassDesc SYSTEM = ClassDesc.of("java.lang.System");
    private static final ClassDesc STRING = ClassDesc.of("java.lang.String");
    private static final MethodTypeDesc PROPERTY_WITH_DEFAULT =
        MethodTypeDesc.of(STRING, STRING, STRING);

    private static String hash(byte[] bytes) throws NoSuchAlgorithmException {
        return HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(bytes));
    }

    static byte[] transform(ClassLoader loader, byte[] bytes) {
        String frameworkDir = System.getProperty("air.ios.sqlite3534.path");
        if (frameworkDir == null || System.getProperty(PATH_KEY) != null
            || System.getProperty(NAME_KEY) != null
            || !Files.isRegularFile(Path.of(frameworkDir, LIBRARY))) return null;
        if (loader == null) return null;
        try (var nativeClass = loader.getResourceAsStream("org/sqlite/core/NativeDB.class")) {
            if (!FIXED_LOADER.equals(hash(bytes)) || nativeClass == null
                || !FIXED_NATIVE_DB.equals(hash(nativeClass.readNBytes(65537)))) {
                System.err.println("[Air iOS] SQLite provider differs from bundled 3.53.4.0 ABI; leaving its loader unchanged");
                return null;
            }
        } catch (IOException | NoSuchAlgorithmException unsupported) {
            return null;
        }
        var file = ClassFile.of();
        int[] rewrites = {0};
        var output = file.transformClass(file.parse(bytes), ClassTransform.transformingMethods(
            method -> method.methodName().equalsString("loadSQLiteNativeLibrary")
                && method.methodType().equalsString("()V"),
            (builder, element) -> {
                if (!(element instanceof CodeModel oldCode)) {
                    builder.with(element);
                    return;
                }
                builder.transformCode(oldCode, CodeTransform.ofStateful(() -> new CodeTransform() {
                    private String key;
                    @Override
                    public void accept(java.lang.classfile.CodeBuilder code, java.lang.classfile.CodeElement instruction) {
                        if (key != null && instruction instanceof InvokeInstruction call
                            && call.owner().asInternalName().equals("java/lang/System")
                            && call.name().equalsString("getProperty")
                            && call.type().equalsString("(Ljava/lang/String;)Ljava/lang/String;")) {
                            code.loadConstant(PATH_KEY.equals(key) ? frameworkDir : LIBRARY);
                            code.invokestatic(SYSTEM, "getProperty", PROPERTY_WITH_DEFAULT);
                            rewrites[0]++;
                            key = null;
                            return;
                        }
                        if (instruction instanceof Instruction) key = null;
                        if (instruction instanceof ConstantInstruction constant
                            && constant.constantValue() instanceof String value
                            && (PATH_KEY.equals(value) || NAME_KEY.equals(value))) key = value;
                        code.with(instruction);
                    }
                }));
            }));
        if (rewrites[0] != 2) return null;
        System.err.println("[Air iOS] Routing SQLite JDBC 3.53.4.0 to the bundled iPhoneOS adapter");
        return output;
    }
}
