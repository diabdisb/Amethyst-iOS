#!/usr/bin/env python3
"""Actual GPU-API regression. Mesa baseline: EGL_PLATFORM=surfaceless python3 <this file>.
Select dynamic libraries with EGL_LIB and GL_LIB. DESKTOP_GL=1 tests desktop GL.
Configure the target's EGL platform separately; a Mesa pass does not validate ANGLE/Metal.
Exit 0 = pass; context, compile, bind or draw failures all exit nonzero.
"""
import ctypes as C
import os

U, I, P, S, N = C.c_uint, C.c_int, C.c_void_p, C.c_char_p, C.c_ssize_t
desktop = os.environ.get("DESKTOP_GL") == "1"
egl = C.CDLL(os.environ.get("EGL_LIB", "libEGL.so.1"))
gl = C.CDLL(os.environ.get("GL_LIB", "libGL.so.1" if desktop else "libGLESv2.so.2"))
egl.eglGetProcAddress.argtypes = [S]
egl.eglGetProcAddress.restype = P

def api(lib, name, ret, *args):
    fn = getattr(lib, name, None)
    if fn is None:
        ptr = egl.eglGetProcAddress(name.encode())
        if not ptr:
            raise RuntimeError("missing entry point " + name)
        fn = C.CFUNCTYPE(ret, *args)(ptr)
    else:
        fn.argtypes, fn.restype = args, ret
    return fn

def e(name, ret, *args):
    return api(egl, "egl" + name, ret, *args)

def g(name, ret, *args):
    return api(gl, "gl" + name, ret, *args)

def attrs(*ints):
    return (I * (len(ints)+1))(*ints, 0x3038)

def require(ok, msg):
    if not ok:
        raise RuntimeError(msg)

get_egl_error = e("GetError", U)
d = e("GetDisplay", P, P)(None)
require(d and e("Initialize", U, P, P, P)(d, None, None), "EGL display/init failed")
require(e("BindAPI", U, U)(0x30A2 if desktop else 0x30A0), "EGL API unavailable")
cfg, count = P(), I()
choose = e("ChooseConfig", U, P, P, P, I, P)
require(choose(d, attrs(0x3033, 1, 0x3040, 8 if desktop else 0x40,
                        0x3024, 8, 0x3023, 8, 0x3022, 8, 0x3021, 8),
               C.byref(cfg), 1, C.byref(count)) and count.value == 1, "EGL config failed")
surface = e("CreatePbufferSurface", P, P, P, P)(d, cfg, attrs(0x3057, 4, 0x3056, 4))
context = e("CreateContext", P, P, P, P, P)(
    d, cfg, None, attrs(0x3098, 4 if desktop else 3, 0x30FB, 3 if desktop else 2))
if not (surface and context and e("MakeCurrent", U, P, P, P, P)(d, surface, surface, context)):
    raise RuntimeError(f"EGL context failed: 0x{get_egl_error():x} (requires GLES 3.2 or GL 4.3)")

print("GL:", g("GetString", S, U)(0x1F02), "renderer:", g("GetString", S, U)(0x1F01))
error = g("GetError", U)
def name(kind):
    out = U()
    g("Gen" + kind, None, I, P)(1, C.byref(out))
    require(out.value, f"glGen{kind} failed")
    return out.value

g("BindVertexArray", None, U)(name("VertexArrays"))
g("Viewport", None, I, I, I, I)(0, 0, 4, 4)
header = "#version 330 core\n" if desktop else "#version 320 es\nprecision highp float; precision highp int;\n"
precision = "" if desktop else "highp "

def verify(kind, handle, status):
    out = I()
    g("Get" + kind + "iv", None, U, U, P)(handle, status, C.byref(out))
    if not out.value:
        log = C.create_string_buffer(4096)
        g("Get" + kind + "InfoLog", None, U, I, P, P)(handle, len(log), None, log)
        raise RuntimeError(f"{kind}: {log.value.decode(errors='replace')}")

def shader(stage, body):
    handle = g("CreateShader", U, U)(stage)
    src = S((header + body).encode())
    g("ShaderSource", None, U, I, C.POINTER(S), P)(handle, 1, C.byref(src), None)
    g("CompileShader", None, U)(handle)
    verify("Shader", handle, 0x8B81)
    return handle

def draw(label, expected):
    rgba = (C.c_ubyte * 4)()
    g("DrawArrays", None, U, I, I)(4, 0, 3)
    g("ReadPixels", None, I, I, I, I, U, U, P)(0, 0, 1, 1, 0x1908, 0x1401, rgba)
    err = error()
    require(not err and abs(rgba[0]-expected) <= 1 and tuple(rgba)[1:] == (0,0,255),
            f"{label}: expected ({expected},0,0,255), got {tuple(rgba)}, GL error 0x{err:x}")

alignment = I()
g("GetIntegerv", None, U, P)(0x919F, C.byref(alignment))
err = error()
require(not err and 0 < alignment.value <= 1048576, "Texture buffer offset alignment unavailable")
offset = alignment.value * 16  # both alignment and texel-size aligned
for integer in (False, True):
    fmt, typename = (0x8D82, "RGBA32I") if integer else (0x8814, "RGBA32F")
    sampler = "isamplerBuffer" if integer else "samplerBuffer"
    scale = "/255.0" if integer else ""
    v = shader(0x8B31, f"uniform {precision}{sampler} source; flat out float red;\n"
               "void main(){vec2 pts[3]=vec2[3](vec2(-1,-1),vec2(3,-1),vec2(-1,3));"
               "gl_Position=vec4(pts[gl_VertexID],0,1);"
               f"red=float(texelFetch(source,1).r){scale};" + "}")
    f = shader(0x8B30, "flat in float red; out vec4 color;"
               "void main(){color=vec4(red,0,0,1);}")
    p = g("CreateProgram", U)()
    for s in (v,f):
        g("AttachShader", None, U, U)(p,s)
    g("LinkProgram", None, U)(p)
    verify("Program", p, 0x8B82)
    g("UseProgram", None, U)(p)
    t = 0x8C2A # GL_TEXTURE_BUFFER
    buf, tex = name("Buffers"), name("Textures")
    g("BindBuffer",None,U,U)(t,buf)
    g("BindTexture",None,U,U)(t,tex)
    data = C.create_string_buffer(offset+32)
    def value(red):
        return C.c_int32(red) if integer else C.c_float(red/255)
    C.memmove(C.addressof(data)+16,C.byref(value(41)),4)
    C.memmove(C.addressof(data)+offset+16,C.byref(value(103)),4)
    g("BufferData",None,U,N,P,U)(t,len(data),data,0x88E8)
    g("TexBuffer",None,U,U,U)(t,fmt,buf)
    draw(typename+" whole buffer",41)
    g("TexBufferRange",None,U,U,U,N,N)(t,fmt,buf,offset,32)
    draw(typename+" nonzero range",103)
    g("BufferSubData",None,U,N,N,P)(t,offset+16,4,C.byref(value(211)))
    draw(typename+" update in range",211)
print("PASS: float and signed integer vertex texelFetch; whole, range and updated buffer")
