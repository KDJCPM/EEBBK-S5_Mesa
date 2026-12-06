#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Offline structural checks; optionally inspect a prepared pinned source tree."""
import argparse
import ast
import json
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[1]


def require(condition, message):
    if not condition:
        raise SystemExit('FAIL: ' + message)


def head(source):
    return subprocess.run(['git', 'rev-parse', 'HEAD'], cwd=source, text=True,
                          check=True, capture_output=True).stdout.strip()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path)
    parser.add_argument('--profile', choices=['kgsl', 'drm'], default='kgsl')
    args = parser.parse_args()
    lock = json.loads((ROOT / 'source.lock.json').read_text())
    profiles = json.loads((ROOT / 'profiles.json').read_text())
    require(lock['schema'] == 2, 'unexpected lock schema')
    upstream = lock['sources']['upstream']
    require(upstream['url'] == 'https://gitlab.freedesktop.org/mesa/mesa.git', 'untrusted upstream URL')
    require(upstream['commit'] == 'fec8830e9c94b1d67f3d8469467d5529fb2978cd', 'unexpected pinned upstream release')
    require(upstream['tag'] == 'mesa-26.3.1', 'unexpected upstream tag')
    fork = lock['sources']['kgsl_fork']
    require(fork['url'] == 'https://github.com/lfdevs/mesa-for-android-container.git', 'untrusted KGSL fork URL')
    require(fork['commit'] == '406c855703729224ee9eb2cbe9334f687167f99d', 'unexpected KGSL fork commit')
    require(set(lock['sources']) == {'upstream', 'kgsl_fork'}, 'unexpected source set')
    for name, value in lock['sources'].items():
        require(re.fullmatch('[0-9a-f]{40}', value['commit']), 'source commit must be a full SHA-1: ' + name)
        require(isinstance(value['source_date_epoch'], int), 'missing epoch: ' + name)
    require(lock['wayland_protocols']['commit'] == 'ee78491a237eaff9389a0ccf8680521d074407d3', 'unexpected wayland-protocols pin')
    require(lock['wayland']['commit'] == 'a9fec8dd65977c57f4039ced34327204d9b9d779', 'unexpected wayland pin')
    require(set(profiles['profiles']) == {'kgsl', 'drm'}, 'unexpected profiles')
    require(lock['profiles_source'] == {'kgsl': 'kgsl_fork', 'drm': 'upstream'}, 'profile/source mapping changed')
    for profile in profiles['profiles'].values():
        require(profile['source'] in lock['sources'], 'profile references unknown source')
    common = profiles['common']
    for required in ['-Dgallium-drivers=freedreno', '-Dvulkan-drivers=[]',
                     '-Dllvm=disabled', '-Dgallium-rusticl=false']:
        require(required in common, 'missing A512 build constraint ' + required)
    kgsl = profiles['profiles']['kgsl']
    drm = profiles['profiles']['drm']
    require('-Dfreedreno-kmds=kgsl' in kgsl['meson'], 'KGSL KMD not selected')
    require('-Dglx=disabled' in kgsl['meson'], 'KGSL display path exceeds tested scope')
    require('-Dgbm=disabled' in kgsl['meson'], 'KGSL profile must not build GBM/DRM interfaces')
    require('-Dfreedreno-kmds=msm' in drm['meson'], 'DRM KMD not selected')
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
    if args.source:
        src = args.source.resolve()
        expected = lock['sources'][profiles['profiles'][args.profile]['source']]['commit']
        require(head(src) == expected, 'prepared source HEAD does not match the profile pin')
        if args.profile == 'kgsl':
            require((src / 'src/freedreno/drm/kgsl/kgsl_pipe.c').is_file(), 'KGSL winsys missing')
            loader = (src / 'src/loader/loader.c').read_text()
            require('/dev/kgsl-3d0' in loader or 'kgsl' in loader, 'loader lacks KGSL detection')
            surfaceless = (src / 'src/egl/drivers/dri2/platform_surfaceless.c').read_text()
            require('/dev/kgsl-3d0' in surfaceless, 'surfaceless platform lacks the KGSL path')
            helper = (src / 'src/gallium/auxiliary/target-helpers/drm_helper.h').read_text()
            require('kgsl' in helper, 'gallium helper lacks the KGSL descriptor alias')
            opts = (src / 'meson.options').read_text()
            require("'kgsl'" in opts.split("'freedreno-kmds'", 1)[1][:400], 'meson lacks freedreno-kmds=kgsl')
        else:
            require(not (src / 'src/freedreno/drm/kgsl').exists(), 'DRM profile must remain pristine upstream')
            # .eebbk-prepared.json is an untracked provenance stamp, not a source edit.
            status = subprocess.run(['git', 'status', '--porcelain', '--untracked-files=no'], cwd=src, text=True,
                                    check=True, capture_output=True).stdout.strip()
            require(status == '', 'DRM profile source must be pristine')
            devices = (src / 'src/freedreno/common/freedreno_devices.py').read_text()
            require(re.search(r'GPUId\(512\),\s*\], GPUInfo\(\s*CHIP.A5XX', devices), 'A512 must be an A5xx GPU')
            screen = (src / 'src/gallium/drivers/freedreno/freedreno_screen.c').read_text()
            require(re.search(r'case 5:\s*fd5_screen_init', screen), 'Gallium A5xx path missing')
            turnip = (src / 'src/freedreno/vulkan/tu_device.cc').read_text()
            init = turnip.split('switch (fd_dev_gen(&device->dev_id))', 1)[1].split('default:', 1)[0]
            require('case 5:' not in init and 'case 6:' in init, 'unexpected Turnip generation support')
    print('PASS: pins, profile/source mapping, Python syntax, workflow and source invariants.')
    print('This check neither invokes a compiler nor proves GPU execution.')


if __name__ == '__main__':
    main()
