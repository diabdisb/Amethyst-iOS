"""Check the handlers the released UIKit recognizers actually call."""
import pathlib
import sys

source = (pathlib.Path(sys.argv[1]) / "Natives/SurfaceViewController.m").read_text()
def section(start, end):
    return source.split(start, 1)[1].split(end, 1)[0]

tap = section("- (BOOL)handleTapClickIfQualified:(UITapGestureRecognizer *)sender {",
              "// ★ [TAP-UNIVERSAL] 轻触按键模式解析")
assert tap.count("CallbackBridge_nativeSendMouseButton(") == 2
assert tap.index("MouseButton(button, 1, 0)") < tap.index("MouseButton(button, 0, 0)")
assert "dispatch_after" not in tap
assert tap.index("[self airTouchControllerOwnsWorld]") < tap.index("AirTapChooseButton")
assert tap.index("upSlot == self.airTapStartSlot") < tap.index("AirTapChooseButton")
assert tap.index("if (!qualified)") < tap.index("AirTapChooseButton")
assert "if (!grabbed) [self sendTouchPoint:" in tap  # no world camera snap
assert "self.tapClickDownValid = NO" in tap
assert "fmax(distance, self.airTapPeakDistanceSquared)" in tap
assert "if (grabbed) [self airShowTapRing]" in tap
drag = section("- (void)touchesMoved:", "- (void)touchesEnded:")
assert drag.index("coalescedTouchesForTouch:") < drag.index("mod_touch_enable")
cancel = section("- (void)touchesCancelled:", "- (void)touchesEndedGlobal:")
assert "self.tapClickDownValid = NO" in cancel
ring = section("- (void)airShowTapRing {", "- (BOOL)handleTapClickIfQualified:")
assert "ring.userInteractionEnabled = NO" in ring and "UIAccessibilityIsReduceMotionEnabled" in ring
assert "CGRectGetMidX(scene)" in ring and "CGRectGetMidY(scene)" in ring
legacy = section("- (void)surfaceOnClick:", "- (void)surfaceOnDoubleClick:")
assert legacy.index("[self handleTapClickIfQualified:sender]") < legacy.index("MouseButton(button, 1, 0)")
for begin in ("- (void)updateGrabState {", "- (void)airResetInactiveInput {", "- (void)airDetachGameInput {"):
    assert "[self airReleaseNativeLongPress]" in source.split(begin, 1)[1].split(";", 3)[2]
long_press = section("-(void)surfaceOnLongpress:", "- (void)surfaceOnTouchesScroll:")
assert long_press.index("[self airTouchControllerOwnsWorld]") < long_press.index("MouseButton")
assert "[self airReleaseNativeLongPress]" in long_press
print("Air world-tap wiring: gesture, touch ownership, visual feedback and lifecycle checks passed")
