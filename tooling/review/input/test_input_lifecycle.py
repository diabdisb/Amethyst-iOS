#!/usr/bin/env python3
"""C11 input-state and TouchController receive replay against a patched checkout."""
from pathlib import Path
import os, re, subprocess, sys, tempfile
n=Path(sys.argv[1] if len(sys.argv)>1 else ".").resolve()/"Natives"
surface=(n/"SurfaceViewController.m").read_text()
gamepad=(n/"input/ControllerInput.m").read_text()
bridge=(n/"TouchControllerBridge.m").read_text()
outputs=(n/"SurfaceViewController+ExternalDisplay.m").read_text()
scene=(n/"SceneDelegate.m").read_text()
external=(n/"SceneExternalDelegate.m").read_text()
ui=(n/"ios_uikit_bridge.m").read_text()

def body(src, sig):
    return re.search(r"^"+re.escape(sig)+r" \{(.*?)^\}",src,re.M|re.S)[1]
poll=body(surface,"- (void)pollTouchController")
assert "self.viewIfLoaded.window" in poll and "AirGameSceneInactive()" in poll
assert "[NSMutableData dataWithCapacity:256]" in poll and "setLength" not in poll
assert poll.index("for (int i = 0; i < 4; i++)") < poll.index("receiveFromTransport:") < poll.index("processTouchControllerMessage:")
assert "[self.owner pollTouchController]" in body(surface,"- (void)displayLinkTick:(CADisplayLink *)link")
assert "statsTimer = [NSTimer timerWithTimeInterval:1.0 repeats:YES block:" in surface
assert "airDetachGameInput" in ui and "[ControllerInput detach]" in body(surface,"- (void)airDetachGameInput")
assert "[weakInputOwner reloadMousePointerImage]" in surface
for cb in ("mouseConnectCallback","mouseDisconnectCallback","controllerConnectCallback","controllerDisconnectCallback"):
    assert re.search(fr"self\.{cb} = [^\n]+usingBlock:[^\n]+\n\s*SurfaceViewController \*owner = weakInputOwner;",surface)
assert "down:NO" in body(surface,"- (void)pressesCancelled:(NSSet<UIPress *> *)presses withEvent:(UIPressesEvent *)event")
nav=(n/"SurfaceViewController+Navigation.m").read_text()
kb=body(nav,"- (void)actionToggleKeyboard")
assert kb.index("preventUnexpectedResign = NO") < kb.index("resignFirstResponder") < kb.index("preventUnexpectedResign = YES")
assert surface.count("[self actionToggleKeyboard]") == 2
assert "[self showTouchControllerTextInput]" in surface and "[self hideTouchControllerTextInput]" in surface
assert "nativeSendScroll(value, 0)" in surface and "nativeSendScroll(0, -value)" in surface
assert "if (pressed)" in body(gamepad,"+ (void)sendKeyEvent:(int)controllerKeycode pressed:(BOOL)pressed")
assert "airControllerEdge(&inputState, slot, pressed, mapped)" in gamepad
assert "emitMovement:airControllerDirectionMask(direction)" in body(gamepad,"+ (void)tick")
assert "if (!secondWindow" in outputs and "subviews[0]" not in outputs
assert "if (externalWindow != self.window) return;" in external
assert "game.viewIfLoaded.window.windowScene" in scene and "airResetInactiveInput" in scene

joystick=(n/"customcontrols/ControlJoystick.m").read_text()
assert "static char lastDirection" not in joystick and "emitMovement:0" in joystick
assert "setTouchCursorX:xValue y:yValue" in joystick and "touchCursorX != 0" in gamepad
assert "extern BOOL leftShiftHeld" not in joystick
assert "index < [mapping count]" in (n/"customcontrols/ControlButton.m").read_text()
assert 'btnDict[@"holdShift"] ?: dict[@"holdShift"]' in (n/"customcontrols/CustomControlsUtils.m").read_text()

# Extract the real transport adapter. Replace the Foundation byte replacement
# and logging only, not its branches or its native receive invocation.
receive=body(bridge,"+ (int)receiveFromTransport:(long long)handle buffer:(NSMutableData *)buffer")
receive=re.sub(r"os_log_(?:error|debug)\([^;]+\);","",receive)
receive=re.sub(r"\[buffer replaceBytesInRange:NSMakeRange\(0, buffer.length\)\s+\n?\s*withBytes:tempBuffer length:\(NSUInteger\)result\];",
               "replace(buffer,tempBuffer,(size_t)result);",receive)
assert "replace(buffer,tempBuffer" in receive and "appendBytes" not in receive
c=r'''
#include <stdio.h>
#include <stdint.h>
#include <string.h>
#include "input/AirControllerState.h"
#include "glfw_keycodes.h"
typedef struct Fake { size_t len; unsigned char data[4096]; } Fake;
static void replace(Fake *buffer,const uint8_t *src,size_t count) {
 memcpy(buffer->data,src,count); buffer->len=count;
}
static bool g_Initialized=true;
static int expect;
static int readPacket(long long handle, void *b, int max) {
 if (handle != 5 || max < 5) return -1;
 unsigned char show[] = {0,0,0,9,1};
 memcpy(b,show,sizeof(show));
 return expect;
}
static int (*g_TouchController_Receive)(long long,void*,int)=readPacket;
static int receive(long long handle, Fake *buffer) {
'''+receive+r'''
}
static unsigned checks;
#define CHECK(e) do { checks++;if(!(e)){fprintf(stderr,"failed at %d: %s\n",__LINE__,#e); return 1;} }while(0)
int main(void) {
 AirControllerState s={0};
 int l=GLFW_GAMEPAD_BUTTON_LEFT_TRIGGER,r=GLFW_GAMEPAD_BUTTON_RIGHT_TRIGGER;
 CHECK(airControllerSlot(GLFW_GAMEPAD_BUTTON_GUIDE,l,r)==8);
 CHECK(airControllerSlot(l,l,r)==15 && airControllerSlot(r,l,r)==16);
 CHECK(airControllerSlot(69,l,r)==-1 && airControllerSlot(-1,l,r)==-1);
 CHECK(!airControllerEdge(&s,-1,true,GLFW_KEY_E));
 CHECK(!airControllerEdge(&s,8,true,GLFW_KEY_UNKNOWN));
 CHECK(!airControllerEdge(&s,8,false,GLFW_KEY_ESCAPE));
 CHECK(airControllerEdge(&s,2,true,GLFW_KEY_E)==GLFW_KEY_E);
 CHECK(!airControllerEdge(&s,2,true,GLFW_KEY_E)); // duplicate press
 CHECK(airControllerEdge(&s,2,false,-3)==GLFW_KEY_E); // X opens inventory, must release E
 CHECK(!airControllerEdge(&s,2,false,-3));
 CHECK(airControllerEdge(&s,11,true,GLFW_KEY_LEFT_SHIFT)==GLFW_KEY_LEFT_SHIFT);
 CHECK(!airControllerEdge(&s,10,true,GLFW_KEY_LEFT_SHIFT));
 CHECK(!airControllerEdge(&s,11,false,0));
 CHECK(airControllerEdge(&s,10,false,0)==GLFW_KEY_LEFT_SHIFT);
 unsigned bits[]={8,9,1,3,2,6,4,12};
 for (int i=0;i<8;i++) CHECK(airControllerDirectionMask(i)==bits[i]);
 CHECK(!airControllerDirectionMask(-1) && !airControllerDirectionMask(8));
 CHECK(!airInputFrameScale(0,1) && !airInputFrameScale(1,11));
 CHECK(airInputFrameScale(1,1.016) > 0.9 && airInputFrameScale(1,1.016)<1.1);
 Fake buffer={.len=256};
 expect=5;
 CHECK(receive(5,&buffer)==5 && buffer.len==5 && buffer.data[3]==9 && buffer.data[4]==1);
 expect=0; CHECK(receive(5,&buffer)==0);
 expect=-1; CHECK(receive(5,&buffer)==-1);
 expect=4097; CHECK(receive(5,&buffer)==-1 && buffer.len==5);
 g_Initialized=false; CHECK(receive(5,&buffer)==-1);
 printf("%u controller/timing/receive checks passed\n",checks);
 return 0;
}
'''
with tempfile.TemporaryDirectory() as t:
    q=Path(t);(q/"test.c").write_text(c)
    subprocess.run([os.environ.get("CC","cc"),"-std=c11","-I",str(n),str(q/"test.c"),"-o",str(q/"test")],check=True)
    subprocess.run([str(q/"test")],check=True,timeout=10)

