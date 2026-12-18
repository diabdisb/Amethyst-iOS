#define _XOPEN_SOURCE 700
#if defined(__APPLE__)
#define _DARWIN_C_SOURCE 1 /* Darwin exposes mkdtemp outside strict X/Open. */
#endif
#include "AirGameDirLink.h"
#include <assert.h>
#include <fcntl.h>
#include <limits.h>

static void join(char *buf, const char *root, const char *leaf) {
    int len = snprintf(buf,PATH_MAX,"%s/%s",root,leaf);
    assert(len > 0 && len < PATH_MAX);
}

int main(void) {
    char dir[]="/tmp/air-link-check-XXXXXX";
    assert(mkdtemp(dir));
    char alias[PATH_MAX], a[PATH_MAX], b[PATH_MAX], data[PATH_MAX], missing[PATH_MAX];
    join(alias,dir,"Game Directory");join(a,dir,"Profile A");join(b,dir,"Profile B");join(missing,dir,"missing");
    assert(mkdir(a,0700)==0 && mkdir(b,0700)==0 && mkdir(alias,0700)==0);
    join(data,alias,"world.dat");
    int fd=open(data,O_WRONLY|O_CREAT,0600); assert(fd>=0);
    assert(write(fd,"world data",10)==10); assert(close(fd)==0);
    assert(AirSetGameDirLink(alias,a)==EEXIST);
    assert(access(data,F_OK)==0); assert(unlink(data)==0); assert(rmdir(alias)==0);
    fd=open(alias,O_WRONLY|O_CREAT,0600); assert(fd>=0); assert(close(fd)==0);
    assert(AirSetGameDirLink(alias,a)==EEXIST); assert(unlink(alias)==0);
    assert(AirSetGameDirLink(alias,a)==0);
    assert(AirSetGameDirLink(alias,a)==0);
    assert(AirSetGameDirLink(alias,missing)==ENOENT);
    struct stat expected, actual;
    assert(stat(a,&expected)==0 && stat(alias,&actual)==0 && expected.st_ino==actual.st_ino);
    assert(AirSetGameDirLink(alias,b)==0);
    assert(stat(b,&expected)==0 && stat(alias,&actual)==0 && expected.st_ino==actual.st_ino);
    assert(rmdir(b)==0);
    assert(AirSetGameDirLink(alias,a)==0);
    assert(unlink(alias)==0 && rmdir(a)==0 && rmdir(dir)==0);
    puts("PASS legacy folder/file preserved, existing link retained on error, switched atomically, repaired broken link");
    return 0;
}
