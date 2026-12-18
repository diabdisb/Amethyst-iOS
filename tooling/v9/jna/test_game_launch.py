"""Host integration: actual Air version resolver/classpath/launcher/JNA, fixture game mains.
Usage: python3 test_game_launch.py PATH_TO_PATCHED_AIR PATH_TO_MAVEN_JNA_5_13_JAR
Run with Java 8+ on x86_64 Linux or arm64/x86_64 macOS. No iOS test is implied.
"""
import hashlib, json, os, platform, shutil, subprocess as sp, sys, tempfile, zipfile
from pathlib import Path

src, official = map(lambda x: Path(x).resolve(), sys.argv[1:])
assert hashlib.sha256(official.read_bytes()).hexdigest() == "66d4f819a062a51a1d5627bffc23fac55d1677f0e0a1feba144aabdd670a64bb"
javac = [shutil.which("javac")] if shutil.which("javac") else ["java", "-m", "jdk.compiler/com.sun.tools.javac.Main"]
with tempfile.TemporaryDirectory() as td:
    root = Path(td)
    classes, probe = root/"test", root/"probe"
    classes.mkdir(); probe.mkdir()
    game = root/"isolated instances"/"fresh & smooth"
    frameworks = root/"Test App.app"/"Frameworks"
    frameworks.mkdir(parents=True)
    libpath = game/"libraries"/"net/java/dev/jna/jna/5.13.0/jna-5.13.0.jar"
    libpath.parent.mkdir(parents=True)
    libpath.write_bytes(official.read_bytes())
    match = {"Darwin": "dylib", "Linux": "so"}[platform.system()]
    arch = {"x86_64": "x86-64", "amd64":"x86-64", "arm64":"aarch64", "aarch64":"aarch64"}[platform.machine().lower()]
    stem = "libairjnidispatch513"
    dylib, hostlib = frameworks/(stem+".dylib"), frameworks/(stem+"."+match)
    def install_host_dispatch():
        with zipfile.ZipFile(official) as jar:
            ext = "jnilib" if match == "dylib" else "so"
            code = jar.read("com/sun/jna/"+platform.system().lower()+"-"+arch+"/libjnidispatch."+ext)
        hostlib.write_bytes(code)
        if dylib != hostlib: dylib.touch()
    install_host_dispatch()
    pkg = src/"JavaApp/src/launcher"
    gson, = (src/"JavaApp/libs/others").glob("gson-*.jar")
    cp = os.pathsep.join(map(str, [classes, gson, src/"lwjgl.jar"]))
    def compile(*args):
        sp.run(javac + ["-source","8","-target","8","-encoding","UTF-8"]+list(map(str,args)),check=True)
    # No account secrets or JNI calls. The real account class unconditionally loads
    # a native library in <clinit>, so provide an empty host image for that import.
    sp.run(["cc","-dynamiclib" if match=="dylib" else "-shared","-fPIC","-x","c","-","-o",
            str(root/("libAmethystAccountJNI."+match))],input=b"void account_fixture(void) {}",check=True)
    driver=root/"Driver.java"; driver.write_text("""
import net.kdt.pojavlaunch.*;
import net.kdt.pojavlaunch.value.MinecraftAccount;
public class Driver {
    public static void main(String[] args) throws Throwable {
        Tools.launchMinecraft(new MinecraftAccount(),Tools.getVersionInfo(args[0]),"");
    }
}
""")
    compile("-classpath", cp, "-sourcepath", pkg, "-d", classes, driver,
            pkg/"net/kdt/pojavlaunch/PojavClassLoader.java")
    raw_probe="""
package TARGETPKG;
import java.io.File;
public class TARGETNAME {
    public static void main(String[] args) throws Exception {
        if (Boolean.getBoolean("test.noSelection")) {
            if (System.getProperty("jna.boot.library.name") != null ||
                System.getProperty("jna.noclasspath") != null) throw new AssertionError("incorrectly selected");
        } else {
            if (!"true".equals(System.getProperty("jna.noclasspath"))) throw new AssertionError("unsafe fallback");
            Class<?> nativeClass = Class.forName("com.sun.jna.Native");
            if (nativeClass.getField("POINTER_SIZE").getInt(null) != 8) throw new AssertionError("native dispatch not loaded");
            String actual = System.getProperty("jnidispatch.path");
            File expected = new File(System.getenv("BUNDLE_PATH"),"Frameworks/"+System.mapLibraryName("airjnidispatch513"));
            if (actual == null || !expected.getCanonicalFile().equals(new File(actual).getCanonicalFile()))
                throw new AssertionError("wrong dispatch "+actual);
        }
        System.out.println("FIXTURE GAME MAIN OK");
    }
}
"""
    main_classes = ["net.minecraft.client.main.Main","net.fabricmc.loader.impl.launch.knot.KnotClient","example.loader.Main"]
    for entry in main_classes:
        group, name = entry.rsplit(".",1)
        p=root/(name+".java");p.write_text(raw_probe.replace("TARGETPKG",group).replace("TARGETNAME",name))
        compile("-d",probe,p)
    versiondir=game/"versions"
    def profile(id,main,jna=None,parent=None,extra=()):
        d=versiondir/id;d.mkdir(parents=True,exist_ok=True)
        libs=[] if jna is None else [{"name":"net.java.dev.jna:jna:"+jna}]
        libs.extend(extra)
        j={"id":id,"type":"release","minecraftArguments":"--demo","mainClass":main,"libraries":libs}
        if parent: j["inheritsFrom"]=parent
        (d/(id+".json")).write_text(json.dumps(j))
        with zipfile.ZipFile(d/(id+".jar"),"w") as z:
            p=main.replace(".","/")+".class"; z.write(probe/p,p)
    env=dict(os.environ,BUNDLE_PATH=str(frameworks.parent), POJAV_GAME_DIR=str(game), POJAV_HOME=str(root))
    def run(id, no=False, fail=None):
        args=["java","-cp",cp,"-Djava.library.path="+str(root),
              "-Djava.system.class.loader=net.kdt.pojavlaunch.PojavClassLoader"]
        if no: args+=["-Dtest.noSelection=true"]
        res=sp.run(args+["Driver",id],cwd=root,env=env,stdout=sp.PIPE,stderr=sp.STDOUT,text=True)
        assert ((res.returncode!=0 and fail in res.stdout and "FIXTURE GAME MAIN OK" not in res.stdout)
                if fail else (res.returncode==0 and "FIXTURE GAME MAIN OK" in res.stdout)),res.stdout
        print("PASS",id,fail or ("legacy behavior" if no else "packaged dispatch"))
    vanilla, fabric, other = main_classes
    profile("26.4.1",vanilla,"5.17.0");run("26.4.1")
    profile("26.3",vanilla,"5.17.0")
    profile("fabric-loader-0.19.5-26.3",fabric,parent="26.3",
            extra=[{"name":"net.fabricmc:fabric-loader:0.19.5"}]);run("fabric-loader-0.19.5-26.3")
    profile("1.20.1",vanilla,"5.13.0")
    profile("Another loader",other,parent="1.20.1");run("Another loader")
    profile("No JNA",vanilla);run("No JNA",no=True)
    libpath.write_bytes(official.read_bytes()+b"changed")
    run("26.4.1",no=True)
    libpath.write_bytes(official.read_bytes())
    shadow=game/"libraries/example/copy/1/copy-1.jar";shadow.parent.mkdir(parents=True)
    shadow.write_bytes(official.read_bytes())
    profile("Ambiguous",other,"5.13.0",extra=[{"name":"example:copy:1"}]);run("Ambiguous",no=True)
    dylib.unlink();run("26.4.1",fail="Missing packaged iOS JNA dispatch")
    dylib.touch();hostlib.write_bytes(b"not a native image")
    run("fabric-loader-0.19.5-26.3",fail="Unable to locate JNA native support library")
