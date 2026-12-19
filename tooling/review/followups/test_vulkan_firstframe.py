#!/usr/bin/env python3
"""Exercise the actual timeout classifier without UIKit or a GPU."""
from pathlib import Path
import subprocess
import sys
import tempfile

src = (Path(sys.argv[1]) / "Natives/SurfaceViewController.m").read_text()
begin = src.index("        const char *ameVerdict =")
end = src.index(";", begin) + 1
classifier = src[begin:end]
tail = src[end:src.index("    });", end)]
assert "if (!nativeVulkan && ameSwapOK > 0) {" in tail
assert "Vulkan frame delivery was not measured" in tail
with tempfile.TemporaryDirectory() as td:
    path = Path(td)
    fixture = r'''
#include <assert.h>
#include <stdbool.h>
#include <string.h>
static const char *classify(bool nativeVulkan, int ameSwapOK, int ameSwapFail) {
''' + classifier + r'''
    return ameVerdict;
}
int main(void) {
    assert(strstr(classify(true, 0, 0), "VULKAN PRESENT NOT MEASURED"));
    assert(strstr(classify(true, 1, 1), "VULKAN PRESENT NOT MEASURED"));
    assert(strstr(classify(false, 1, 0), "GL SWAP SUCCEEDED"));
    assert(strstr(classify(false, 0, 1), "GL SWAP FAILED"));
    assert(strstr(classify(false, 0, 0), "NO GL SWAP OBSERVED"));
}
'''
    (path / "test.c").write_text(fixture)
    subprocess.run(["cc", "-std=c11", "-Wall", "-Wextra", "-Werror",
                    str(path / "test.c"), "-o", str(path / "test")], check=True)
    subprocess.run([str(path / "test")], check=True)
print("First-frame evidence: OpenGL successes/failures and unmeasured Vulkan: PASS")
