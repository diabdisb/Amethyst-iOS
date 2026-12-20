#!/usr/bin/env python3
"""Replay the Air scene delegate and compiled C bridges with test doubles, not an iOS run."""
from pathlib import Path
import re, subprocess, tempfile, os, sys
d=Path(sys.argv[1] if len(sys.argv)>1 else ".").resolve()/"Natives"
scene=(d/"SceneDelegate.m").read_text()
sdl=(d/"sdl3_hook.m").read_text()
egl=(d/"egl_bridge.m").read_text()
bridge=(d/"input_bridge_v3.m").read_text()
def fn(s,name):
    return re.search(r"^(?:static )?(?:void|bool|uint64_t) "+name+r"\([^\n]*?\) \{.*?^\}",s,re.S|re.M)[0]+"\n"
def ob(name):
    body=re.search(r"^- \(void\)"+name+r":\(UIScene \*\)scene \{(.*?)^\}",scene,re.S|re.M)[1]
    # Replace only UIKit property/message sends. The branches/order and calls
    # are the checked-out callback bodies, not an independent state-machine model.
    return ("static void "+name+"(int scene) {"+body+"}\n").replace(
        "[SurfaceViewController surface]","surface").replace("game.window.windowScene","game->scene").replace(
        "AirControlOwnerScene(game)","(controlScene ? controlScene : game->scene)").replace(
        "[[SurfaceViewController currentInstance] airResetInactiveInput]","resetController()").replace(
        "self.", "owner.").replace("owner.airInactiveScene = nil", "owner.airInactiveScene = 0").replace(
        "@try {", "{").replace("} @finally {", "} {").replace("[self airSuspendGameInScene:scene]","airSuspendGameInScene(scene)").replace(
        '[[NSNotificationCenter defaultCenter] removeObserver:self name:@"UIThemeChanged" object:nil];',"(void)scene;")
# Verify both real launch-path dispatches rather than claiming the wrapper catches raw Vulkan.
for src,name,order in [(sdl,"ame_SDL_GL_SwapWindow",["AirGameMaySwap()","ame_shaderCapEnsureSetup()","pojavSwapBuffers()"]),
                       (egl,"pojavSwapBuffers",["AirGameMaySwap()","ame39_swapGateTick()","br_swap_buffers()"])]:
    b=fn(src,name)
    assert [b.index(x) for x in order]==sorted(b.index(x) for x in order),name
for f,callee in [("gl_bridge.m","gl_swap_buffers"),("osm_bridge.m","osm_swap_buffers")]:
    assert f"br_swap_buffers = {callee}" in (d/"ctxbridges"/f).read_text()
assert "AirBridgeForgetSDLWindow(window);" in fn(sdl,"ame_SDL_DestroyWindow")
assert "atomic_store(&airSceneWindowID, window && pSDL_GetWindowID" in fn(bridge,"Amethyst_SetSDLWindow")
assert "typedef uint64_t (*ame_fn_SDL_GetWindowFlags)" in sdl
c=r'''
#define _POSIX_C_SOURCE 200809L
#include <stdlib.h>
#include <stdio.h>
#include <stdint.h>
#include <string.h>
#include <time.h>
#include "AirSceneGate.h"
#define NSLog(...) ((void)0)
typedef bool BOOL;
#define YES true
#define NO false
#define nil NULL
typedef struct {int scene;} UIView;
static UIView original={1}, replacement={1}, *surface=&original;
static int controlScene, controllerResets;
static void resetController(void) { ++controllerResets; }
static struct {BOOL airHeldSwap; UIView* airInactiveSurface; int airInactiveScene;} owner;
static AirSceneGate airGameGate=AIR_SCENE_GATE_INIT;
static pthread_t mainID;
static bool pthread_main_np(void){return pthread_equal(pthread_self(),mainID);}
static _Atomic(void*) g_sdlWindow=NULL;
static _Atomic uint32_t airSceneWindowID, bridgeShiftKeys;
static int isInputReady,showingWindow,windowWidth,windowHeight,isGrabbing;
static int legacyEsc,resize,focusLost,focusGain,repairs;
static bool hostGL, nativeVK;
static void CallbackBridge_pauseGameIfNeed(void){if(isGrabbing) ++legacyEsc;}
static void CallbackBridge_nativeSendScreenSize(int w,int h){if(w<=0||h<=0) abort();++resize;}
static bool ame_gl_surface_owns_layer(void){return hostGL;}
static bool pojavIsActualVulkanPath(void){return nativeVK;}
static void sceneWillResignActive(int scene);
static bool reenterResign;
static bool Amethyst_EnforceSDL3Presentation(void){
    if (!atomic_load(&airGameGate.inactive)) abort(); // don't publish render wake before repair
    ++repairs;
    if (reenterResign) { reenterResign = false; sceneWillResignActive(1); }
    return true;
}
static void ame_egl_swap_stats(unsigned long *a,unsigned long *b){*a=14;*b=1;}
static uint64_t realFlags(void *w){return (UINT64_C(1)<<47)|0x244u;}
static uint64_t (*ame_real_GetWindowFlags)(void*)=realFlags;
static bool sink(void *p){
    unsigned char raw[128]; memcpy(raw,p,sizeof(raw)); // library copies a full SDL_Event
    uint32_t type,id; memcpy(&type,raw,4); memcpy(&id,raw+16,4);
    if(id!=9) abort();
    for(unsigned i=4;i<128;i++) if((i<16||i>=20) && raw[i])abort();
    if(!atomic_load(&airGameGate.inactive)) abort(); // queued before render wakes, on both edges
    if(type==0x20e) focusGain++; else if(type==0x20f) focusLost++; else abort();
    return true;
}
static bool (*pSDL_PushEvent)(void*)=sink;
'''
for name in ["AirGameSceneInactive","AirGameMaySwap","AirGameSceneSetInactive"]:c+=fn(egl,name)
c+=fn(sdl,"ame_SDL_GetWindowFlags")+fn(bridge,"AirBridgeForgetSDLWindow")+fn(bridge,"AirBridgeSceneFocus")
for name in ["airSuspendGameInScene","sceneDidBecomeActive","sceneWillResignActive","sceneWillEnterForeground","sceneDidEnterBackground","sceneDidDisconnect"]:c+=ob(name)
c+=r'''
static unsigned checks;
#define CHECK(e) do { checks++;if(!(e)){fprintf(stderr,"failed at %d: %s\n",__LINE__,#e); return 1;} }while(0)
static atomic_int started,done;
static void *swapThread(void *unused) {
 atomic_fetch_add(&started,1);
 if(!AirGameMaySwap())abort();
 atomic_fetch_add(&done,1); return NULL;
}
static void tick(void){struct timespec t={.tv_nsec=20000000};nanosleep(&t,NULL);}
int main(void){
 mainID=pthread_self(); int w=1,other=2;
 g_sdlWindow=&w;airSceneWindowID=9;hostGL=true;bridgeShiftKeys=5;
 sceneDidBecomeActive(1); sceneWillResignActive(2);
 CHECK(!AirGameSceneInactive() && !focusGain && !focusLost);
 sceneWillResignActive(1);sceneDidEnterBackground(1);
 CHECK(focusLost==1 && !bridgeShiftKeys && !legacyEsc && AirGameSceneInactive());
 CHECK(!AirGameMaySwap()); // UI thread never parks
 CHECK(ame_SDL_GetWindowFlags(&w)==(UINT64_C(1)<<47));
 pthread_t a,b;pthread_create(&a,NULL,swapThread,NULL);pthread_create(&b,NULL,swapThread,NULL);
 while(atomic_load(&started)<2)tick();
 sceneWillEnterForeground(1);tick(); CHECK(atomic_load(&done)==0);
 sceneDidBecomeActive(2);sceneDidDisconnect(2);tick();
 CHECK(AirGameSceneInactive() && atomic_load(&done)==0 && focusGain==0);
 sceneDidBecomeActive(1);pthread_join(a,NULL);pthread_join(b,NULL);
 CHECK(done==2 && !AirGameSceneInactive() && focusGain==1 && repairs==1 && !resize);
 CHECK(ame_SDL_GetWindowFlags(&w)==((UINT64_C(1)<<47)|0x200u));
 sceneDidBecomeActive(1); CHECK(focusGain==1 && repairs==1);
 nativeVK=true;
 sceneWillResignActive(1);sceneDidBecomeActive(1); // interrupted, no didEnterBackground
 CHECK(focusGain==2 && focusLost==2 && repairs==1);
 nativeVK=false;hostGL=false;
 sceneDidEnterBackground(1);sceneDidBecomeActive(1); CHECK(focusGain==3 && repairs==1);
 sceneWillResignActive(1);surface=&replacement;sceneDidBecomeActive(1);
 CHECK(!AirGameSceneInactive() && focusGain==3);
 sceneWillResignActive(1);sceneDidDisconnect(1); CHECK(!AirGameSceneInactive());
 AirBridgeForgetSDLWindow(&other);CHECK(airSceneWindowID==9);
 airSceneWindowID=0;sceneWillResignActive(1);sceneDidBecomeActive(1);CHECK(focusGain==3 && !legacyEsc);
 AirBridgeForgetSDLWindow(&w);CHECK(g_sdlWindow==NULL);
 isInputReady=1;showingWindow=1;windowWidth=800;windowHeight=400;isGrabbing=1;
 sceneWillResignActive(1);sceneDidEnterBackground(1);sceneDidBecomeActive(1);
 CHECK(legacyEsc==1 && resize==1 && repairs==1);
 isGrabbing=0;windowWidth=0;sceneWillResignActive(1);sceneDidBecomeActive(1);
 CHECK(legacyEsc==1 && resize==1);
 surface=NULL;sceneDidEnterBackground(1);CHECK(!AirGameSceneInactive());
 if (controllerResets) { // Updated lifecycle source, including AirPlay owner.
  surface=&original; original.scene=2; controlScene=1;
  int before=controllerResets;
  sceneWillResignActive(2);CHECK(!AirGameSceneInactive());
  sceneWillResignActive(1);CHECK(AirGameSceneInactive() && controllerResets==before+1);
  sceneDidBecomeActive(1);CHECK(!AirGameSceneInactive());
 }
 surface=&original; original.scene=1; controlScene=0; hostGL=true; nativeVK=false;
 g_sdlWindow=&w; airSceneWindowID=9;
 sceneWillResignActive(1); reenterResign=true; sceneDidBecomeActive(1);
 CHECK(AirGameSceneInactive() && owner.airHeldSwap);
 sceneDidBecomeActive(1); CHECK(!AirGameSceneInactive() && !owner.airHeldSwap);
 printf("%u scene, focus and render-gate checks passed\n",checks);
 return 0;
}
'''
with tempfile.TemporaryDirectory() as t:
    p=Path(t);(p/"test.c").write_text(c)
    subprocess.run([os.environ.get("CC","cc"),"-std=c11","-pthread","-Werror=implicit-function-declaration","-I",str(d),str(p/"test.c"),"-o",str(p/"test")],check=True)
    subprocess.run([str(p/"test")],check=True,timeout=10)

