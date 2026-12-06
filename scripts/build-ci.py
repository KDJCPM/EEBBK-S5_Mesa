#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Compile only on a native ARM64 GitHub-hosted Actions runner."""
import argparse
import gzip
import hashlib
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def run(argv, cwd=ROOT, env=None, capture=False):
    result = subprocess.run([str(x) for x in argv], cwd=cwd, env=env, check=True,
                            text=True, stdout=subprocess.PIPE if capture else None)
    return result.stdout.strip() if capture else None


def archive_tree(source, target, epoch, exclude_git=False):
    command = ['tar', '--sort=name', '--format=gnu', '--owner=0', '--group=0',
               '--numeric-owner', '--mtime=@' + str(epoch)]
    if exclude_git:
        command += ['--exclude=.git']
    command += ['-C', str(source), '-cf', '-', '.']
    with target.open('wb') as raw:
        with gzip.GzipFile(fileobj=raw, mode='wb', filename='', mtime=0) as out:
            process = subprocess.Popen(command, stdout=subprocess.PIPE)
            assert process.stdout is not None
            shutil.copyfileobj(process.stdout, out)
            process.stdout.close()
            if process.wait():
                raise RuntimeError('tar failed')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--profile', choices=['kgsl', 'drm'], required=True)
    parser.add_argument('--print-plan', action='store_true')
    args = parser.parse_args()
    lock = json.loads((ROOT / 'source.lock.json').read_text())
    profiles = json.loads((ROOT / 'profiles.json').read_text())
    profile = profiles['profiles'][args.profile]
    source = ROOT / '_work' / ('mesa-' + args.profile)
    build = ROOT / '_work' / ('build-' + args.profile)
    stage = ROOT / '_work' / ('stage-' + args.profile)
    dist = ROOT / 'dist' / args.profile
    meson_args = ['meson', 'setup', str(build), str(source), '--buildtype=release',
                  '--auto-features=disabled', '--wrap-mode=nofallback', '--libdir=lib',
                  '--prefix=' + profile['prefix']] + profiles['common'] + profile['meson']
    if args.print_plan:
        print(json.dumps({'profile': args.profile, 'command': meson_args,
                          'local_build_allowed': False}, indent=2))
        return
    required = {'GITHUB_ACTIONS': 'true', 'RUNNER_ENVIRONMENT': 'github-hosted',
                'RUNNER_OS': 'Linux', 'RUNNER_ARCH': 'ARM64'}
    if any(os.environ.get(k) != v for k, v in required.items()) or platform.machine() not in ['aarch64', 'arm64']:
        raise SystemExit('Refusing compilation outside a native ARM64 GitHub-hosted Actions runner.')
    if source.exists() or build.exists() or stage.exists() or dist.exists():
        raise SystemExit('CI requires a fresh workspace; no automatic deletion/reset is performed.')
    env = dict(os.environ, SOURCE_DATE_EPOCH=str(lock['upstream']['source_date_epoch']),
               LC_ALL='C.UTF-8', TZ='UTC', PYTHONDONTWRITEBYTECODE='1')
    run([sys.executable, ROOT / 'scripts/check-static.py'], env=env)
    run([sys.executable, ROOT / 'scripts/fetch-source.py', '--profile', args.profile], env=env)
    run([sys.executable, ROOT / 'scripts/check-static.py', '--source', source,
         '--profile', args.profile], env=env)
    protocol_source = None
    if args.profile == 'drm':
        dep = lock['wayland_protocols']
        protocol_source = ROOT / '_work/wayland-protocols'
        dep_build = ROOT / '_work/wayland-protocols-build'
        dep_prefix = ROOT / '_work/deps'
        run(['git', 'init', '--quiet', protocol_source], env=env)
        run(['git', 'remote', 'add', 'origin', dep['url']], cwd=protocol_source, env=env)
        run(['git', 'fetch', '--quiet', '--depth=1', '--no-tags', 'origin', dep['commit']], cwd=protocol_source, env=env)
        run(['git', 'checkout', '--quiet', '--detach', 'FETCH_HEAD'], cwd=protocol_source, env=env)
        if run(['git', 'rev-parse', 'HEAD'], cwd=protocol_source, env=env, capture=True) != dep['commit']:
            raise SystemExit('Wayland protocols commit mismatch')
        run(['meson', 'setup', dep_build, protocol_source, '--prefix=' + str(dep_prefix),
             '-Dtests=false', '--wrap-mode=nofallback'], env=env)
        run(['meson', 'install', '-C', dep_build], env=env)
        env['PKG_CONFIG_PATH'] = str(dep_prefix / 'share/pkgconfig')
    run(meson_args, env=env)
    run(['meson', 'compile', '-C', build, '-j', str(min(os.cpu_count() or 2, 4))], env=env)
    run(['meson', 'install', '-C', build, '--destdir', stage], env=env)
    run([sys.executable, ROOT / 'scripts/verify-artifact.py', '--stage', stage,
         '--profile', args.profile], env=env)
    dist.mkdir(parents=True)
    versions = {
        'source': lock, 'profile': profile, 'host_arch': platform.machine(),
        'compiler': run(['cc', '--version'], env=env, capture=True),
        'meson': run(['meson', '--version'], env=env, capture=True),
        'ninja': run(['ninja', '--version'], env=env, capture=True),
        'packages': run(['dpkg-query', '-W', '-f=${Package}=${Version}\\n'], env=env, capture=True),
        'hardware_validation': False,
        'reproducibility': 'Pinned source and patch bytes; runner image and apt packages are recorded, not bit-for-bit locked.'
    }
    (dist / 'BUILD-INFO.json').write_text(json.dumps(versions, indent=2) + '\n')
    (dist / 'meson-options.json').write_text(run(['meson', 'introspect', '--buildoptions', build], env=env, capture=True) + '\n')
    for name in ['README.md', 'SOURCE_PROVENANCE.md', 'LICENSE', 'profiles.json', 'source.lock.json', 'patches.sha256']:
        shutil.copy2(ROOT / name, dist / name)
    shutil.copytree(ROOT / 'LICENSES', dist / 'LICENSES')
    shutil.copytree(ROOT / 'patches', dist / 'patches')
    shutil.copytree(ROOT / 'scripts', dist / 'scripts')
    shutil.copytree(ROOT / 'docs', dist / 'docs')
    name = 'mesa-26.3.1-aarch64-' + args.profile
    archive_tree(stage, dist / (name + '-runtime.tar.gz'), lock['upstream']['source_date_epoch'])
    archive_tree(source, dist / (name + '-source.tar.gz'), lock['upstream']['source_date_epoch'], True)
    if protocol_source:
        archive_tree(protocol_source, dist / 'wayland-protocols-1.49-source.tar.gz', lock['upstream']['source_date_epoch'], True)
    hashes = []
    for path in sorted(dist.rglob('*')):
        if path.is_file():
            hashes.append(hashlib.sha256(path.read_bytes()).hexdigest() + '  ' + str(path.relative_to(dist)))
    (dist / 'SHA256SUMS').write_text('\n'.join(hashes) + '\n')
    print('Build artifact verified; GPU execution remains unverified.')


if __name__ == '__main__':
    main()
