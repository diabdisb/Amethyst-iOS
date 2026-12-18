#!/usr/bin/env python3
"""Check launcher scoping and run the pinned agent's actual JVM premain on a host JVM (21+)."""
import hashlib
import os
from pathlib import Path
import subprocess
import sys
import tempfile

root = Path(sys.argv[1]).resolve()
source = (root / "Natives/JavaLauncher.m").read_text()
jar = root / "JavaApp/libs/others/metallum_agent.jar"
assert hashlib.sha256(jar.read_bytes()).hexdigest() == "f6970a9d1f8c6ff55cf99f2baecaaa9baf4b4e39adc3380e8959a7c4b3d4cf84", "re-audit new agent"
prop = "-Dmetallum.shadercap="
assert source.count(prop) == 1
scope = source.index('if (metallumMcMajor >= 26) {')
agent = source.index('PUSH_MARGV_FORMAT(@"-javaagent:%@/metallum_agent.jar=", librariesPath);', scope)
start = source.index('const char *shaderCapEnv', agent)
end = source.index('}', start) + 1
snippet = source[start:end]
assert prop in snippet and 'getenv("AMETHYST_SHADER_CAP")' in snippet
assert source.index('init_loadCustomEnv();') < scope < start < source.index('NSLog(@"[JavaLauncher] Metallum agent enabled:', end) < source.index('init_loadCustomJvmFlags(&margc')
with tempfile.TemporaryDirectory() as d:
    work = Path(d)
    # Execute the launcher's exact policy block to emit argv (no UIKit needed).
    (work / 'argv.c').write_text('#include <stdlib.h>\n#include <stdio.h>\n#define PUSH_MARGV_LITERAL(x) puts(x)\nint main(void){\n' + snippet + '\nreturn 0;\n}')
    subprocess.run(['cc','-std=c99','argv.c','-o','argv'], check=True, cwd=work)
    (work / 'ReporterProbe.java').write_text('''public class ReporterProbe {
      public static void main(String[] args) {
        boolean on = Thread.getAllStackTraces().keySet().stream()
          .anyMatch(t -> t.isAlive() && t.getName().equals("metallum-shadercap"));
        System.out.println("PROBE reporter=" + on);
        System.exit(on == Boolean.parseBoolean(args[0]) ? 0 : 1);
      }
    }''')
    subprocess.run(['java','-m','jdk.compiler/com.sun.tools.javac.Main','ReporterProbe.java'],check=True,cwd=work)
    for envval, override, expect in [
        (None,None,False), ('',None,False), ('0',None,False),
        ('1',None,True), (None,'1',True), ('1','0',False),
    ]:
        env = dict(os.environ)
        for key in ('JAVA_TOOL_OPTIONS', 'JDK_JAVA_OPTIONS', '_JAVA_OPTIONS', 'AMETHYST_SHADER_CAP'):
            env.pop(key,None)
        if envval is not None:
            env['AMETHYST_SHADER_CAP'] = envval
        default = subprocess.check_output([str(work/'argv')], cwd=work, env=env, text=True).splitlines()
        assert default == ([prop+'0'] if not envval else [])
        flags = default + ([] if override is None else [prop+override])
        out = subprocess.run(['java','-javaagent:'+str(jar)+'=', '-Dmetallum.mc.version=26.3',*flags,
                              '-cp','.', 'ReporterProbe',str(expect).lower()],
                             capture_output=True,text=True,cwd=work,env=env,timeout=20)
        combined = out.stdout+out.stderr
        assert out.returncode == 0 and '[MetallumAgent] premain active' in combined and 'PROBE reporter='+str(expect).lower() in combined, combined
        assert ('[SHADER-AGENT] capability reporter disabled' in combined) == (not expect), combined
        print(f'env={envval!r} profile={override!r} reporter={expect}: PASS')
