#!/usr/bin/env python3
"""Exercise the actual SDL window selector and queue policy without UIKit/iOS."""
from pathlib import Path
import subprocess as sp
import sys
import tempfile

root = Path(sys.argv[1])
sdl, surface, egl = [
    (root / f"Natives/{p}.m").read_text()
    for p in ("sdl3_hook", "SurfaceViewController", "egl_bridge")
]

def func(s, sig):
    start = s.index(sig)
    return s[start:s.index("\n}", start)+2]

def build(code):
    with tempfile.TemporaryDirectory() as d:
        path = Path(d)
        (path/"test.c").write_text(code)
        sp.run(["cc", "-std=c11", "-Wall", "-Wextra", "-Werror",
                str(path/"test.c"), "-o", str(path/"test")], check=True)
        sp.run([str(path/"test")], check=True)

preamble = """#include <assert.h>
#include <stdbool.h>
#include <stdint.h>
#include <stddef.h>
#include <stdatomic.h>
#define NSLog(...) ((void)0)
#define NSDebugLog(...) ((void)0)
#define NO false
"""
for sig in ("BOOL Amethyst_MakeSDLRenderTransparent(void) {",
            "BOOL Amethyst_EnforceSDL3Presentation(void) {",
            "BOOL Amethyst_RestoreGameSurfaceVisibility(void) {"):
    assert func(surface,sig).splitlines()[1:4].count("    if (ame_sdlVulkanWindowActive()) return NO;") == 1
pol = func(egl, "static void ame_enforceRenderLayerInvariants(void) {")
assert pol.count("if (ame_sdlVulkanWindowActive()) return;") == 2
assert pol.index("dispatch_async") < pol.rindex("if (ame_sdlVulkanWindowActive()) return;") < pol.index("gs.hidden = NO;")
create = func(sdl, "static void *ame_SDL_CreateWindow(const char *title, int w, int h, uint32_t flags) {")
assert create.index("ame_noteVulkanWindowFlags(wnd, flags);") > create.index("ame_real_CreateWindow(title")
create_prop = func(sdl, "static void *ame_SDL_CreateWindowWithProperties(uint32_t props) {")
assert create_prop.index("ame_noteVulkanWindowFlags(wnd, pflags);") > create_prop.index("ame_real_CreateWindowWithProperties(props)")
assert '"SDL.window.create.vulkan"' in create_prop
destroy = func(sdl, "static void ame_SDL_DestroyWindow(void *window) {")
assert destroy.index("return;") < destroy.index("ame_forgetVulkanWindow(window);") < destroy.index("ame_real_DestroyWindow(window)")
select = sdl[sdl.index("#define AME_SDL_WINDOW_VULKAN"):sdl.index("// —— Vulkan 路径：把")]
clear = func(sdl, "static void ame_clearVulkanPathForGl(void) {")
show = func(sdl, "static bool ame_SDL_ShowWindow(void *window) {")
show_callback = show[show.index("        r = ame_real_ShowWindow(window);"):show.index("\n    };")]
real_guard = func(surface,"BOOL Amethyst_EnforceSDL3Presentation(void) {")
guard = real_guard[real_guard.index("    if (ame_sdlVulkanWindowActive()) return NO;"):].splitlines()[0]

build(preamble+select+clear+r"""
static bool show_succeeds;
static uint64_t reported_flags;
static unsigned performed_host_repairs;
typedef uint64_t (*ame_fn_SDL_GetWindowFlags)(void *);
static bool ame_real_ShowWindow(void *p) { assert(p); return show_succeeds; }
static uint64_t get_flags(void *p) { assert(p); return reported_flags; }
static ame_fn_SDL_GetWindowFlags ame_real_GetWindowFlags = NULL;
static void *ame_real_dlsym(const char *name) { assert(name); return (void *)get_flags; }
static bool Amethyst_EnforceSDL3Presentation(void) {
"""+guard+r"""
    performed_host_repairs++;
    return true;
}
static void show(void *window) {
    bool r;
"""+show_callback+r"""
}
int main(void) {
    int w1, w2, gl;
    assert(!ame_sdlVulkanWindowActive());
    ame_noteVulkanWindowFlags(NULL, AME_SDL_WINDOW_VULKAN);  /* failed create */
    assert(!ame_sdlVulkanWindowActive());
    show_succeeds = false;
    reported_flags=AME_SDL_WINDOW_VULKAN;
    show(&w1);
    assert(!ame_sdlVulkanWindowActive() && performed_host_repairs == 0);

    show_succeeds = true;
    reported_flags=UINT64_C(0x100000002); /* GL/OpenGL and an unrelated high bit */
    show(&gl);
    assert(!ame_sdlVulkanWindowActive() && performed_host_repairs == 1);

    reported_flags=AME_SDL_WINDOW_VULKAN|UINT64_C(0x100000000);
    show(&w1); /* Flags obtained from the real returned/shown SDL window. */
    assert(ame_sdlVulkanWindowActive() && performed_host_repairs == 1);
    ame_forgetVulkanWindow(&gl);
    assert(ame_sdlVulkanWindowActive());
    ame_noteVulkanWindowFlags(&w2,AME_SDL_WINDOW_VULKAN);
    ame_forgetVulkanWindow(&w1);
    assert(ame_sdlVulkanWindowActive());
    ame_forgetVulkanWindow(&w2);
    assert(!ame_sdlVulkanWindowActive());

    ame_noteVulkanWindowFlags(&w1,AME_SDL_WINDOW_VULKAN);
    ame_clearVulkanPathForGl();
    assert(!ame_sdlVulkanWindowActive() && Amethyst_EnforceSDL3Presentation());
    assert(performed_host_repairs == 2);
}
""")
print("SDL native Vulkan keeps its own presentation; failed show, GL, fallback, destroy: PASS")

if "--coalesced" not in sys.argv[2:]:
    sys.exit(0)
fit=func(sdl,"static void ame_applyLauncherResolutionToSDLLayer(void) {")
head=fit[:fit.index("    int tw")]
assert head.count("""        dispatch_async(dispatch_get_main_queue(), ^{
            ame_applyLauncherResolutionToSDLLayer();
            atomic_flag_clear(&pending);
        });""")==1
head=head.replace("![NSThread isMainThread]","!on_main").replace(
    """        dispatch_async(dispatch_get_main_queue(), ^{
            ame_applyLauncherResolutionToSDLLayer();
            atomic_flag_clear(&pending);
        });""","        enqueue(&pending);")
assert 'fabs(cur.width - (CGFloat)tw) <= 2.0 && fabs(cur.height - (CGFloat)th) <= 2.0' in fit
assert '[layer setValue:[NSValue valueWithCGSize:CGSizeMake((CGFloat)tw, (CGFloat)th)]' in fit
assert fit.count("atomic_store(&budget, 0);")==2

build(preamble+r"""
static bool on_main, vk, geometry_ready;
static unsigned submitted, checked;
static atomic_flag *queued;
static void enqueue(atomic_flag *gate) { assert(!queued); queued=gate; submitted++; }
static bool ame_sdlVulkanWindowActive(void) { return vk; }
"""+head+r"""
    checked++;
    if (geometry_ready) atomic_store(&budget,0);
}
static void run_main(void) {
    assert(queued);
    on_main=true;
    ame_applyLauncherResolutionToSDLLayer();
    atomic_flag_clear(queued);
    queued=NULL;
    on_main=false;
}
int main(void) {
    ame_applyLauncherResolutionToSDLLayer();
    assert(!queued);
    vk=true;
    for (unsigned i=0;i<1000;i++) ame_applyLauncherResolutionToSDLLayer();
    assert(queued && submitted==1 && checked==0);
    run_main();
    assert(submitted==1 && checked==1);
    ame_applyLauncherResolutionToSDLLayer();
    assert(queued && submitted==2);
    vk=false;
    run_main();
    assert(checked==1);
    vk=true; geometry_ready=true;
    ame_applyLauncherResolutionToSDLLayer();
    run_main();
    for (unsigned i=0;i<1000;i++) ame_applyLauncherResolutionToSDLLayer();
    assert(!queued && checked==2 && submitted==3);
}
""")
print("Vulkan resolution polling coalesces 1000 redundant queue requests; retries, route changes and completion remain correct: PASS")
