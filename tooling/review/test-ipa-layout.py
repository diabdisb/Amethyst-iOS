from io import BytesIO
from pathlib import Path
import runpy
import stat
import warnings
import zipfile

validate = runpy.run_path(Path(__file__).with_name("check-ipa-layout.py"))["validate_ipa_layout"]
root = "Payload/Air.app"
good = {
    root + "/Info.plist": "fixture",
    root + "/Frameworks/libSDL3.dylib": "fixture",
    root + "/Frameworks/libshaderc.dylib": "fixture",
    root + "/libs/patchjna_agent.jar": "fixture",
}

def check(values, *, okay, extra=None):
    f = BytesIO()
    with zipfile.ZipFile(f, "w") as archive, warnings.catch_warnings():
        warnings.simplefilter("ignore", UserWarning)
        for k, v in values.items():
            archive.writestr(k, v)
        if extra is not None:
            archive.writestr(*extra)
    with zipfile.ZipFile(f) as archive:
        try:
            assert validate(archive) == root + "/Info.plist"
        except ValueError:
            assert not okay
        else:
            assert okay

check(good, okay=True)
for path in list(good)[1:]:
    remaining = {k: v for k,v in good.items() if k != path}
    check(remaining, okay=False, extra=("Payload/Decoy/" + path.split("/")[-1], "decoy"))
    check({**good, path:""}, okay=False)
    link = zipfile.ZipInfo(path)
    link.create_system = 3
    link.external_attr = (stat.S_IFLNK | 0o777) << 16
    check(remaining, okay=False, extra=(link,"Elsewhere"))
    check(good, okay=False, extra=(path, "duplicate"))
check(good, okay=False, extra=("Payload/Other.app/Info.plist", "fixture"))
print("PASS: expected IPA layout, wrong path/decoys, duplicates, symlinks, empty components, ambiguous app")
