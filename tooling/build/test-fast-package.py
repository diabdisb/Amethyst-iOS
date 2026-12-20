"""Exercise the generated make shell commands, for both package modes."""
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile

apply = runpy.run_path(Path(__file__).with_name("fast-package.py"))["adjust"]
source = Path(sys.argv[1]).read_text()
checked = apply(source)
assert "zip --symlinks -r $(OUTPUTDIR)/java_runtimes.zip" in checked
a = checked.index("\t$(call METHOD_MACHO,$(OUTPUTDIR)/Payload/AngelAuraAmethyst.app,$(call METHOD_CHANGE_PLAT,$(PLATFORM),$$file));")
b = checked.index("\n", checked.index("\n", a)+1)
fixture = "OUTPUTDIR := out\nMETHOD_MACHO = printf '%s\\n' '$(1)'\nall:\n" + checked[a:b] + "\n"
with tempfile.TemporaryDirectory() as temp:
    f = Path(temp) / 'Makefile'
    f.write_text(fixture)
    for setting, expected in [('0',['out/Payload/AngelAuraAmethyst.app']),('1',['out/Payload/AngelAuraAmethyst.app','out/java_runtimes'])]:
        result = subprocess.check_output(['make','-s','-f',str(f),f'PACKAGE_RUNTIME_ZIP={setting}'], text=True)
        assert result.splitlines() == expected, (setting,result)
for changed in [source.replace('if [ "$(PACKAGE_RUNTIME_ZIP)" != "0" ]; then zip', 'zip', 1), source.replace('$(OUTPUTDIR)/Payload/AngelAuraAmethyst.app,$(call METHOD_CHANGE_PLAT','wrong,$(call METHOD_CHANGE_PLAT',1)]:
    try:
        apply(changed)
    except ValueError:
        pass
    else:
        raise AssertionError('Accepted an unknown packaging layout')
print('Fast packaging: both runtime modes keep the app rewrite and preserve ZIP options')
