"""Keep startup quiet; preserve Settings > Check for updates."""
from pathlib import Path
import re
import sys

repo = Path(sys.argv[1])
scene = repo / "Natives/SceneDelegate.m"
prefs = repo / "Natives/LauncherPreferencesViewController.m"
scene_body = scene.read_text()
prefs_body = prefs.read_text()
scene_pattern = r"(?m)^    // 启动时自动检查启动器更新[^\n]*\n(?:    //[^\n]*\n){2}    dispatch_async\(dispatch_get_main_queue\(\), \^\{\n        \[UpdateChecker performStartupCheckFromPresenter:self\.window\.rootViewController\];\n    \}\);\n"
prefs_pattern = r'(?m)^            @\{@"key": @"auto_check_update",\n(?:[^\n]*\n){3}            \}(?:,\n|\n)'
new_scene, n = re.subn(scene_pattern, "    // Launcher updates are checked from Settings, not via a startup modal.\n", scene_body)
new_prefs, p = re.subn(prefs_pattern, "", prefs_body)
if (n, p) != (1, 1) or "checkForUpdateFromSettings" not in new_prefs:
    raise SystemExit(f"Unexpected update prompt layout: scene={n}, settings={p}")
scene.write_text(new_scene)
prefs.write_text(new_prefs)
