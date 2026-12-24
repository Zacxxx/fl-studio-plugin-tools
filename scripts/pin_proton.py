#!/usr/bin/env python3
"""Copy an installed Proton build to a private, versioned directory."""

import argparse
import fcntl
import hashlib
import json
from pathlib import Path
import shutil
import sys
import tempfile


PINNED_FILES = (
    'version',
    'proton',
    'files/bin/wineserver',
    'files/lib/wine/x86_64-windows/ole32.dll',
    'files/lib/wine/x86_64-unix/winex11.so',
)


def fingerprints(runtime):
    hashes = {}
    for name in PINNED_FILES:
        path = runtime / name
        if not path.is_file() or not path.resolve().is_relative_to(runtime):
            raise RuntimeError(f'Missing or externally linked runtime file: {name}')
        with path.open('rb') as stream:
            hashes[name] = hashlib.file_digest(stream, 'sha256').hexdigest()
    return hashes


def pin_runtime(source, destination):
    source = Path(source).expanduser().resolve(strict=True)
    destination = Path(destination).expanduser().absolute()
    if destination.is_symlink():
        raise RuntimeError('Choose a private destination directory, not a symbolic link.')
    destination = destination.resolve()
    if destination.is_relative_to(source) or source.is_relative_to(destination):
        raise RuntimeError('Source and private destination must be separate directories.')
    expected = fingerprints(source)
    destination.parent.mkdir(parents=True, exist_ok=True)
    lock_path = destination.with_name(f'.{destination.name}.pin.lock')
    with lock_path.open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if destination.exists():
            if fingerprints(destination) != expected:
                raise RuntimeError('The destination already contains a different runtime. Choose a new directory.')
        else:
            with tempfile.TemporaryDirectory(prefix='.proton-pin-', dir=destination.parent) as stage:
                staged_runtime = Path(stage) / 'runtime'
                shutil.copytree(source, staged_runtime, symlinks=True)
                if fingerprints(staged_runtime) != expected or fingerprints(source) != expected:
                    raise RuntimeError('The source runtime changed during copying. Retry after Steam finishes updating.')
                staged_runtime.rename(destination)
    return {'runtime': str(destination), 'runtime_hashes': expected}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', help='Installed Steam Proton directory')
    parser.add_argument('destination', help='Private versioned runtime directory')
    args = parser.parse_args()
    try:
        result = pin_runtime(args.source, args.destination)
    except (OSError, RuntimeError) as error:
        print(str(error), file=sys.stderr)
        return 1
    print(json.dumps(result, indent=4))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
