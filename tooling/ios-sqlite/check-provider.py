#!/usr/bin/env python3
"""Preflight local jar(s) for opt-in use with the pinned SQLite JNI framework."""
import argparse
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path, PurePosixPath
import sys
import zipfile

EXPECTED = {
    "org/sqlite/SQLiteJDBCLoader.class": "a7104837c388686359dde1dc4defc92a70538cd523aaa816647aff6b3f52a101",
    "org/sqlite/core/NativeDB.class": "7bc736fb8ed9b06873f00230827f7faee14561f39ed7d7dce21a1e539e40fc55",
}

def limited_read(z, info, maximum):
    if info.file_size > maximum:
        raise ValueError(f"oversized member: {info.filename}")
    with z.open(info) as stream:
        data = stream.read(maximum + 1)
        if len(data) > maximum: raise ValueError("oversized inflated member")
        return data

def inspect(z, location, matches, remaining, depth=0):
    for name in EXPECTED:
        if any(i.filename.startswith("META-INF/versions/") and i.filename.endswith("/" + name)
               for i in z.infolist()):
            raise ValueError(f"{location}: versioned JDBC override is not supported")
    entries = [i for i in z.infolist() if i.filename in EXPECTED]
    if entries:
        if len(entries) != len(EXPECTED) or {i.filename for i in entries} != EXPECTED.keys():
            raise ValueError(f"{location}: incomplete or ambiguous sqlite-jdbc classes")
        for entry in entries:
            if sha256(limited_read(z, entry, 1024 * 1024)).hexdigest() != EXPECTED[entry.filename]:
                raise ValueError(f"{location}: incompatible SQLite Java/JNI provider")
        matches.append(location)
    try:
        metadata = z.getinfo("fabric.mod.json")
    except KeyError:
        return
    manifest = json.loads(limited_read(z, metadata, 1024 * 1024))
    for nested in manifest.get("jars", []):
        name = nested["file"]
        parts = PurePosixPath(name)
        if depth >= 4 or parts.is_absolute() or ".." in parts.parts or parts.suffix != ".jar":
            raise ValueError(f"{location}: invalid or too-deep Fabric nested jar: {name}")
        info = z.getinfo(name)
        remaining[0] -= info.file_size
        if remaining[0] < 0: raise ValueError("Fabric nested jars exceeded safety budget")
        with zipfile.ZipFile(BytesIO(limited_read(z, info, 64 * 1024**2))) as inner:
            inspect(inner, location + "!/" + name, matches, remaining, depth + 1)

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("jars", nargs="+", type=Path, help="Every effective game/library/mod jar for this profile")
    args = parser.parse_args()
    try:
        matched = []
        budget = [256 * 1024**2]
        for jar in sorted({p.resolve(strict=True) for p in args.jars}):
            with zipfile.ZipFile(jar) as z:
                inspect(z, str(jar), matched, budget)
        if len(matched) != 1:
            raise ValueError(f"expected exactly one compatible unrelocated sqlite-jdbc provider; got {len(matched)}")
        print("Eligible for pinned signed SQLite framework:", matched[0])
        return 0
    except (ValueError, OSError, RuntimeError, KeyError, TypeError, zipfile.BadZipFile) as err:
        print("Do not force the framework for this profile:", err, file=sys.stderr)
        return 1

if __name__ == "__main__":
    raise SystemExit(main())
