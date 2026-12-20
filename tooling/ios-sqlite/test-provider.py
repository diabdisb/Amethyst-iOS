#!/usr/bin/env python3
"""Test preflight against a stock driver and synthetic normal/nested Fabric packaging."""
from pathlib import Path
import subprocess
import sys
import tempfile
import zipfile

jar = Path(sys.argv[1]).resolve()
preflight = Path(__file__).with_name("check-provider.py")

def check(expected, *jars):
    r = subprocess.run([sys.executable, str(preflight), *map(str,jars)], capture_output=True, text=True)
    if r.returncode != expected:
        raise AssertionError((jars, expected, r.returncode, r.stdout, r.stderr))
    print((r.stdout or r.stderr).strip())

with tempfile.TemporaryDirectory() as work:
    d = Path(work)
    nested = d / "fabric-nested.jar"
    with zipfile.ZipFile(nested, "w") as z:
        z.writestr("fabric.mod.json", '{"jars":[{"file":"META-INF/jars/embedded.jar"}]}')
        z.write(jar, "META-INF/jars/embedded.jar")
    wrong = d / "wrong.jar"
    with zipfile.ZipFile(wrong, "w") as z:
        z.writestr("org/sqlite/SQLiteJDBCLoader.class", b"wrong")
        z.writestr("org/sqlite/core/NativeDB.class", b"wrong")
    no_provider = d / "unrelated.jar"
    with zipfile.ZipFile(no_provider, "w") as z:
        z.writestr("fabric.mod.json", "{}")
    check(0, jar)
    check(0, nested, no_provider)
    check(1, nested, jar)
    check(1, wrong, jar)
    check(1, no_provider)
