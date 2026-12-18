#!/usr/bin/env python3
"""Run the renderer presentation entry point on a host with stub Mesa/Core Graphics.

The test replaces only the Objective-C UIKit main-queue block with a queue stub;
allocation, binding, snapshot creation and single-pending-frame policy are the
actual patched C bodies. Apple graphics integration still requires a device.
"""
from pathlib import Path
import subprocess
import sys
import tempfile

root = Path(sys.argv[1])
src = (root / "Natives/ctxbridges/osm_bridge.m").read_text()
first = src[src.index("static bool osm_frame_layout("):src.index("\nvoid osm_make_current(")]
functions = src[src.index("static atomic_flag osm_present_pending"):src.index("\nvoid osm_swap_interval(")]
queue = """    dispatch_async(dispatch_get_main_queue(), ^{
        SurfaceViewController.surface.layer.contents = (__bridge id)image;
        CGImageRelease(image);
        osm_finish_presentation();
    });"""
assert functions.count(queue) == 1, "review the real release and latch ordering before updating the host stub"
functions = functions.replace(queue, "    fake_enqueue(image);")

harness = r"""
#include <assert.h>
#include <limits.h>
#include <stdbool.h>
#include <stdatomic.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
typedef long CFIndex;
typedef struct Color { unsigned refs; } *CGColorSpaceRef;
typedef struct Data { unsigned refs; size_t len; unsigned char rgba[]; } *CFDataRef;
typedef struct Provider { unsigned refs; CFDataRef data; } *CGDataProviderRef;
typedef struct Image {
    unsigned refs;
    size_t width, height, stride;
    CGColorSpaceRef color;
    CGDataProviderRef provider;
} *CGImageRef;
static enum { FAIL_NONE, FAIL_DATA, FAIL_PROVIDER, FAIL_IMAGE, FAIL_BIND } failure;
static unsigned data_live, providers_live, images_live;
static int windowWidth, windowHeight;
enum {
    GL_UNSIGNED_BYTE = 0x1401,
    OSMESA_ROW_LENGTH = 16,
    OSMESA_Y_UP = 17,
    kCGBitmapByteOrderDefault = 0,
    kCGImageAlphaNoneSkipLast = 5,
    kCGRenderingIntentDefault = 0,
    FALSE = 0
};
#define kCFAllocatorDefault NULL

static CFDataRef CFDataCreate(void *unused, const unsigned char *p, CFIndex n) {
    (void)unused;
    if (failure == FAIL_DATA) return NULL;
    CFDataRef d = malloc(sizeof(*d) + n);
    assert(d);
    *d = (struct Data){1, (size_t)n};
    memcpy(d->rgba, p, n);
    data_live++;
    return d;
}
static void CFRelease(CFDataRef d) {
    assert(d->refs > 0);
    if (!--d->refs) {
        data_live--;
        free(d);
    }
}
static CGDataProviderRef CGDataProviderCreateWithCFData(CFDataRef d) {
    if (failure == FAIL_PROVIDER) return NULL;
    CGDataProviderRef p = malloc(sizeof(*p));
    assert(p);
    *p = (struct Provider){1, d};
    d->refs++;
    providers_live++;
    return p;
}
static void CGDataProviderRelease(CGDataProviderRef p) {
    assert(p->refs > 0);
    if (!--p->refs) {
        CFRelease(p->data);
        providers_live--;
        free(p);
    }
}
static CGImageRef CGImageCreate(size_t width, size_t height, size_t bits,
    size_t bpp, size_t stride, CGColorSpaceRef color, int info,
    CGDataProviderRef provider, const void *decode, int interpolate, int intent) {
    (void)info; (void)decode; (void)interpolate; (void)intent;
    assert(bits==8 && bpp==32 && stride==width*4 && provider->data->len==stride*height);
    if (failure == FAIL_IMAGE) return NULL;
    CGImageRef image = malloc(sizeof(*image));
    assert(image);
    *image = (struct Image){1, width, height, stride, color, provider};
    color->refs++;
    provider->refs++;
    images_live++;
    return image;
}
static void CGImageRelease(CGImageRef image) {
    assert(image->refs > 0);
    if (!--image->refs) {
        image->color->refs--;
        CGDataProviderRelease(image->provider);
        images_live--;
        free(image);
    }
}
typedef struct { void *context; uint32_t width, height; CGColorSpaceRef color_space; void *buffer; } osm_render_window_t;
typedef union { osm_render_window_t osm; } basic_render_window_t;
static basic_render_window_t *currentBundle;
static void *bound;
static unsigned finishes, enqueued;
static CGImageRef queued, displayed;
static bool bind_mock(void *ctx, void *buffer, unsigned type, int w, int h) {
    assert(ctx && buffer && type==GL_UNSIGNED_BYTE && w>0 && h>0);
    if (failure==FAIL_BIND) return false;
    bound = buffer;
    return true;
}
static void pixel_store_mock(int key, int value) {
    assert((key==OSMESA_ROW_LENGTH && value==windowWidth) ||
           (key==OSMESA_Y_UP && value==0));
}
static void finish_mock(void) {
    assert(currentBundle && bound==currentBundle->osm.buffer);
    finishes++;
}
static struct {
    bool (*OSMesaMakeCurrent)(void *,void *,unsigned,int,int);
    void (*OSMesaPixelStore)(int,int);
    void (*glFinish)(void);
} handle = {bind_mock, pixel_store_mock, finish_mock};
static void fake_enqueue(CGImageRef image) { assert(!queued); queued = image; enqueued++; }
"""
cases = r"""
static void fake_present(void) {
    assert(queued);
    if (displayed) CGImageRelease(displayed);
    displayed = queued;
    displayed->refs++; /* layer owns the image after the callback releases its copy */
    CGImageRelease(queued);
    queued = NULL;
    osm_finish_presentation();
}
static unsigned char pixel(CGImageRef image) {
    return image->provider->data->rgba[0];
}
int main(void) {
    struct Color color={1};
    basic_render_window_t bundle={.osm={.context=&color,.color_space=&color}};
    size_t stride, bytes;
    assert(!osm_frame_layout(0, 3, &stride, &bytes));
    assert(!osm_frame_layout(UINT32_MAX, UINT32_MAX, &stride, &bytes));
    windowWidth=2; windowHeight=2;
    osm_swap_buffers();
    assert(!queued && !finishes);
    currentBundle=&bundle;
    assert(osm_apply_current_ll());
    memset(bundle.osm.buffer, 0x17, 16);
    osm_swap_buffers();
    assert(queued && pixel(queued)==0x17 && queued->width==2 && queued->height==2 && queued->stride==8);

    /* A subsequent render may change the live drawable before either UI callback or CA reads the frame. */
    memset(bundle.osm.buffer, 0x25, 16);
    osm_swap_buffers();
    assert(queued && pixel(queued)==0x17 && enqueued==1 && images_live==1);

    /* Resize replaces the real original allocation without affecting pending or displayed image bytes. */
    windowWidth=4; windowHeight=3;
    osm_swap_buffers();
    assert(queued->width==2 && queued->height==2 && pixel(queued)==0x17);
    assert(bundle.osm.width==4 && bundle.osm.height==3 && enqueued==1 && images_live==1);
    fake_present();
    memset(bundle.osm.buffer, 0x32, 48);
    osm_swap_buffers();
    assert(displayed->width==2 && pixel(displayed)==0x17);
    assert(queued->width==4 && queued->height==3 && queued->stride==16 && pixel(queued)==0x32);
    fake_present();

    /* Invalid size and failed drawable binds don't change the renderer's dimensions or allocation. */
    void *previous=bundle.osm.buffer;
    windowWidth=8; windowHeight=6; failure=FAIL_BIND;
    osm_swap_buffers();
    assert(!queued && previous==bundle.osm.buffer && bound==previous && bundle.osm.width==4 && bundle.osm.height==3);
    windowWidth=0; failure=FAIL_NONE;
    osm_swap_buffers();
    assert(!queued && previous==bundle.osm.buffer);
    windowWidth=4; windowHeight=3;

    /* Every failed snapshot allocation frees partial state and permits a later presentation. */
    for (failure=FAIL_DATA; failure<=FAIL_IMAGE; failure++) {
        osm_swap_buffers();
        assert(!queued && images_live==1 && providers_live==1 && data_live==1);
    }
    failure=FAIL_NONE;
    osm_swap_buffers();
    assert(queued && pixel(queued)==0x32 && enqueued==3);
    fake_present();
    assert(finishes==8);

    free(bundle.osm.buffer);
    color.refs--; /* bridge can release color while display's image is retained */
    assert(color.refs==1 && pixel(displayed)==0x32);
    CGImageRelease(displayed);
    assert(!images_live && !providers_live && !data_live && !color.refs);
}
"""
with tempfile.TemporaryDirectory() as work:
    source = Path(work) / "osmesa-present-test.c"
    binary = Path(work) / "osmesa-present-test"
    source.write_text(harness + first + functions + cases)
    subprocess.run(
        ["cc", "-std=c11", "-Wall", "-Wextra", "-Werror", str(source), "-o", str(binary)], check=True)
    subprocess.run([str(binary)], check=True)
print("OSMesa frame lifetime, resize, backlog, and allocation failures: PASS (host mocks)")
