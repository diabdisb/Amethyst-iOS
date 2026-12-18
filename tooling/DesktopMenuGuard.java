package air.compat;

import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassTransform;
import java.lang.classfile.CodeModel;
import java.lang.instrument.ClassFileTransformer;
import java.lang.instrument.Instrumentation;
import java.lang.reflect.AccessFlag;
import java.security.ProtectionDomain;
import java.util.Map;

public final class DesktopMenuGuard {
    private static final String TARGET = "com/mojang/blaze3d/platform/MacosUtil";
    private static final Map<String, String> DESKTOP_MENU_METHODS = Map.of(
        "disableCloseWindowMenuItem", "()V",
        "setCtrlClickEmulatesRightClick", "(Z)V",
        "setFullscreenMenuVisibility", "(Z)V");

    public static void premain(String args, Instrumentation instrumentation) {
        if (!"ios".equals(args)) return;
        instrumentation.addTransformer(new ClassFileTransformer() {
            @Override
            public byte[] transform(ClassLoader loader, String name, Class<?> previous,
                                    ProtectionDomain domain, byte[] bytes) {
                if (previous != null || !TARGET.equals(name)) return null;
                var file = ClassFile.of();
                var input = file.parse(bytes);
                java.util.function.Predicate<java.lang.classfile.MethodModel> match =
                    method -> method.flags().has(AccessFlag.STATIC)
                        && method.code().isPresent()
                        && method.methodType().stringValue().equals(
                            DESKTOP_MENU_METHODS.get(method.methodName().stringValue()));
                long matches = input.methods().stream().filter(match).count();
                if (matches == 0) return null;
                var output = file.transformClass(input, ClassTransform.transformingMethods(match,
                    (builder, element) -> {
                        if (element instanceof CodeModel) builder.withCode(code -> code.return_());
                        else builder.with(element);
                    }));
                System.err.println("[Air iOS] Disabled " + matches + " macOS desktop-menu method(s) in " + name);
                return output;
            }
        });
    }
}
