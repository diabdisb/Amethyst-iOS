#include "AirLauncherVideoGate.h"
#include <assert.h>

int main(void) {
    for (unsigned flags = 0; flags < 8; ++flags) {
        bool video = flags & 1, background = flags & 2, game = flags & 4;
        assert(AirShouldPlayLauncherVideo(video, background, game) == (flags == 1));
    }
    bool appInBackground = false, game = false;
    assert(AirShouldPlayLauncherVideo(true, appInBackground, game));
    game = true; // Play
    assert(!AirShouldPlayLauncherVideo(true, appInBackground, game));
    appInBackground = true; // Home / screen lock
    assert(!AirShouldPlayLauncherVideo(true, appInBackground, game));
    appInBackground = false; // Return to the game, do not restart the wallpaper
    assert(!AirShouldPlayLauncherVideo(true, appInBackground, game));
    game = false; // Back to launcher
    assert(AirShouldPlayLauncherVideo(true, appInBackground, game));
    appInBackground = true; // Quit happens while app is backgrounded
    assert(!AirShouldPlayLauncherVideo(true, appInBackground, game));
    return 0;
}
