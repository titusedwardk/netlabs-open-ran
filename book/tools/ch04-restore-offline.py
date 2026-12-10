#!/usr/bin/env python3
"""Restore the kit snapshot in a NEW local clone; no fetch, network or commits."""
import os
from pathlib import Path
import shutil
import subprocess
import sys


def git(tree, *args, capture=False):
    env = dict(os.environ, GIT_TERMINAL_PROMPT='0', GIT_ALLOW_PROTOCOL='file')
    return subprocess.run(['git', '-C', str(tree), *args], env=env,
                          check=True, text=True,
                          stdout=subprocess.PIPE if capture else None).stdout


def clone_pinned(source, dest, commit):
    git(source, 'cat-file', '-e', commit + '^{commit}')
    git(source, 'clone', '--local', '--no-hardlinks', '--no-checkout', str(source), str(dest))
    git(dest, 'checkout', '--detach', commit)
    # Recreate each gitlink from its already initialised local repository.
    # No submodule update command is allowed to consult a remote URL.
    for line in git(dest, 'ls-tree', '-r', 'HEAD', capture=True).splitlines():
        metadata, name = line.split('\t', 1)
        mode, kind, oid = metadata.split()
        if mode == '160000':
            child = source / name
            if not (child / '.git').exists():
                raise SystemExit('STOP: initialise the local cached submodule before offline transfer: ' + name)
            target = dest / name
            target.rmdir()  # git checkout creates an empty submodule directory
            clone_pinned(child, target, oid)


def apply(tree, patch, *options):
    git(tree, 'apply', '--check', *options, str(patch))
    git(tree, 'apply', *options, str(patch))


def main():
    if len(sys.argv) != 3:
        raise SystemExit('usage: ch04-restore-offline.py LOCAL_SOURCE NEW_DESTINATION')
    kit = Path(__file__).resolve().parents[2]
    source, dest = (Path(x).expanduser().resolve() for x in sys.argv[1:])
    if dest.exists():
        raise SystemExit('STOP: destination exists; preserve it and choose a new directory')
    base = (kit / 'ran/oai/BASE_COMMIT').read_text().strip()
    # Verify the only submodule needed by this base before creating anything.
    git(source, 'cat-file', '-e', base + '^{commit}')
    for line in git(source, 'ls-tree', '-r', base, capture=True).splitlines():
        metadata, name = line.split('\t', 1)
        if metadata.startswith('160000 '):
            git(source / name, 'cat-file', '-e', metadata.split()[2] + '^{commit}')
    clone_pinned(source, dest, base)
    saved = kit / 'ran/oai/snapshot'
    # The -dirty gitlink line is descriptive; the separate diff restores content.
    apply(dest, saved / 'tracked-changes.diff', '--exclude=openair2/E2AP/flexric')
    shutil.copytree(saved / 'new-files', dest, dirs_exist_ok=True)
    apply(dest / 'openair2/E2AP/flexric', saved / 'flexric-submodule.diff')
    for name in ('gnb-cell-broadcast-sib8', 'gnb-msg3-phr-loop'):
        apply(dest, kit / 'ran/oai/patches' / (name + '.patch'))
    (dest / '.netlabs-patches').write_text('gnb-cell-broadcast-sib8\ngnb-msg3-phr-loop\n')
    git(dest, 'diff', '--check')
    git(dest, 'diff', '--stat')
    print('PASS: offline snapshot restored; no fetch, build, runtime or commit performed')


if __name__ == '__main__':
    main()
