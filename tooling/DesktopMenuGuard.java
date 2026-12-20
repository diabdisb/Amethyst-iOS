package air.compat;

import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassTransform;
import java.lang.classfile.CodeModel;
import java.lang.classfile.MethodModel;
import java.lang.classfile.instruction.InvokeInstruction;
import java.text.DateFormat;
import java.text.SimpleDateFormat;
import java.util.Locale;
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

    private static final String SKY_CLOCK = "de/hysky/skyblocker/compatibility/MacCompatibility";
    private static final String COCOA_CLIENT = "ca/weblite/objc/Client";

    private static boolean needsMobileClock(MethodModel method) {
        return method.flags().has(AccessFlag.STATIC)
            && method.methodName().equalsString("is12HourClock")
            && method.methodType().equalsString("()Z")
            && method.code().stream().flatMap(code -> code.elementStream())
                .filter(InvokeInstruction.class::isInstance)
                .map(InvokeInstruction.class::cast)
                .anyMatch(call -> call.owner().asInternalName().equals(COCOA_CLIENT)
                    && call.name().equalsString("send"));
    }

    // Read the actual iOS clock preference when supplied by UIKit. Older
    // native builds can still use the installed Java locale's time pattern.
    private static boolean prefer12HourClock() {
        var cycle = System.getProperty("air.ios.hourCycle", "");
        if ("12".equals(cycle)) return true;
        if ("24".equals(cycle)) return false;
        var time = DateFormat.getTimeInstance(DateFormat.SHORT, Locale.getDefault(Locale.Category.FORMAT));
        if (!(time instanceof SimpleDateFormat simple)) return false;
        boolean quoted = false;
        for (char c : simple.toPattern().toCharArray()) {
            if (c == '\'') quoted = !quoted;
            if (!quoted && (c == 'h' || c == 'K' || c == 'a')) return true;
        }
        return false;
    }

    public static void premain(String args, Instrumentation instrumentation) {
        if (!"ios".equals(args)) return;
        instrumentation.addTransformer(new ClassFileTransformer() {
            @Override
            public byte[] transform(ClassLoader loader, String name, Class<?> previous,
                                    ProtectionDomain domain, byte[] bytes) {
                if (previous != null) return null;
                if (SqliteAdapter.TARGET.equals(name)) return SqliteAdapter.transform(loader, bytes);
                if (!TARGET.equals(name) && !SKY_CLOCK.equals(name)) return null;
                boolean isClock = SKY_CLOCK.equals(name);
                var file = ClassFile.of();
                var input = file.parse(bytes);
                java.util.function.Predicate<java.lang.classfile.MethodModel> match =
                    isClock ? DesktopMenuGuard::needsMobileClock : method -> method.flags().has(AccessFlag.STATIC)
                        && method.code().isPresent()
                        && method.methodType().stringValue().equals(
                            DESKTOP_MENU_METHODS.get(method.methodName().stringValue()));
                long matches = input.methods().stream().filter(match).count();
                if (matches == 0) return null;
                if (isClock && matches != 1) return null;
                boolean twelve = isClock && prefer12HourClock();
                var output = file.transformClass(input, ClassTransform.transformingMethods(match,
                    (builder, element) -> {
                        if (element instanceof CodeModel) builder.withCode(code -> {
                            if (isClock) code.loadConstant(twelve ? 1 : 0).ireturn();
                            else code.return_();
                        });
                        else builder.with(element);
                    }));
                if (isClock) System.err.println("[Air iOS] Skyblocker clock uses the mobile "
                    + (twelve ? "12-hour" : "24-hour") + " preference without Cocoa bridge");
                else System.err.println("[Air iOS] Disabled " + matches + " macOS desktop-menu method(s) in " + name);
                return output;
            }
        });
    }
}
