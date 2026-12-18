"""Portable structural checks; macOS signature/architecture checks stay in CI."""
from collections import Counter
import stat

def validate_ipa_layout(ipa):
    entries = ipa.infolist()
    counts = Counter(e.filename for e in entries)
    duplicate = next((name for name, count in counts.items() if count > 1), None)
    if duplicate is not None:
        raise ValueError(f"Duplicate IPA entry: {duplicate}")
    root = [n for n in counts if n.startswith("Payload/") and n.count("/") == 2 and n.endswith("/Info.plist")]
    if len(root) != 1 or not root[0].split("/")[1].endswith(".app"):
        raise ValueError(f"Expected a single application Info.plist, got {root}")
    app = root[0].rsplit("/", 1)[0]
    for suffix in ("Frameworks/libSDL3.dylib", "Frameworks/libshaderc.dylib", "libs/patchjna_agent.jar"):
        p = f"{app}/{suffix}"
        if p not in counts:
            raise ValueError(f"Missing package component at expected path: {p}")
        z = ipa.getinfo(p)
        mode = z.external_attr >> 16
        if not z.file_size or (stat.S_IFMT(mode) and not stat.S_ISREG(mode)):
            raise ValueError(f"Expected a nonempty regular package component: {p}")
    return root[0]
