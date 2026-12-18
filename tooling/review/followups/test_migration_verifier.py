#!/usr/bin/env python3
"""Check normal relative-name traversal with real temporary game-dir aliases.

Runs the production Objective-C verifier through an API fixture on Darwin.
On other hosts, the source-shape checks and POSIX replay are informative only.
"""
from pathlib import Path
import os, stat, subprocess, sys, tempfile

source = Path(sys.argv[1] if len(sys.argv) > 1 else ".").resolve()
natives = source / "Natives"
this = Path(__file__).resolve().parent
code = (natives / "VersionDataMigration.m").read_text()
verify = code.split("static BOOL ameVDMVerifiedSource(", 1)[1].split("\nstatic void ameVDMApplyMtimes", 1)[0]
assert "contentsOfDirectoryAtPath:sourceDirPath error:NULL" in verify
assert "if (!names) return NO" in verify
assert "ameVDMIsHiddenRel(name)" in verify and "ameVDMSameContent(path, target)" in verify
assert "hasPrefix:" not in verify and "enumeratorAtURL:" not in verify
assert "ameVDMSafeItemPaths(src,dst)" in verify and "if (!sourceDir) return ameVDMSameContent(src,dst)" in verify

def clean_copy_matches(source, target):
    """Model the relative traversal, not Foundation or migration deletion."""
    try:
        if source.samefile(target) or not source.is_dir() or not target.is_dir():
            return False
        waiting = [Path()]
        while waiting:
            parent = waiting.pop()
            for name in os.listdir(source / parent):
                if name.startswith("."):
                    return False
                rel = parent / name
                source_kind = stat.S_IFMT((source / rel).lstat().st_mode)
                target_kind = stat.S_IFMT((target / rel).lstat().st_mode)
                if source_kind != target_kind:
                    return False
                if source_kind == stat.S_IFDIR:
                    waiting.append(rel)
                elif source_kind != stat.S_IFREG or (source / rel).read_bytes() != (target / rel).read_bytes():
                    return False
        return True
    except OSError:
        return False

with tempfile.TemporaryDirectory() as temp:
    tmp = Path(temp)
    a, b = tmp / "real source", tmp / "real target"
    u, v = tmp / "source alias", tmp / "target alias"
    record = Path("World α") / "level.dat"
    for base in (a, b):
        (base / "saves" / record.parent / "empty").mkdir(parents=True)
        (base / "saves" / record).write_bytes(b"ABCD")
    u.symlink_to(a, target_is_directory=True)
    v.symlink_to(b, target_is_directory=True)
    src, dst = u / "saves", v / "saves"
    assert clean_copy_matches(src, dst)
    assert clean_copy_matches(a / "saves", b / "saves")
    assert clean_copy_matches(src, b / "saves")
    assert not clean_copy_matches(src, a / "saves")  # same directory, differently named
    # Model an enumerator spelling an ordinary alias by its canonical path.
    assert not str((src / record).resolve()).startswith(f"{src}/")
    assert (src / record).samefile(a / "saves" / record)
    (dst / record).write_bytes(b"WXYZ")
    assert not clean_copy_matches(src, dst)
    (dst / record).write_bytes(b"ABCD")
    (dst / record.parent / "empty").rmdir()
    assert not clean_copy_matches(src, dst)
    (dst / record.parent / "empty").mkdir()
    (src / ".preferences").write_bytes(b"keep")
    assert not clean_copy_matches(src, dst)
    print("PASS ordinary alias/relative-listing model: matching, different bytes, empty directories, hidden item")

    if sys.platform != "darwin":
        print("SKIP Foundation migration fixture (requires macOS)")
    else:
        test = tmp / "migration-aliases"
        subprocess.run(["xcrun","--sdk","macosx","clang","-fobjc-arc","-framework","Foundation",
                        "-I",str(natives), str(natives / "VersionDataMigration.m"),
                        str(this / "test-migration-aliases.m"), "-o", str(test)],check=True)
        subprocess.run([str(test)],check=True,timeout=20)

