#include "AirJvmPreflight.h"
#include <assert.h>

static int release(const char *s) {
    FILE *f = fopen("release", "w"); assert(f);
    fputs(s, f); fclose(f);
    return AirRuntimeFeature("release");
}
int main(void) {
    assert(!AirRuntimeFeature("does-not-exist"));
    assert(release("JAVA_VERSION=\"1.8.0_282\"\n") == 8);
    assert(release("JAVA_VERSION=\"21.0.5\"\n") == 21);
    assert(release("JAVA_VERSION_DATE=\"2026\"\nJAVA_VERSION=\"25\"\n") == 25);
    assert(release("JAVA_VERSION=\"26-ea+14\"\n") == 26);
    assert(!release("JAVA_VERSION=\"25oops\"\n"));
    char path[PATH_MAX];
    assert(!AirMissingAgent("-Dfoo=1",path,sizeof path));
    assert(!AirMissingAgent("-javaagent:release=keep=a",path,sizeof path));
    assert(AirMissingAgent("-javaagent:bad.jar=private=value",path,sizeof path));
    assert(!strcmp(path,"bad.jar"));
    assert(AirMissingAgent("-javaagent:=secret",path,sizeof path) && !*path);
    assert(AirMissingAgent("-javaagent:.",path,sizeof path));
    assert(AirMissingAgent("-javaagent...",
        path,sizeof path) == 0);
    assert(AirMissingAgent("-javaagent:absolute.jar",path,3) && !*path);
    assert(rename("release", "path with spaces.jar") == 0);
    assert(!AirMissingAgent("-javaagent:path with spaces.jar=a",path,sizeof path));
    char *p = realpath("path with spaces.jar", NULL); assert(p);
    char arg[PATH_MAX+20]; snprintf(arg,sizeof arg,"-javaagent:%s",p); free(p);
    assert(!AirMissingAgent(arg,path,sizeof path));
    return 0;
}
