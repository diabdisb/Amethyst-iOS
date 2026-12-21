#!/usr/bin/env bash
set -euo pipefail
tooling="$(cd "$(dirname "$0")" && pwd)"
temp="$(mktemp -d)"
trap 'rm -rf "$temp"' EXIT
python3 "$tooling/native/verify.py" .
if [[ "$(uname -s)" == "Linux" ]]; then
    # Allocation-failure fixture uses the GNU --wrap linker facility.
    python3 "$tooling/graphics/test-graphics-audit.py" .
    python3 "$tooling/followups/test-osmesa-owned-present.py" .
fi
python3 "$tooling/input/test_input_lifecycle.py" .
python3 "$tooling/followups/test_text_delivery.py" .
python3 "$tooling/followups/test_pack_path_isolation.py" .
python3 "$tooling/followups/test_launcher_wallpaper_idle.py" .
python3 "$tooling/followups/test_migration_verifier.py" .
python3 tests/test_air_world_publish.py
python3 "$tooling/followups/test-sdl-vulkan-presentation.py" .
python3 "$tooling/followups/test-sdl-vulkan-native-geometry.py" .
python3 "$tooling/followups/test_vulkan_firstframe.py" .

python3 "$tooling/input/test_session_resume.py" .
cc -std=c99 -Wall -Wextra -Werror "$tooling/followups/test-frame-pacing.c" -o "$temp/frame-pacing"
"$temp/frame-pacing"
cc -std=c99 -Wall -Wextra -Werror -I Natives "$tooling/input/test-world-touch.c" -lm -o "$temp/world-touch"
"$temp/world-touch"
python3 "$tooling/input/test_world_touch_wiring.py" .
python3 scripts/mobile_controls/test_shift_click.py .
python3 scripts/mobile_controls/test_air_touch_cancel.py Natives/SurfaceViewController.m
python3 tests/test_air_profile_graphics.py .
python3 tests/test_air_legacy_pack_wiring.py
python3 tests/test_air_pack_play_flow.py
bash tests/test_launcher_bootstrap.sh
python3 tests/check_account_save_order.py
cc -std=c99 -I Natives tests/air_mod_lookup.c -o "$temp/mod-lookup"
"$temp/mod-lookup"
if [[ "$(uname -s)" == "Darwin" ]]; then
    for fixture in air_local_mod_metadata air_pack_profile_identity air_legacy_pack_policy air_pack_export_identity; do
        xcrun --sdk macosx clang -fobjc-arc -framework Foundation -I Natives "tests/$fixture.m" -o "$temp/$fixture"
        "$temp/$fixture"
    done
fi
