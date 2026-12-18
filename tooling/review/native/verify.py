#!/usr/bin/env python3
from pathlib import Path
import tempfile, subprocess, sys
root=Path(sys.argv[1]).resolve()
p=root/"Natives"
fixtures=Path(__file__).resolve().parent
def block(file,start,end):
    return (p/file).read_text().split(start,1)[1].split(end,1)[0]
entrypoints=[("main.m","void init_setupMultiDir() {","void init_setupResolvConf"),("LauncherPrefGameDirViewController.m","- (void)changeSelectionTo:","- (NSInteger)tableView"),("VersionManagerViewController.m","- (void)switchGameDirTo:","- (void)showCreateGameDirAlert")]
for i,(file,start,end) in enumerate(entrypoints):
    s=block(file,start,end)
    assert 'AirSetGameDirLink(' in s and 'removeItemAtPath:lasmPath' not in s
    if i: assert s.index('AirSetGameDirLink(') < s.index('setPrefObject(@"general.game_directory", name)')
s=block('PLDownloadClient.m','- (void)handleTaskCompletion:','- (void)handleAttemptFailureForOperation:')
assert s.index('op.currentTask != task') < s.index('op.currentTask = nil')
s=block('PLDownloadClient.m','// NSURLSession removes location','totalBytesExpectedToWrite:(int64_t)totalBytesExpectedToWrite')
assert s.index('dispatch_sync(self.stateQueue') < s.index('op.currentTask != downloadTask') < s.index('moveItemAtURL:location')
s=block('TerracottaBridge.m','+ (BOOL)startWithWorkingDirectory','+ (void)setWaiting')
assert 'O_WRONLY | O_CREAT | O_APPEND' in s
with tempfile.TemporaryDirectory() as td:
    dest=Path(td)/"test-game-link"
    subprocess.run(["cc","-Wall","-Wextra","-Werror","-std=c99","-I",str(p),str(fixtures/"test-game-link.c"),"-o",str(dest)],check=True)
    subprocess.run([str(dest)],check=True)
    if sys.platform=="darwin":
        dest=Path(td)/"test-migration-history"
        subprocess.run(["xcrun","--sdk","macosx","clang","-fobjc-arc","-framework","Foundation","-I",str(p),str(fixtures/"test-migration-history.m"),str(p/"VersionDataMigration.m"),str(p/"DownloadHistoryStore.m"),"-o",str(dest)],check=True)
        subprocess.run([str(dest)],check=True)
    else:
        print("SKIP Foundation fixtures (requires macOS)")
print("PASS native source integration contracts")
