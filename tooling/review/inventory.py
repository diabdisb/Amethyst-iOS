#!/usr/bin/env python3
"""Write a reproducible path inventory for the exact build recipe and pinned source.

The two checkouts remain separate. Mode, ID and path come from the pins, not the
working tree; patch-created files are enumerated separately from materialized v9.
Vendor is an ownership label, not a claim about whether a particular vendor file
is hand-authored. A count is not evidence that a file was manually examined.
"""
import argparse
from collections import Counter
import csv
import gzip
from pathlib import Path
import subprocess

RECIPE = "e3eacbe16e9ea5d59c500fdceb0bc9cb20acded3"
AIR = "76baae8bb3bd2bef1cd8a92428bfadd0ecfd0fca"
VENDOR = ("Natives/external/", "lwjgl-lib/", "ThirdParty/")
SOURCE = set(".m .mm .h .c .cc .cpp .hpp .swift .java .kt .glsl .frag .vert .comp .py .sh .js .cmake .metal".split())
BUILD = set(".gitmodules .gitignore .gitattributes Makefile CMakeLists.txt CMakePresets.json project.pbxproj crowdin.yml .editorconfig".split())
BINARY = set(".jar .dylib .a .class .car .nib .spv .so .dll .exe .o .metallib .bin .bundle .bc .xcframework .zip .gz .xz".split())
RESOURCE = set(".png .jpg .jpeg .gif .svg .ico .icns .mp3 .ogg .webp .xcassets .plist .json .strings .xcstrings .storyboard .xib .xml .yaml .yml".split())

def git(path,*args):
    return subprocess.check_output(["git","-C",path,*args])

def category(path,mode):
    p=Path(path); ext=p.suffix.lower()
    if mode=="160000": return "external_gitlink"
    if mode=="120000": return "symlink"
    if path.startswith(VENDOR): return "vendored_tree"
    if path.startswith(("backup/","ci-logs/")) or ext==".bak": return "historical_or_build_output"
    if ext in BINARY or (".framework/" in path and ext not in RESOURCE): return "binary_or_compiled"
    if path.startswith(".github/workflows/") or p.name in BUILD or ext in {".cmake",".in",".pbxproj"}: return "build_or_config"
    if ext in {".patch",".diff"}: return "patch_overlay"
    if ext in SOURCE and path not in {"Natives/jni.h","Natives/glfw_keycodes.h"}: return "first_party_source"
    if path in {"Natives/jni.h","Natives/glfw_keycodes.h"}: return "copied_headers"
    if ext in RESOURCE or "Assets.xcassets/" in path: return "data_or_resource"
    if ext in {".md",".txt",".rst"} or p.name.startswith("LICENSE"): return "documentation"
    return "other"

def cluster(path,label):
    p=Path(path); f=p.name
    if label=="external_gitlink": return "(external checkout not reviewed)"
    if label=="vendored_tree": return "/".join(p.parts[:3] if path.startswith("Natives/external/") else p.parts[:2])
    if label in {"data_or_resource","binary_or_compiled"}:
        return "/".join(p.parts[:2])
    if label in {"build_or_config","patch_overlay","historical_or_build_output","documentation"}: return label
    if path.startswith("JavaApp/"): return "Java runtime and bridge"
    if path.startswith(("Natives/customcontrols/","Natives/TouchController/","Natives/input/")) or f.startswith(("GameController","Surface","Gyro","Input")): return "Input and game surface"
    if path.startswith(("Natives/authenticator/","Natives/Account")): return "Auth and account"
    if path.startswith(("Natives/installer/","Natives/Modpack","Natives/MinecraftResource","Natives/Fabric","Natives/Forge","Natives/Version")): return "Profiles, versions, loader and pack install"
    if path.startswith(("Natives/ctxbridges/","Natives/shader","Natives/egl","Natives/spv","Natives/sdl")): return "Graphics and ABI bridges"
    if f.startswith(("Download","PLDownload","PLTask","PLMirror")): return "Download center and networking"
    if f.startswith(("ModsManager","ModService","ModUpdate","AirMod","UpdateChecker","UpdateDialog")): return "Launcher and mod updaters"
    if "terracotta" in path.lower() or f.startswith(("Multiplayer","ServerDetail")): return "Multiplayer and Terracotta"
    if path.startswith("Natives/AI/"): return "AI removed by v8 overlay"
    if path.startswith("Natives/"): return "Launcher/native cross-cutting"
    return "/".join(p.parts[:2])

def tracked(root,ref,label):
    for row in git(root,"ls-tree","-r","-z",ref).split(b"\0"):
        if not row: continue
        meta, name = row.decode().split("\t",1)
        mode, _, oid = meta.split()
        kind=category(name,mode)
        yield label, name, mode, oid, kind, cluster(name,kind)

def main():
    p=argparse.ArgumentParser()
    p.add_argument("recipe")
    p.add_argument("air")
    p.add_argument("output",type=Path)
    p.add_argument("--overlay-list",type=Path, help="NUL-delimited git diff --cached --name-status for exact v9")
    args=p.parse_args()
    rows=[*tracked(args.recipe,RECIPE,"recipe"),*tracked(args.air,AIR,"upstream")]
    with gzip.open(args.output,"wt",newline="") as out:
        w=csv.writer(out,delimiter="\t")
        w.writerow(["tree","path","mode","git_object","category","cluster"])
        w.writerows(rows)
    counts=Counter((label, cat) for label,_,_,_,cat,_ in rows)
    print("| Inventory category | Recipe | Pinned upstream |")
    print("|---|---:|---:|")
    for kind in sorted({k for _,k in counts}):
        print(f"| {kind} | {counts['recipe',kind]:,} | {counts['upstream',kind]:,} |")
    print(f"| Total | {sum(l=='recipe' for l,*_ in rows):,} | {sum(l=='upstream' for l,*_ in rows):,} |")
    if args.overlay_list:
        items=args.overlay_list.read_bytes().strip(b"\0").split(b"\0")
        # Use --no-renames to guarantee each status maps to one path.
        assert len(items)%2==0
        print("\nMaterialized overlay status:",dict(sorted(Counter(s.decode() for s in items[::2]).items())))

if __name__=="__main__":
    main()
