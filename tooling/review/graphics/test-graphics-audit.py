#!/usr/bin/env python3
"""Host regressions on exact patched source; no UIKit, actual graphics driver, or device needed."""
import re
import subprocess as sp
import sys
import tempfile
from pathlib import Path

root = Path(sys.argv[1]).resolve()

def file(path):
    return (root/path).read_text()

def fn(source, signature):
    start = source.index(signature)
    return source[start:source.index('\n}',start)+2]

def build(directory, files, flags=()):
    for path, data in files.items():
        (directory/path).write_text(data)
    sp.run(['cc','-D_GNU_SOURCE','-Wall','-Wextra','-Werror','-std=c11',*flags,
            *(str(path) for path in files if path.endswith('.c')),'-o','test'],
           cwd=directory, check=True)
    sp.run(['./test'], cwd=directory, check=True)

with tempfile.TemporaryDirectory() as work:
    wd=Path(work)
    code=file('Natives/shaderc_shim.c')
    start=code.index('size_t expanded_size = 0;')
    end=code.index('                fprintf(stderr,',start)
    commit=code[start:end]+'\n}'
    build(wd, {'include-test.c': '''
#include <assert.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include "shaderc_include.h"
typedef struct { const char *name; size_t nlen; const char *text; size_t len; } include;
static int releases, fail_next_alloc;
void *__real_malloc(size_t);
void *__wrap_malloc(size_t n) {
    if (fail_next_alloc) { fail_next_alloc = 0; return NULL; }
    return __real_malloc(n);
}
static void *resolve(void *data, const char *name, int type, const char *from, size_t depth) {
    (void)from;
    assert(type == AME_INCLUDE_TYPE_STANDARD && depth == 0 && !strcmp(name,"test.glsl"));
    return data;
}
static void release_result(void *data, void *result) { assert(data == result); releases++; }
static void check(const char *original, include *inc_ud, int success) {
    const char *source = original;
    const char *input_file = "main.glsl";
    size_t len = strlen(original), source_size = len;
    ame_include_resolver_fn inc_resolver = resolve;
    ame_include_releaser_fn inc_releaser = release_result;
    char *ame_expanded_local;
''' + commit + '''
    if (success) {
        assert(ame_expanded_local && source_size == strlen(source) && strstr(source,"vec4 testColor"));
    } else {
        assert(!ame_expanded_local && source == original && source_size == len);
    }
    free(ame_expanded_local);
}
int main(void) {
    static const char body[]="vec4 testColor;";
    include ok={"test.glsl",9,body,sizeof(body)-1};
    assert(ame_source_has_include("# include <test.glsl>",21));
    assert(!ame_source_has_include("#define FOO 0",13));
    check("#include <test.glsl>\\n", &ok, 1);
    check("  # \\tinclude <test.glsl>\\n", &ok, 1);
    /* Ordinary compiler-input fallback when no expansion is applicable. */
    check("void main() {}", &ok, 0);
    fail_next_alloc = 1;
    check("#include <test.glsl>\\n", &ok, 0);
    assert(releases == 2);
}
'''}, ['-I',str(root/'Natives'),str(root/'Natives/shaderc_include.c'),'-Wl,--wrap=malloc'])
    print("Shader include: spaced/ordinary directives, byte lengths and ownership, original fallback PASS",flush=True)

    code=file('Natives/sdl3_hook.m')
    dispatch=fn(code,'static bool ame_SDL_GL_LoadLibrary(const char *path) {')
    eg=file('Natives/egl_bridge.m')
    body=fn(eg,'void* pojavCreateContext(basic_render_window_t* contextSrc) {')
    check=body[body.index('    if (initResult != 0'):body.index('    NSLog(@"[egl_bridge] OpenGL path: creating')]
    build(wd, {'load-test.c': '''
#include <stdbool.h>
#include <stddef.h>
#include <assert.h>
#include <string.h>
#define NSDebugLog(...) ((void)0)
#define NSLog(...) ((void)0)
static char g_lwjglGLLibPath[64];
static int calls;
static bool inited;
#define strlcpy local_strlcpy
static size_t local_strlcpy(char *out,const char *in,size_t n) {
    size_t len=strlen(in);
    if(n){size_t m=len<n-1?len:n-1; memcpy(out,in,m); out[m]='\\0';}
    return len;
}
static int pojavInitOpenGLForSDL3(void) {
    if (inited) return 0;
    if (++calls == 1) return 1;
    inited = true;
    return 0;
}
''' + dispatch + '''
static void *check_context(int initResult, bool br_init_context) {
''' + check + '''
    return (void *)1;
}
int main(void) {
    assert(!ame_SDL_GL_LoadLibrary("libGL"));
    assert(ame_SDL_GL_LoadLibrary("libGL"));
    assert(ame_SDL_GL_LoadLibrary("libGL"));
    assert(calls==2 && !strcmp(g_lwjglGLLibPath,"libGL"));
    assert(!check_context(1,true) && !check_context(0,false) && check_context(0,true));
}
'''})
    print("SDL GL load failure, retry, success memoization, and context guard PASS",flush=True)

    h=file('Natives/ctxbridges/bridge_tbl.h')
    tls=h[h.index('extern __thread'):h.index('extern __thread')+h[h.index('extern __thread'):].index('\n}')+2]
    eg=file('Natives/egl_bridge.m')
    definition=re.search(r'^__thread .*?;',eg,re.M).group()
    get=fn(eg,'void* pojavGetCurrentContext() {')
    build(wd, {
        'shared.h':'#pragma once\n#include <stddef.h>\ntypedef struct {int id;} basic_render_window_t;\n'+tls,
        'backend.c': '#include "shared.h"\nvoid make(basic_render_window_t *v){currentBundle=v;}',
        'dispatcher.c':'#include "shared.h"\n'+definition+'\n'+get,
        'tls-test.c':'''
#include <pthread.h>
#include <assert.h>
#include "shared.h"
void make(basic_render_window_t *);
void *pojavGetCurrentContext(void);
static basic_render_window_t a={1}, b={2};
static void *other(void *unused) {
    (void)unused;
    assert(!pojavGetCurrentContext());
    make(&b);
    assert(pojavGetCurrentContext()==&b);
    make(NULL);
    assert(!pojavGetCurrentContext());
    return NULL;
}
int main(void) {
    pthread_t t;
    assert(!pojavGetCurrentContext());
    make(&a);
    assert(pojavGetCurrentContext()==&a);
    assert(!pthread_create(&t,NULL,other,NULL));
    assert(!pthread_join(t,NULL));
    assert(pojavGetCurrentContext()==&a);
}
'''},['-pthread'])
    print("GL context dispatch observes backend writes across C units, not across threads PASS",flush=True)

    vg=file('Natives/ctxbridges/virgl_server.m')
    abi=re.search(r'^typedef .* EGLint;',vg,re.M).group()
    block=re.search(r'^    const EGLint (?:config_attribs|pbuffer_attribs|ctx_attribs)\[\] = \{.*?^    \};',vg,re.M|re.S)
    attrs='\n'.join(re.findall(r'^    const EGLint (?:config_attribs|pbuffer_attribs|ctx_attribs)\[\] = \{.*?^    \};',vg,re.M|re.S))
    constants='\n'.join(re.findall(r'^#define AME_VS_.*? .*?0x[0-9A-Fa-f]+$',vg,re.M))
    build(wd, {'virgl-test.c': '#include <stdint.h>\n#include <assert.h>\n'+abi+'\n'+constants+'''
_Static_assert(sizeof(EGLint)==4,"EGL 1.5 attribute width");
int main(void) {
''' + attrs + '''
    assert(config_attribs[0]==0x3033 && config_attribs[1]==1 && config_attribs[2]==0x3040);
    assert(pbuffer_attribs[0]==0x3057 && pbuffer_attribs[1]==1 && pbuffer_attribs[4]==0x3038);
    assert(ctx_attribs[0]==0x3098 && ctx_attribs[1]==3 && ctx_attribs[2]==0x3038);
}
'''})
    print("VirGL config, pbuffer, and context attributes use EGLint array layout PASS",flush=True)

    g=file('Natives/ctxbridges/gl4es_family_boot.m')
    boot=fn(g,'void ame_gap_gl4es_family_boot(void) {')
    build(wd,{'gl4es-test.c':'''
#include <stdbool.h>
#include <stdlib.h>
#include <string.h>
#include <assert.h>
#define NSLog(...) ((void)0)
#define RENDERER_NAME_GL4ESZL2 "zl2"
#define RENDERER_NAME_NGGL4ES "ng"
#define RENDERER_NAME_VGPU "vgpu"
static int calls;
static bool ame_gap_gl4es_family_init(const char *lib) {
    assert(!strcmp(lib,RENDERER_NAME_GL4ESZL2) || !strcmp(lib,RENDERER_NAME_NGGL4ES));
    return ++calls > 1;
}
''' + boot + '''
int main(void) {
    setenv("AMETHYST_RENDERER","other",1);
    ame_gap_gl4es_family_boot();
    assert(calls==0);
    setenv("AMETHYST_RENDERER","ng",1);
    ame_gap_gl4es_family_boot();
    assert(calls==1);
    ame_gap_gl4es_family_boot();
    assert(calls==2);
    ame_gap_gl4es_family_boot();
    assert(calls==2);
}
'''})
    print("GL4ES deferred bootstrap retries then memoizes reported success PASS",flush=True)
