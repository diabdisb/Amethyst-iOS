#include "input/AirWorldTap.h"
#include <assert.h>
#include <stdio.h>

int main(void) {
    assert(AirTapPositiveOr(0, 10) == 10);
    assert(AirTapPositiveOr(NAN, 10) == 10);
    assert(AirTapPositiveOr(INFINITY, 10) == 10);
    assert(AirTapPositiveOr(6, 10) == 6);
    assert(AirTapDistanceSquared(3, -4) == 25);
    assert(isinf(AirTapDistanceSquared(NAN, -4)));
    assert(AirTapQualifies(true, 25, 10, .06, .3));
    assert(AirTapQualifies(true, 100, 10, .3, .3));
    assert(!AirTapQualifies(false, 0, 10, .02, .3));
    assert(!AirTapQualifies(true, 121, 10, .02, .3)); // drag out and back
    assert(!AirTapQualifies(true, 1, 10, .4, .3));   // hold
    assert(!AirTapQualifies(true, 1, 10, -.001, .3));
    assert(!AirTapQualifies(true, NAN, 10, .1, .3));
    for (int grabbed = 0; grabbed < 2; ++grabbed)
        for (int enabled = 0; enabled < 2; ++enabled)
            for (int mode = 0; mode < 4; ++mode)
                assert(AirTapUsesExternalTouch(grabbed, enabled, mode) ==
                       (grabbed && enabled && (mode == 1 || mode == 2)));
    for (int grabbed = 0; grabbed < 2; ++grabbed)
        for (int sdl = 0; sdl < 2; ++sdl)
            for (int smart = 0; smart < 2; ++smart)
                for (int use = 0; use < 2; ++use) {
                    int expected = grabbed && use ? 1 : grabbed && sdl && smart ? 199 : 0;
                    assert(AirTapChooseButton(grabbed, sdl, smart, use, 0, 1, 199) == expected);
                }
    puts("Air world-tap policy: 44 checks passed");
    return 0;
}
