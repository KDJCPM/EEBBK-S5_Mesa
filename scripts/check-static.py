#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Offline structural checks; optionally inspect a prepared upstream source tree."""
import argparse
import ast
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def require(condition, message):
    if not condition:
        raise SystemExit('FAIL: ' + message)


def check_hash_file(file, base):
    lines = file.read_text().splitlines()
    require(bool(lines), 'empty hash manifest ' + file.name)
    for line in lines:
        digest, name = line.split(maxsplit=1)
        path = (base / name).resolve()
        require(path.is_relative_to(base.resolve()), 'hash path escapes root')
        require(path.is_file(), 'missing hashed file ' + name)
        require(hashlib.sha256(path.read_bytes()).hexdigest() == digest,
                'hash mismatch ' + name)
    return len(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path)
    parser.add_argument('--profile', choices=['kgsl', 'drm'], default='kgsl')
    args = parser.parse_args()
    lock = json.loads((ROOT / 'source.lock.json').read_text())
    profiles = json.loads((ROOT / 'profiles.json').read_text())
    require(lock['upstream']['url'] == 'https://gitlab.freedesktop.org/mesa/mesa.git', 'untrusted source URL')
    require(re.fullmatch('[0-9a-f]{40}', lock['upstream']['commit']), 'source commit must be full SHA-1')
    require(lock['upstream']['commit'] == 'fec8830e9c94b1d67f3d8469467d5529fb2978cd', 'unexpected pinned source')
    require(set(profiles['profiles']) == {'kgsl', 'drm'}, 'unexpected profiles')
    common = profiles['common']
    for required in ['-Dgallium-drivers=freedreno', '-Dvulkan-drivers=[]',
                     '-Dllvm=disabled', '-Dgallium-rusticl=false']:
        require(required in common, 'missing A512 build constraint ' + required)
    require('-Dfreedreno-kmds=kgsl' in profiles['profiles']['kgsl']['meson'], 'KGSL KMD not selected')
    require('-Dglx=disabled' in profiles['profiles']['kgsl']['meson'], 'KGSL display path exceeds tested scope')
    require('-Dfreedreno-kmds=msm' in profiles['profiles']['drm']['meson'], 'DRM KMD not selected')
    count = check_hash_file(ROOT / 'patches.sha256', ROOT)
    require(count == len(lock['patches']), 'patch count mismatch')
    for path in sorted((ROOT / 'scripts').glob('*.py')):
        ast.parse(path.read_text(), filename=str(path))
    workflow = (ROOT / '.github/workflows/build.yml').read_text()
    require('runs-on: ubuntu-24.04-arm' in workflow, 'build must use native ARM64 runner')
    require('permissions:\n  contents: read' in workflow, 'workflow must have read-only repository permissions')
    require('persist-credentials: false' in workflow, 'checkout must not persist credentials')
    require('pull_request_target' not in workflow, 'privileged pull-request workflow forbidden')
    for action in re.findall(r'uses:\s+([^\s]+)', workflow):
        require(re.fullmatch(r'[A-Za-z0-9_./-]+@[0-9a-f]{40}', action), 'unlocked action ' + action)
    try:
        import yaml
    except ImportError:
        print('NOTE: PyYAML unavailable; workflow token checks passed, YAML parsing skipped.')
    else:
        yaml.safe_load(workflow)
    all_patches = ''.join((ROOT / p).read_text() for p in lock['patches'])
    require('IOCTL_KGSL_GPU_COMMAND' in all_patches, 'missing genuine KGSL submit ioctl')
    require('IOCTL_KGSL_GPUMEM_ALLOC_ID' in all_patches, 'missing KGSL memory allocation')
    require('src/freedreno/vulkan/tu_device.cc' not in all_patches, 'Turnip must retain A5xx rejection')
    if args.source:
        src = args.source.resolve()
        head = subprocess.run(['git', 'rev-parse', 'HEAD'], cwd=src, text=True,
                              check=True, capture_output=True).stdout.strip()
        require(head == lock['upstream']['commit'], 'prepared source HEAD mismatch')
        devices = (src / 'src/freedreno/common/freedreno_devices.py').read_text()
        require(re.search(r'GPUId\(512\),\s*\], GPUInfo\(\s*CHIP.A5XX', devices), 'A512 must be an A5xx GPU')
        screen = (src / 'src/gallium/drivers/freedreno/freedreno_screen.c').read_text()
        require(re.search(r'case 5:\s*fd5_screen_init', screen), 'Gallium A5xx path missing')
        turnip = (src / 'src/freedreno/vulkan/tu_device.cc').read_text()
        init = turnip.split('switch (fd_dev_gen(&device->dev_id))', 1)[1].split('default:', 1)[0]
        require('case 5:' not in init and 'case 6:' in init, 'unexpected Turnip generation support')
        if args.profile == 'kgsl':
            check_hash_file(ROOT / 'overlay-files.sha256', src)
        else:
            require(not (src / 'src/freedreno/drm/kgsl').exists(), 'DRM profile must remain pristine upstream')
        subprocess.run(['git', 'diff', '--check'], cwd=src, check=True)
    print('PASS: pins, patch hashes, Python syntax, profiles, workflow and source invariants.')
    print('This check neither invokes a compiler nor proves GPU execution.')


if __name__ == '__main__':
    main()
