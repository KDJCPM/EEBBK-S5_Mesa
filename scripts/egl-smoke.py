#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Target-device EGL/GLES2 clear/readback test. Does not compile anything."""
import argparse
import ctypes as C
import json
from pathlib import Path
import re
import sys


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--prefix', type=Path, default=Path('/opt/eebbk-mesa-kgsl'))
    parser.add_argument('--expect-gpu', default='512')
    args = parser.parse_args()
    egl = C.CDLL(str(args.prefix / 'lib/libEGL.so.1'))
    gl = C.CDLL(str(args.prefix / 'lib/libGLESv2.so.2'))
    ptr, integer, uint = C.c_void_p, C.c_int, C.c_uint
    signatures = {
        'eglGetPlatformDisplay': (ptr, [uint, ptr, C.POINTER(C.c_ssize_t)]),
        'eglInitialize': (uint, [ptr, C.POINTER(integer), C.POINTER(integer)]),
        'eglBindAPI': (uint, [uint]),
        'eglChooseConfig': (uint, [ptr, C.POINTER(integer), C.POINTER(ptr), integer, C.POINTER(integer)]),
        'eglCreatePbufferSurface': (ptr, [ptr, ptr, C.POINTER(integer)]),
        'eglCreateContext': (ptr, [ptr, ptr, ptr, C.POINTER(integer)]),
        'eglMakeCurrent': (uint, [ptr, ptr, ptr, ptr]),
        'eglDestroyContext': (uint, [ptr, ptr]),
        'eglDestroySurface': (uint, [ptr, ptr]),
        'eglTerminate': (uint, [ptr]),
        'eglGetError': (uint, []),
        'eglQueryString': (C.c_char_p, [ptr, integer])
    }
    for name, (ret, params) in signatures.items():
        function = getattr(egl, name)
        function.restype, function.argtypes = ret, params
    gl.glGetString.restype, gl.glGetString.argtypes = C.c_char_p, [uint]
    gl.glClearColor.argtypes = [C.c_float] * 4
    gl.glClear.argtypes = [uint]
    gl.glReadPixels.argtypes = [integer, integer, integer, integer, uint, uint, ptr]
    gl.glFinish.argtypes = []
    gl.glGetError.restype, gl.glGetError.argtypes = uint, []
    display = egl.eglGetPlatformDisplay(0x31DD, None, None)
    major, minor, count, config = integer(), integer(), integer(), ptr()
    surface = context = None

    def check(value, stage):
        if not value:
            raise RuntimeError(stage + ': EGL error ' + hex(egl.eglGetError()))
        return value

    check(display, 'get surfaceless display')
    try:
        check(egl.eglInitialize(display, C.byref(major), C.byref(minor)), 'initialize')
        check(egl.eglBindAPI(0x30A0), 'bind GLES')
        attributes = (integer * 13)(0x3033, 1, 0x3040, 4, 0x3024, 8,
                                    0x3023, 8, 0x3022, 8, 0x3021, 8, 0x3038)
        check(egl.eglChooseConfig(display, attributes, C.byref(config), 1, C.byref(count)), 'choose config')
        check(count.value, 'find config')
        pbuffer = (integer * 5)(0x3057, 8, 0x3056, 8, 0x3038)
        surface = check(egl.eglCreatePbufferSurface(display, config, pbuffer), 'create pbuffer')
        context_attr = (integer * 3)(0x3098, 2, 0x3038)
        context = check(egl.eglCreateContext(display, config, None, context_attr), 'create context')
        check(egl.eglMakeCurrent(display, surface, surface, context), 'make current')
        renderer = (gl.glGetString(0x1F01) or b'').decode(errors='replace')
        version = (gl.glGetString(0x1F02) or b'').decode(errors='replace')
        if any(s in renderer.lower() for s in ['llvmpipe', 'softpipe', 'swrast', 'lavapipe']):
            raise RuntimeError('Software fallback is not a GPU success: ' + renderer)
        if not re.search(r'(?:FD|Adreno).*' + re.escape(args.expect_gpu), renderer, re.I):
            raise RuntimeError('Unexpected renderer: ' + renderer)
        gl.glClearColor(0.25, 0.5, 0.75, 1.0)
        gl.glClear(0x4000)
        gl.glFinish()
        pixel = (C.c_ubyte * 4)()
        gl.glReadPixels(0, 0, 1, 1, 0x1908, 0x1401, pixel)
        if gl.glGetError() or any(abs(a - b) > 2 for a, b in zip(pixel, [64, 128, 191, 255])):
            raise RuntimeError('GL clear/readback failed: ' + str(list(pixel)))
        print(json.dumps({'test': 'EGL surfaceless GLES2 clear/readback',
                          'egl_version': f'{major.value}.{minor.value}',
                          'renderer': renderer, 'gl_version': version,
                          'rgba': list(pixel), 'result': 'pass',
                          'scope': 'One process; not a conformance, display or stability guarantee'}, indent=2))
    finally:
        egl.eglMakeCurrent(display, None, None, None)
        if context:
            egl.eglDestroyContext(display, context)
        if surface:
            egl.eglDestroySurface(display, surface)
        egl.eglTerminate(display)


if __name__ == '__main__':
    try:
        main()
    except (OSError, RuntimeError) as error:
        print(json.dumps({'result': 'fail', 'error': str(error)}), file=sys.stderr)
        raise SystemExit(1)
