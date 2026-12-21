#!/usr/bin/env bash
# Run from exact v9's materialized Air source and only after the v9 patches.
set -euo pipefail
tooling="$(cd "$(dirname "$0")" && pwd)"
test -f Natives/AirModUpdatePlan.h && test -f Natives/AirSceneGate.h
for patch in \
    root-ui/profile-ui.patch \
    graphics/shader-include-length.patch graphics/sdl-gl-init-status.patch \
    graphics/graphics-context-tls.patch graphics/virgl-egl-types.patch graphics/gl4es-init-retry.patch \
    native/native-data.patch packs/legacy-pack-safety.patch \
    mods/legacy-mod-updater.patch mods/mod-metadata.patch input/input-lifecycle.patch \
    java/java-runtime-account.patch packs/pack-export-identity.patch \
    followups/profile-paths.patch followups/text-delivery.patch followups/osmesa-owned-present.patch \
    followups/pack-path-isolation.patch followups/world-import.patch \
    followups/launcher-wallpaper-idle.patch followups/migration-verifier.patch \
    followups/sdl-vulkan-presentation.patch followups/sdl-vulkan-resolution-coalesce.patch \
    followups/sdl-vulkan-native-geometry.patch followups/vulkan-firstframe-evidence.patch \
    followups/sdl-vulkan-logical-geometry.patch followups/vulkan-vsync-wording.patch \
    followups/resume-order.patch followups/frame-pacing.patch input/world-touch.patch; do
    git apply --check "$tooling/$patch"
    git apply "$tooling/$patch"
done
