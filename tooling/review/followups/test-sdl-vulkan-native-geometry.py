#!/usr/bin/env python3
"""Exercise the actual Vulkan creation, pixel query and event-poll entry points (no UIKit)."""
from pathlib import Path
import subprocess as sp
import tempfile
import sys
arg = Path(sys.argv[1])
s = (arg if arg.is_file() else arg / "Natives/sdl3_hook.m").read_text()
def fn(start):
    a=s.index(start)
    return s[a:s.index("\n}",a)+2]
create=fn("static void *ame_SDL_CreateWindow(const char *title, int w, int h, uint64_t flags) {")
# The only ObjC block in CreateWindow logs once. Host stubs leave its behavior unchanged.
cstart=create.index("    static dispatch_once_t ameSdlPathLogged;")
cend=create.index("    ame_forceEglProfileEs();",cstart)
create=create[:cstart]+create[cend:]
query=fn("static bool ame_SDL_GetWindowSizeInPixels(void *window, int *w, int *h) {")
# Exercise both sides of the actual UIKit main check with a deterministic dispatcher.
assert query.count("dispatch_sync(dispatch_get_main_queue(), ^{")==1
assert query.count("[NSThread isMainThread]")==1
query=query.replace("__block bool","bool").replace("[NSThread isMainThread]","on_main").replace(
    "dispatch_sync(dispatch_get_main_queue(), ^{", "enter_main(); {").replace(
    "        });", "        } leave_main();")
logical=fn("static bool ame_SDL_GetWindowSize(void *window, int *w, int *h) {")
# Exercise both sides of the actual UIKit main check with a deterministic dispatcher.
assert logical.count("dispatch_sync(dispatch_get_main_queue(), ^{")==1
assert logical.count("[NSThread isMainThread]")==1
logical=logical.replace("__block bool","bool").replace("[NSThread isMainThread]","on_main").replace(
    "dispatch_sync(dispatch_get_main_queue(), ^{", "enter_main(); {").replace(
    "        });", "        } leave_main();")
event=fn("static void ame_rewriteWindowSizeEvent(void *event) {")
poll=fn("static bool ame_SDL_PollEvent(void *event) {")
select=fn("static bool ame_sdlNativeVulkanWindow(void *window) {")
density=fn("static uint64_t ame_sdlCreateDensityFlags(uint64_t flags, float requestedScale) {")
assert "ame_applyLauncherResolutionToSDLLayer" not in s
assert 'forKey:@"drawableSize"' not in s
c=r"""
#include <assert.h>
#include <stdbool.h>
#include <stdint.h>
#include <stddef.h>
#include <string.h>
#include <stdatomic.h>
#define NSDebugLog(...) ((void)0)
#define AME_SIZE_LOG(...) ((void)0)
#define AME_SDL_WINDOW_VULKAN UINT64_C(0x10000000)
#define AME_SDL_EVENT_WINDOW_RESIZED 0x206
#define AME_SDL_EVENT_WINDOW_PIXEL_SIZE_CHANGED 0x207
#define AME_SDL_EVENT_WINDOW_METAL_VIEW_RESIZED 0x208
typedef union { struct { uint32_t type,windowID; int32_t data1,data2; } window; } ame_SDL_Event;
static int gl,wnd,observed_pixel_w,observed_pixel_h,launcher_queries;
static bool real_pixels(bool ok, int *w,int *h){
    if (!ok) return false;
    if(w) *w=observed_pixel_w;
    if(h) *h=observed_pixel_h;
    return true;
}
static bool native_ok=true, on_main, invalidate_during_handoff;
static void enter_main(void);
static void leave_main(void);
static bool pixel_query(void *window,int *w,int *h){assert(on_main && window==&wnd);return real_pixels(native_ok,w,h);}
static bool logical_query(void *window,int *w,int *h){assert(on_main && window==&wnd);if(w)*w=956;if(h)*h=440;return true;}
static bool (*ame_real_GetWindowSize)(void *,int *,int *)=logical_query;
static bool (*ame_real_GetWindowSizeInPixels)(void *,int *,int *)=pixel_query;
static bool ame_launcherPixelSize(int *w,int *h){++launcher_queries;*w=2868;*h=1320;return true;}
static bool ame_eglSurfacePixelSize(int *w,int *h){(void)w;(void)h;assert(0);return false;}
static bool ame_screenFallbackPixelSize(int *w,int *h){(void)w;(void)h;assert(0);return false;}
static _Atomic(void *) ame_vulkanWindow;
static int handoffs;
static void enter_main(void){assert(!on_main);++handoffs;on_main=true;if(invalidate_during_handoff)atomic_store(&ame_vulkanWindow,NULL);}
static void leave_main(void){assert(on_main);on_main=false;}
static int ame_eventRewriteLogBudget=0;
static bool ame_sdlVulkanWindowActive(void) {return atomic_load(&ame_vulkanWindow)!=NULL;}
static float resolutionScale;
static uint64_t observed_flags;
static bool create_ok=true;
static void *real_create(const char *title,int w,int h,uint64_t flags){
    (void)title;(void)w;(void)h;observed_flags=flags;
    if(!create_ok)return NULL;
    return (flags & AME_SDL_WINDOW_VULKAN) ? &wnd : &gl;
}
static void *(*ame_real_CreateWindow)(const char*,int,int,uint64_t)=real_create;
static void ame_noteVulkanWindowFlags(void *window,uint64_t flags){
    if(window && (flags&AME_SDL_WINDOW_VULKAN)) atomic_store(&ame_vulkanWindow,window);
}
static void ame_forceEglProfileEs(void){}
static bool ame_shouldReusePrimaryWindow(void){return false;}
static void *ame_primaryWindow;
static unsigned ame_primaryWindowRefs;
static int ame_primaryWindowW,ame_primaryWindowH;
static void ame_syncReusedWindowSize(void *p,int w,int h,bool post){(void)p;(void)w;(void)h;(void)post;assert(0);}
typedef bool (*ame_fn_SDL_PollEvent)(void *);
static ame_SDL_Event queued;
static int pending;
static bool native_poll(void *event){if(!pending)return false;--pending;*(ame_SDL_Event*)event=queued;return true;}
static ame_fn_SDL_PollEvent ame_real_PollEvent=native_poll;
static void *ame_real_dlsym(const char *name){(void)name;return NULL;}
static bool ame_eventIsWindowMinimized(void *event){(void)event;return false;}
static void ame_noteDroppedMinimized(void){assert(0);}
"""
c += "\n".join([select,density,create,query,logical,event,poll])
c+=r"""
static void event_test(uint32_t type,int x,int y,int want_x,int want_y) {
    queued.window.type=type;queued.window.data1=x;queued.window.data2=y;pending=1;
    ame_SDL_Event e={0};
    assert(ame_SDL_PollEvent(&e));
    assert(e.window.type==type && e.window.data1==want_x && e.window.data2==want_y);
    assert(!ame_SDL_PollEvent(&e));
}
int main(void){
    // v10 field case: a 956x440 logical window at a requested native 3x scale.
    const uint64_t requested=UINT64_C(0x10000028)|(UINT64_C(1)<<43);
    int w,h;
    resolutionScale=1.0f;
    assert(ame_SDL_CreateWindow("Minecraft",2868,1320,requested)==&wnd);
    assert(observed_flags==(requested|UINT64_C(0x2000)));
    observed_pixel_w=2868;observed_pixel_h=1320;
    assert(ame_SDL_GetWindowSizeInPixels(&wnd,&w,&h)&&w==2868&&h==1320);
    // If the SDL provider only delivers 1x, honor it, not host EGL dimensions.
    observed_pixel_w=956;observed_pixel_h=440;
    assert(ame_SDL_GetWindowSizeInPixels(&wnd,&w,&h)&&w==956&&h==440);
    assert(ame_SDL_GetWindowSizeInPixels(&wnd,NULL,&h)&&h==440);
    native_ok=false;assert(!ame_SDL_GetWindowSizeInPixels(&wnd,&w,&h));
    assert(!launcher_queries && handoffs==4 && !on_main);
    native_ok=true;on_main=true;
    assert(ame_SDL_GetWindowSizeInPixels(&wnd,&w,&h)&&handoffs==4);
    on_main=false;invalidate_during_handoff=true;
    assert(!ame_SDL_GetWindowSizeInPixels(&wnd,&w,&h)&&handoffs==5);
    invalidate_during_handoff=false;atomic_store(&ame_vulkanWindow,&wnd);
    event_test(0x207,956,440,956,440);
    event_test(0x208,0,0,0,0);
    assert(!launcher_queries);
    event_test(0x206,956,440,956,440);
    assert(ame_SDL_GetWindowSize(&wnd,&w,&h)&&w==956&&h==440&&handoffs==6);
    assert(ame_SDL_GetWindowSize(&gl,&w,&h)&&w==2868&&h==1320);
    invalidate_during_handoff=true;
    assert(!ame_SDL_GetWindowSize(&wnd,&w,&h)&&handoffs==7);
    invalidate_during_handoff=false;atomic_store(&ame_vulkanWindow,&wnd);
    assert(ame_SDL_GetWindowSizeInPixels(&gl,&w,&h)&&w==2868&&h==1320);
    resolutionScale=.75f;
    assert(ame_SDL_CreateWindow("Minecraft",2151,990,requested)==&wnd && observed_flags==requested);
    assert(ame_SDL_CreateWindow("Minecraft",2151,990,requested|0x2000)==&wnd && observed_flags==(requested|0x2000));
    atomic_store(&ame_vulkanWindow,NULL);
    resolutionScale=1.f;
    assert(ame_SDL_CreateWindow("Utility",320,480,0x2)==&gl && observed_flags==0x2);
    assert(!ame_sdlVulkanWindowActive());
    event_test(0x207,956,440,2868,1320); // unchanged GL reporter
    create_ok=false;assert(!ame_SDL_CreateWindow("Minecraft",2868,1320,requested));
    assert(!ame_sdlVulkanWindowActive());
}
"""
with tempfile.TemporaryDirectory() as td:
    dest=Path(td)
    (dest/"geometry.c").write_text(c)
    sp.run(["cc","-std=c11","-Wall","-Wextra","-Werror",str(dest/"geometry.c"),"-o",str(dest/"test")],check=True)
    sp.run([str(dest/"test")],check=True)
print("Native Vulkan launch flags, actual pixel sizes/failure, SDL resize events, GL controls: PASS")
