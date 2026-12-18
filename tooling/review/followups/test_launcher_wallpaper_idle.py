"""Check the real call-site changes and compile the wallpaper gate on a host."""
from pathlib import Path
import subprocess
import sys
import tempfile

root=Path(sys.argv[1])
n=root/"Natives"
p=Path(__file__).parent
manager=(n/"BackgroundManager.m").read_text()
bridge=(n/"ios_uikit_bridge.m").read_text()

def section(s, start, end):
    return s.split(start,1)[1].split(end,1)[0]

new_video=section(manager, "- (void)applyVideoBackgroundToContainer:", "- (void)addBlurEffectToContainer:")
assert "[self resumeVideo]" in new_video and "[self.videoPlayer play]" not in new_video
resume=section(manager, "- (void)resumeVideo {", "#pragma mark - Set Background")
assert "AirShouldPlayLauncherVideo(self.currentType == BackgroundTypeVideo," in resume
assert "self.appInBackground, [SurfaceViewController isRunning]" in resume
assert manager.count("[self.videoPlayer play]")==1
background=section(manager, "- (void)appDidEnterBackground {", "- (void)appWillEnterForeground {")
assert background.index("self.appInBackground = YES") < background.index("[self pauseVideo]")
foreground=section(manager, "- (void)appWillEnterForeground {", "- (void)pauseVideo {")
assert foreground.index("self.appInBackground = NO") < foreground.index("[self resumeVideo]")
launch=section(bridge, "void UIKit_launchMinecraftSurfaceVC", "void UIKit_returnToSplitView")
assert launch.index("window.rootViewController = [[SurfaceViewController alloc]") < launch.index("pauseVideo")
restore=section(bridge, "void UIKit_returnToSplitView", "void launchInitialViewController")
assert restore.index("window.rootViewController = tmpRootVC") < restore.index("resumeVideo")
assert restore.index("window.rootViewController = [[LauncherSplitViewController alloc]") < restore.index("resumeVideo")
loop=section(manager,"- (void)playerItemDidReachEnd:","#pragma mark - App Lifecycle")
assert loop.index("playerItem == self.videoPlayer.currentItem") < loop.index("seekToTime:kCMTimeZero")
with tempfile.TemporaryDirectory() as d:
    exe=Path(d)/"wallpaper-gate"
    subprocess.run(["cc","-Wall","-Wextra","-Werror","-std=c99","-I",str(n),str(p/"test-launcher-video-gate.c"),"-o",str(exe)],check=True)
    subprocess.run([str(exe)],check=True)
print("PASS: wallpaper gate, all 8 inputs, lifecycle, real root-switch callsites, owned video item")
