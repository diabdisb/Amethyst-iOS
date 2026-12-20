"""Install startup checks in the *pinned* iOS launcher's actual game entry."""
import shutil
import sys
from pathlib import Path

src = Path(sys.argv[1]) / "Natives"
path = src / "JavaLauncher.m"
text = path.read_text()

def before(anchor, code):
    global text
    if text.count(anchor) != 1:
        raise SystemExit("Expected one Java launcher anchor: " + anchor)
    text = text.replace(anchor, code + "\n" + anchor)

# When upgrading the v8 recipe remove the old (JNA-nested) agent insertion.
if "NSString *menuGuard =" in text:
    raise SystemExit("Remove the old v8 desktop-menu agent hook from the workflow first")
before('#import "JavaLauncher.h"', '#include "AirJvmPreflight.h"')
before('    PUSH_MARGV_FORMAT(@"-javaagent:%@/patchjna_agent.jar=", librariesPath);', '''    // The JNA ABI and the Cocoa menu capability are unrelated. Don't match
    // Fabric profile names: transform only the actual matching game class.
    if (!launchJar) {
        NSString *release = [javaHome stringByAppendingPathComponent:@"release"];
        int feature = AirRuntimeFeature(release.fileSystemRepresentation);
        if (feature >= 25) {
            NSString *guard = [NSBundle.mainBundle.bundlePath stringByAppendingPathComponent:@"air-desktop-menu-guard.jar"];
            NSString *hourPattern = [NSDateFormatter dateFormatFromTemplate:@"j" options:0 locale:NSLocale.currentLocale];
            if (hourPattern.length) {
                BOOL quoted = NO;
                int hourCycle = 0;
                for (NSUInteger i = 0; i < hourPattern.length; ++i) {
                    unichar c = [hourPattern characterAtIndex:i];
                    if (c == 39) quoted = !quoted;
                    else if (!quoted && (c == 'h' || c == 'K')) { hourCycle = 12; break; }
                    else if (!quoted && (c == 'H' || c == 'k')) { hourCycle = 24; break; }
                }
                if (hourCycle) PUSH_MARGV_FORMAT(@"-Dair.ios.hourCycle=%d", hourCycle);
            }
            NSString *sqliteFramework = [NSBundle.mainBundle.bundlePath stringByAppendingPathComponent:@"Frameworks/AirSQLiteJDBC.framework"];
            NSString *sqliteBinary = [sqliteFramework stringByAppendingPathComponent:@"AirSQLiteJDBC"];
            if ([fm fileExistsAtPath:sqliteBinary]) {
                PUSH_MARGV_FORMAT(@"-Dair.ios.sqlite3534.path=%@", sqliteFramework);
            }
            PUSH_MARGV_FORMAT(@"-javaagent:%@=ios", guard);
            NSLog(@"[Air iOS] Enabled desktop menu guard for Java %d", feature);
        } else if (minVersion >= 25) {
            UIKit_returnToSplitView();
            showDialog(localize(@"Error", nil), @"This profile requires Java 25 or later. Check the selected runtime and its release file.");
            return 1;
        }
    }''')
before('    init_loadCustomJvmFlags(&margc, (const char **)margv);', '    int firstManualJvmArg = margc + 1;')
before('    NSLog(@"[Init] Found JLI lib");', '    int lastManualJvmArg = margc;')
before('    NSString *mcVersionId = nil;', '''    // Compatibility only, not a HotSpot fix: keep the virtual-thread API
    // but avoid stack freeze/preemption on the affected bundled iOS build.
#if TARGET_OS_IOS
    if (!launchJar) {
        NSString *bundled = [NSBundle.mainBundle.bundlePath
            stringByAppendingPathComponent:@"java_runtimes/java-25-openjdk"];
        NSString *release = [javaHome stringByAppendingPathComponent:@"release"];
        if ([javaHome.stringByResolvingSymlinksInPath
                isEqualToString:bundled.stringByResolvingSymlinksInPath] &&
                AirRuntimeNeedsBoundThreads(release.fileSystemRepresentation) &&
                !AirHasExplicitVMContinuations(margc + 1, margv)) {
            // Upstream has already added -XX:+UnlockExperimentalVMOptions.
            PUSH_MARGV_LITERAL("-XX:-VMContinuations");
            NSLog(@"[Air iOS] Bundled Java 25.0.4: using bound virtual threads");
        }
    }
#endif''')
before('    ame99_installAppKitMenuStubs();','''    // Validate before gJvmUsedInProcess is set, without editing Preferences.
    for (int i = 1; i <= lastManualJvmArg; ++i) {
        char pathBuf[PATH_MAX];
        if (!AirMissingAgent(margv[i], pathBuf, sizeof(pathBuf))) continue;
        NSString *path = pathBuf[0] ? [NSString stringWithUTF8String:pathBuf] : nil;
        NSString *name = path.lastPathComponent ?: @"(empty or invalid path)";
        NSString *hint = i >= firstManualJvmArg
            ? @"Remove or correct its -javaagent: entry in the profile or global custom JVM arguments."
            : @"Check the installed launcher and this profile's required agent files.";
        NSString *message = [NSString stringWithFormat:@"Java could not read the agent JAR %@. %@", name, hint];
        NSLog(@"[Air iOS] %@", message);
        UIKit_returnToSplitView();
        showDialog(localize(@"Error", nil), message);
        return 1;
    }
''')
# Upstream logs the entire user-supplied argument (possibly private options).
old = 'NSLog(@"[JavaLauncher] Added custom JVM flag: %s", argv[*argc]);'
if text.count(old) != 1: raise SystemExit("custom flag log anchor changed")
text = text.replace(old, '''if ([flagStr hasPrefix:@"-javaagent:"]) NSLog(@"[JavaLauncher] Added custom Java agent");
        else ''' + old)
shutil.copyfile(Path(__file__).with_name("AirJvmPreflight.h"), src / "AirJvmPreflight.h")
path.write_text(text)
