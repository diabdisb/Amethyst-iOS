"""Install the selector in the actual game classpath assembly, before compilation."""
import shutil
import sys
from pathlib import Path

src = Path(sys.argv[1])
pkg = src / "JavaApp/src/launcher/net/kdt/pojavlaunch"
tools = pkg / "Tools.java"

def once(s, old, new):
    if s.count(old) != 1:
        raise SystemExit("Expected exactly one source anchor: " + old)
    return s.replace(old, new)

java = once(tools.read_text(), '        Class<?> clazz = loader.loadClass(versionInfo.mainClass);',
    '        AirSignedJna.configure(loader, DIR_BUNDLE);\n        Class<?> clazz = loader.loadClass(versionInfo.mainClass);')
shutil.copyfile(Path(__file__).with_name("AirSignedJna.java"), pkg / "AirSignedJna.java")
tools.write_text(java)
