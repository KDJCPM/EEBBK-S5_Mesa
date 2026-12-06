#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Fetch the exact pinned source for one profile; never build."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]


def run(args, cwd=None):
    env = dict(os.environ, GIT_TERMINAL_PROMPT='0', GIT_CONFIG_GLOBAL='/dev/null')
    return subprocess.run(args, cwd=cwd, env=env, check=True, text=True,
                          stdout=subprocess.PIPE).stdout.strip()


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--profile', choices=['kgsl', 'drm'], required=True)
    parser.add_argument('--dest', type=Path)
    args = parser.parse_args()
    lock = json.loads((ROOT / 'source.lock.json').read_text())
    profiles = json.loads((ROOT / 'profiles.json').read_text())
    source_key = profiles['profiles'][args.profile]['source']
    source = lock['sources'][source_key]
    dest = (args.dest or ROOT / '_work' / ('mesa-' + args.profile)).resolve()
    if not dest.is_relative_to(ROOT / '_work'):
        raise SystemExit('Source destination must be inside this project _work/ directory.')
    if dest.exists():
        raise SystemExit('Destination already exists; preserve it for review and choose a new --dest.')
    dest.mkdir(parents=True)
    run(['git', 'init', '--quiet', str(dest)])
    run(['git', 'remote', 'add', 'origin', source['url']], dest)
    run(['git', 'fetch', '--quiet', '--depth=1', '--no-tags', 'origin', source['commit']], dest)
    run(['git', '-c', 'advice.detachedHead=false', 'checkout', '--quiet', '--detach', 'FETCH_HEAD'], dest)
    actual = run(['git', 'rev-parse', 'HEAD'], dest)
    if actual != source['commit']:
        raise SystemExit('Fetched source object does not match the lock.')
    stamp = {
        'profile': args.profile, 'source_key': source_key,
        'url': source['url'], 'upstream_commit': actual,
        'source_lock_sha256': sha(ROOT / 'source.lock.json'),
        'profiles_sha256': sha(ROOT / 'profiles.json'),
        'state': 'prepared-source-not-built-not-hardware-validated'
    }
    (dest / '.eebbk-prepared.json').write_text(json.dumps(stamp, indent=2) + '\n')
    print(json.dumps({'source': str(dest), **stamp}, indent=2))


if __name__ == '__main__':
    main()
