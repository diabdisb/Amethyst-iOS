"""Verify every affected scan/install starts at the same profile resolver."""
from pathlib import Path
import re,sys
n=Path(sys.argv[1])/'Natives'
utils=(n/'utils.m').read_text()
body=utils.split('NSString *amePCLContentGameDirForSavedProfile(',1)[1].split('\n}',1)[0]
assert 'PLProfiles.current.profiles[key]' in body
assert body.index('amePCLVersionGameDirAbsolute(profile, nil)') < body.index('getenv("POJAV_GAME_DIR")')
assert '[key isEqualToString:@"default"] ? getenv("POJAV_GAME_DIR") : NULL' in body
for service,kind,name in (('World','Worlds','saves'),('ResourcePack','ResourcePacks','resourcepacks'),('DataPack','DataPacks','datapacks')):
    source=(n/f'{service}Service.m').read_text()
    for prefix in ('existing','ensure'):
        match=re.search(r'(?m)^- \(nullable NSString \*\)'+prefix+kind+r'FolderForProfile:[^\n]*\{\n([\s\S]*?)^\}',source)
        assert match,(service,prefix)
        method=match[1]
        assert 'amePCLContentGameDirForSavedProfile(profileName)' in method
        assert 'getenv(' not in method
        assert f'stringByAppendingPathComponent:@"{name}"' in method
profile=(n/'ProfileSettingsViewController.m').read_text()
assert 'return self.originalName ?: self.profileName;' in profile.split('- (NSString *)currentProfileName {')[1].split('}',1)[0]
launch=(n/'JavaLauncher.m').read_text()
assert 'gameDir = amePCLVersionGameDirAbsolute(PLProfiles.current.selectedProfile, viConcreteId);' in launch
print('PASS: named lookups, saved rename key, and shared launch/pack paths (source contracts)')
