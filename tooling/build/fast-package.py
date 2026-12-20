"""Trim packaging work without changing the contents of the shipped IPA."""
import sys
from pathlib import Path

def adjust(s):
    # v9 gates the standalone ZIP. Its staging tree was still being traversed
    # and retagged, even when the app's own, already-copied runtimes were retagged.
    if 'if [ "$(PACKAGE_RUNTIME_ZIP)" != "0" ]; then zip' not in s:
        raise ValueError("Expected standalone runtime ZIP gate missing")
    scan = '\t$(call METHOD_MACHO,$(OUTPUTDIR)/Payload/AngelAuraAmethyst.app,$(call METHOD_CHANGE_PLAT,$(PLATFORM),$$file)); ' + '\\' + '\n'
    duplicate = '\t$(call METHOD_MACHO,$(OUTPUTDIR)/java_runtimes,$(call METHOD_CHANGE_PLAT,$(PLATFORM),$$file));\n'
    anchor = scan + duplicate
    if s.count(anchor) != 1:
        raise ValueError("Expected one app/staging rewrite pair in payload")
    s = s.replace(anchor, scan + '\tif [ "$(PACKAGE_RUNTIME_ZIP)" != "0" ]; then ' + duplicate.strip() + ' fi\n')
    # Preserve compression level, links and all entries, but not per-file output.
    old = 'zip --symlinks -r $(OUTPUTDIR)/com.air-devs.air'
    if s.count(old) != 2:
        raise ValueError("Expected two app ZIP invocations")
    return s.replace(old, 'zip -q --symlinks -r $(OUTPUTDIR)/com.air-devs.air')

if __name__ == '__main__':
    p = Path(sys.argv[1])
    p.write_text(adjust(p.read_text()))
