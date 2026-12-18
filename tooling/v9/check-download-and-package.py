"""Checks on the patched pinned tree; no network, Xcode or real game assets."""
import argparse
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import zipfile


def check_stage_contract(root):
    # This is a source contract, not a simulator or an Apple KVO runtime test.
    src = (root / "Natives/MinecraftResourceDownloadTask.m").read_text()
    observer = src.split("- (void)observeValueForKeyPath:", 1)[1].split("- (void)removeProgressObserver", 1)[0]
    assert "speed:speed" in observer and "estimatedTimeRemaining:eta" in observer, "task-wide speed must remain"
    assert not re.search(r"stageAtIndex:\w+\s+rate:speed", observer), "fractionCompleted must not send task-wide rates to stages"
    for stage in ("Libraries", "Assets"):
        assert re.search(r"stageAtIndex:kMCStageIndex" + stage + r"\s+fileCount:", src)
    ui = (root / "Natives/PLTaskProgressViewController.m").read_text()
    assert "DownloadTaskResourceTypeMinecraft ? 0.0 : stage.rateBytesPerSec" in ui
    assert "return task.speed;" in ui


def check_package(root):
    src = (root / "Makefile").read_text()
    # Use the exact maintained package target and macro; stub only the expensive
    # iPhone payload prerequisite with a tiny already-staged fake application.
    macro = re.search(r"(?ms)^METHOD_PACKAGE\s*=.*?\n\n", src).group(0)
    target = re.search(r"(?ms)^(?:PACKAGE_RUNTIME_ZIP \?= 1\n)?package: payload\n.*?\n\n", src).group(0)
    maker = shutil.which("gmake") or shutil.which("make")
    with tempfile.TemporaryDirectory() as temp:
        wd = Path(temp)
        outputs = wd / "out"
        app = "Payload/AngelAuraAmethyst.app/"
        vm = "java_runtimes/java-25-openjdk/lib/server/libjvm.dylib"
        for name in (app + vm, vm):
            fp = outputs / name
            fp.parent.mkdir(parents=True, exist_ok=True)
            fp.write_bytes(b"fixture-runtime")
        (outputs / app / "fixture-link").symlink_to("java_runtimes")
        (wd / "Makefile").write_text("SHELL := /bin/bash\nOUTPUTDIR := $(CURDIR)/out\nVERSION := fixture\nPLATFORM_NAME := ios\nSLIMMED_ONLY := 0\nSLIMMED := 0\nTEAMID := -1\npayload:; @:\n" + macro + target)

        def run(*options, ok=True, env=None):
            p = subprocess.run([maker, "-s", "package", *options], cwd=wd, env=env,
                               stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
            assert (p.returncode == 0) == ok, (p.returncode, options, p.stdout)

        run()
        ipa = outputs / "com.air-devs.air-fixture-ios.ipa"
        extra = outputs / "java_runtimes.zip"
        with zipfile.ZipFile(extra) as z:
            assert z.read(vm) == b"fixture-runtime"
        def inventory():
            with zipfile.ZipFile(ipa) as z:
                assert z.testzip() is None
                assert z.read(app + vm) == b"fixture-runtime"
                return {e.filename: (e.external_attr, z.read(e)) for e in z.infolist()}
        before = inventory()
        ipa.unlink()
        extra.unlink()
        run("PACKAGE_RUNTIME_ZIP=0")
        assert inventory() == before and not extra.exists(), "IPA changed or unused archive was produced"

        # Ensure an archiver error makes the entire make target fail.
        binaries = wd / "bin"
        binaries.mkdir()
        (binaries / "zip").write_text("#!/bin/sh\nexit 42\n")
        (binaries / "zip").chmod(0o755)
        run("PACKAGE_RUNTIME_ZIP=0", ok=False, env=dict(os.environ, PATH=str(binaries) + os.pathsep + os.environ["PATH"]))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("air_tree", type=Path)
    p.add_argument("--only", choices=["stage", "package"])
    args = p.parse_args()
    if args.only != "package":
        check_stage_contract(args.air_tree)
        print("PASS: download observer source contract (task rate + per-stage counts)")
    if args.only != "stage":
        check_package(args.air_tree)
        print("PASS: default archives, IPA-only inventory/permissions, ZIP failure propagation")
