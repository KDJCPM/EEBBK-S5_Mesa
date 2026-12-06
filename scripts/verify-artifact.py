#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Check staged ELF architecture and expected interfaces, without loading code.

Mesa 26 links the monolithic gallium DRI megadriver into libEGL, so the
per-driver ``*_dri.so`` symlinks are only installed by the optional ``dril``
target (GLX/X11 builds). This verifier therefore requires the EGL/GLES entry
points plus a gallium library and inspects the libraries' strings for the KMD
that was compiled in.
"""
import argparse
import json
from pathlib import Path
import struct

ROOT = Path(__file__).resolve().parents[1]
EM_AARCH64 = 183


def elf_machine(header):
    return struct.unpack('<H', header[18:20])[0]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stage', type=Path, required=True)
    parser.add_argument('--profile', choices=['kgsl', 'drm'], required=True)
    args = parser.parse_args()
    profiles = json.loads((ROOT / 'profiles.json').read_text())
    prefix = args.stage / profiles['profiles'][args.profile]['prefix'].lstrip('/')
    if not prefix.is_dir():
        raise SystemExit('Missing staged prefix')
    # Symlinks such as libEGL.so.1 point at the versioned library and are the
    # names applications actually link against, so keep them for the name check.
    files = [p for p in prefix.rglob('*') if p.is_file() or p.is_symlink()]
    regular = [p for p in files if p.is_file() and not p.is_symlink()]
    elves = []
    for path in regular:
        with path.open('rb') as stream:
            header = stream.read(20)
        if header[:4] != b'\x7fELF':
            continue
        if len(header) != 20 or header[4] != 2 or header[5] != 1 or elf_machine(header) != EM_AARCH64:
            raise SystemExit('Expected little-endian ELF64 AArch64: ' + str(path))
        elves.append(path)
    if not elves:
        raise SystemExit('No staged ELF libraries')
    names = {p.name for p in files}
    for name in ['libEGL.so.1', 'libGLESv2.so.2']:
        if name not in names:
            raise SystemExit('Missing expected interface ' + name)
    gallium = [p for p in elves if p.name.startswith('libgallium')]
    if not gallium:
        raise SystemExit('Missing gallium DRI library (libgallium*)')
    image = b'\0'.join(p.read_bytes() for p in elves)
    if args.profile == 'kgsl':
        if b'/dev/kgsl-3d0' not in image:
            raise SystemExit('KGSL profile does not reference /dev/kgsl-3d0')
    else:
        if b'/dev/kgsl-3d0' in image:
            raise SystemExit('DRM profile must not contain the KGSL device path')
    if any('vulkan' in str(p.relative_to(prefix)).lower() for p in files):
        raise SystemExit('A512 artifact unexpectedly contains a Vulkan driver/interface')
    print(json.dumps({'profile': args.profile, 'elf_machine': 'AArch64',
                      'elfs': [str(p.relative_to(prefix)) for p in elves],
                      'gallium_libs': [p.name for p in gallium],
                      'kmd_marker': '/dev/kgsl-3d0' if args.profile == 'kgsl' else 'msm-only',
                      'hardware_validation': False}, indent=2))


if __name__ == '__main__':
    main()
