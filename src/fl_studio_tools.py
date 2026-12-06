#!/usr/bin/env python3
"""Manage a dedicated FL Studio Proton environment on Linux."""
import argparse
import contextlib
import datetime
import fcntl
import hashlib
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
CONFIG = Path(os.environ.get(
    'FL_STUDIO_TOOLS_CONFIG',
    Path(os.environ.get('XDG_CONFIG_HOME', Path.home() / '.config')) / 'fl-studio-tools/settings.json',
)).expanduser()


def read_config():
    try:
        config = json.loads(CONFIG.read_text())
    except FileNotFoundError as error:
        raise RuntimeError(f'Copy config/settings.example.json to {CONFIG} and set your installation paths.') from error
    except json.JSONDecodeError as error:
        raise RuntimeError(f'Invalid JSON in {CONFIG}: {error.msg} (line {error.lineno}).') from error
    if not isinstance(config, dict):
        raise RuntimeError('The configuration must be a JSON object.')
    keys = ('app', 'prefix', 'steam', 'runtime', 'backups', 'database', 'profile_database', 'launcher', 'manager')
    for key in keys:
        if not isinstance(config.get(key), str) or not Path(config[key]).expanduser().is_absolute():
            raise RuntimeError(f'Set "{key}" to an absolute path or a path starting with ~/.')
        config[key] = str(Path(config[key]).expanduser())
    prefix, app, backups, runtime = (Path(config[key]).resolve() for key in ('prefix', 'app', 'backups', 'runtime'))
    if prefix.is_relative_to(app):
        raise RuntimeError('Choose an app folder inside or separate from the prefix.')
    for first, second in [(backups, prefix), (backups, app), (backups, runtime), (runtime, prefix), (runtime, app)]:
        if first.is_relative_to(second) or second.is_relative_to(first):
            raise RuntimeError('Choose separate folders for backups, the runtime, and the FL Studio installation.')
    if not isinstance(config.get('runtime_hashes', {}), dict):
        raise RuntimeError('"runtime_hashes" must be a JSON object.')
    return config


def stamp():
    return datetime.datetime.now().strftime('%Y%m%d-%H%M%S-%f')


def snapshot_keys(config):
    app = Path(config['app']).resolve()
    prefix = Path(config['prefix']).resolve()
    return ('prefix',) if app.is_relative_to(prefix) else ('prefix', 'app')


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def active_processes(config):
    found = []
    for proc in Path('/proc').iterdir():
        if not proc.name.isdigit() or int(proc.name) == os.getpid():
            continue
        try:
            if proc.stat().st_uid != os.getuid():
                continue
            args = (proc / 'cmdline').read_bytes().split(b'\0')
            names = {Path(arg.decode(errors='replace').replace('\\', '/')).name.lower() for arg in args}
            env = (proc / 'environ').read_bytes().split(b'\0')
            same_prefix = (f"STEAM_COMPAT_DATA_PATH={config['prefix']}".encode() in env
                           or f"WINEPREFIX={config['prefix']}/pfx".encode() in env)
            # wineserver can remain idle after an app exits; it isn't a live document.
            wine_app = same_prefix and not any('wineserver' in name for name in names)
            if names & {'fl64.exe', 'flstudioportable.exe', 'pluginmanager.exe'} or wine_app:
                found.append(int(proc.name))
        except (OSError, ProcessLookupError):
            continue
    return found


@contextlib.contextmanager
def exclusive(config):
    lock_path = CONFIG.with_suffix('.lock')
    with lock_path.open('a') as handle:
        try:
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as error:
            raise RuntimeError('FL Studio or Plugin Tools is busy. Finish that operation first.') from error
        busy = active_processes(config)
        if busy:
            raise RuntimeError('Close FL Studio, Plugin Manager and plugin installers first. '
                               f'Active process IDs: {busy}')
        yield


def snapshot(config, label):
    if not all(Path(config[key]).is_dir() for key in ('prefix', 'app')):
        raise RuntimeError('The configured FL Studio app and Proton prefix directories must exist before backup.')
    base = Path(config['backups'])
    base.mkdir(parents=True, exist_ok=True, mode=0o700)
    previous = sorted(p for p in base.iterdir() if (p / 'snapshot.json').is_file())
    destination = base / f'{stamp()}-{label}'
    if shutil.disk_usage(base).free < 2 * 2**30:
        raise RuntimeError('Less than 2 GiB free. Make space before starting a recovery backup.')
    destination.mkdir(mode=0o700)
    try:
        for key in snapshot_keys(config):
            source = Path(config[key])
            # Hardlink unchanged files BETWEEN snapshots; live files are always separate.
            command = ['rsync', '-a', '--exclude=/launcher.lock']
            if previous and (previous[-1] / key).is_dir():
                command += ['--link-dest=' + str(previous[-1] / key)]
            command += [str(source) + '/', str(destination / key) + '/']
            subprocess.run(command, check=True)
        shutil.copy2(CONFIG, destination / 'settings.json')
        (destination / 'snapshot.json').write_text(json.dumps({
            'created': datetime.datetime.now().isoformat(), 'label': label,
            'paths': {k: config[k] for k in ('prefix', 'app')},
            'runtime': config['runtime'],
            'scope': 'Full prefix and app, symlinks preserved. External linked libraries are outside the backup.',
        }, indent=4) + '\n')
    except BaseException:
        # Keep partial copies for inspection, but never advertise one as recoverable.
        (destination / 'INCOMPLETE').touch()
        raise
    return destination


def proton_run(config, executable, arguments=()):
    runtime = Path(config['runtime'])
    if not (runtime / 'proton').is_file():
        raise RuntimeError('The configured Proton runtime is missing its proton executable.')
    env = os.environ.copy()
    for key in ('WINEPREFIX', 'WINESERVER', 'WINELOADER', 'PROTON_PATH', 'PROTON_VERSION'):
        env.pop(key, None)
    env.update(STEAM_COMPAT_DATA_PATH=config['prefix'],
               STEAM_COMPAT_CLIENT_INSTALL_PATH=config['steam'],
               SteamAppId='0', SteamGameId='0')
    state = Path(os.environ.get('XDG_STATE_HOME', Path.home() / '.local/state'))
    logs = state / 'fl-studio-tools/logs'
    logs.mkdir(parents=True, exist_ok=True, mode=0o700)
    log = logs / f'{stamp()}-{Path(executable).stem}.log'
    with log.open('w') as stream:
        working_directory = Path(executable).parent if Path(executable).is_file() else Path(config['app'])
        result = subprocess.run([str(runtime / 'proton'), 'run', str(executable), *arguments],
                                env=env, cwd=working_directory, stdout=stream, stderr=subprocess.STDOUT)
    if result.returncode:
        raise RuntimeError(f'The Windows program exited with code {result.returncode}. Log: {log}')
    return log


def pe_machine(path):
    with Path(path).open('rb') as stream:
        if stream.read(2) != b'MZ':
            return None
        stream.seek(0x3c)
        offset = stream.read(4)
        if len(offset) != 4:
            return None
        stream.seek(struct.unpack('<I', offset)[0])
        signature = stream.read(6)
        if len(signature) != 6 or signature[:4] != b'PE\0\0':
            return None
        return struct.unpack('<H', signature[4:])[0]


def validate_installer(path):
    path = Path(path).resolve(strict=True)
    if not path.is_file():
        raise RuntimeError('Choose a Windows .exe or .msi installer.')
    if path.suffix.lower() == '.exe' and pe_machine(path) in (0x14c, 0x8664):
        return path
    if path.suffix.lower() == '.msi':
        with path.open('rb') as stream:
            if stream.read(8) == bytes.fromhex('d0cf11e0a1b11ae1'):
                return path
    raise RuntimeError('This is not a supported Windows installer. Extract archives first; use a manufacturer installer.')


def plugin_roots(config):
    files = Path(config['prefix']) / 'pfx/drive_c/Program Files'
    return [files / 'Common Files/VST3', files / 'Steinberg/VstPlugins',
            files / 'VstPlugins', files / 'Common Files/CLAP',
            Path(config['app']) / 'App/Program Files/Common Files/VST2']


def inventory(config):
    database = Path(config['database'])
    records = '\n'.join(p.read_text(errors='replace').lower()
                        for p in (database / 'Installed').rglob('*.nfo'))
    lines = ['FL Studio plugins', '', 'Runtime: ' + config['runtime'],
             'Shared database: ' + str(database), '',
             'Scan records show discovery, not successful playback or activation.', '']
    for root in plugin_roots(config):
        if not root.exists():
            continue
        for path in sorted(root.rglob('*')):
            if path.suffix.lower() not in ('.vst3', '.dll', '.clap'):
                continue
            if any(p.suffix.lower() == '.vst3' for p in path.parents if p != path):
                continue
            if path.suffix.lower() == '.dll' and any(p.name.lower().endswith('.runtime') for p in path.parents):
                continue
            drive_c = Path(config['prefix']) / 'pfx/drive_c'
            windows_path = ('C:\\' + str(path.relative_to(drive_c)).replace('/', '\\')
                            if path.is_relative_to(drive_c) else str(path))
            recorded = windows_path.lower() in records
            lines.append(f"{path.stem} [{path.suffix[1:].upper()}] — {'scan record present' if recorded else 'no scan record'}")
            lines.append('  ' + str(path))
    lines += ['', 'Free disk: %.1f GiB' % (shutil.disk_usage(ROOT).free / 2**30),
              'Backups: ' + config['backups']]
    return '\n'.join(lines) + '\n'


def import_plugin(config, source):
    source = Path(source).expanduser().absolute()
    if source.is_symlink() or not source.exists():
        raise RuntimeError('Select an existing, extracted plugin file or bundle.')
    if source.suffix.lower() not in ('.vst3', '.dll'):
        raise RuntimeError('Select an extracted Windows .vst3 or VST2 .dll. Use installers when provided.')
    binaries = [source] if source.is_file() else list(source.rglob('*.vst3')) + list(source.rglob('*.dll'))
    if not binaries or not any(pe_machine(p) == 0x8664 for p in binaries if p.is_file()):
        raise RuntimeError('No Windows 64-bit plugin binary found. Linux plugins cannot load in this FL Studio.')
    root = plugin_roots(config)[0 if source.suffix.lower() == '.vst3' else 1]
    items = [source]
    companion = source.with_suffix('.instruments')
    if companion.is_dir():
        items.append(companion)
    for item in items:
        if os.path.lexists(root / item.name):
            raise RuntimeError(f'{item.name} already exists. Use its installer to update it; no files were overwritten.')
        if item.is_symlink() or (item.is_dir() and any(p.is_symlink() for p in item.rglob('*'))):
            raise RuntimeError('Extracted plugin imports must not contain symbolic links.')
    saved = snapshot(config, 'before-import')
    root.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='.plugin-import-', dir=root) as temporary:
        staging = Path(temporary)
        for item in items:
            target = staging / item.name
            if item.is_dir():
                shutil.copytree(item, target)
            else:
                shutil.copy2(item, target)
        added = []
        try:
            for item in items:
                target = root / item.name
                (staging / item.name).rename(target)
                added.append(target)
        except OSError:
            for target in reversed(added):
                target.rename(staging / target.name)
            raise
    return saved


def doctor(config):
    problems = []
    profile = Path(config['profile_database'])
    if not profile.is_dir() or profile.resolve() != Path(config['database']).resolve():
        problems.append('Plugin Manager database is not linked to FL Studio database.')
    for path in [Path(config['runtime']) / 'proton', Path(config['launcher']), Path(config['manager'])]:
        if not path.is_file():
            problems.append('Missing: ' + str(path))
    for path in [Path(config['app']), Path(config['prefix']) / 'pfx/drive_c', Path(config['steam'])]:
        if not path.is_dir():
            problems.append('Missing directory: ' + str(path))
    for name, expected in config.get('runtime_hashes', {}).items():
        path = Path(config['runtime']) / name
        if not path.is_file() or digest(path) != expected:
            problems.append('Pinned runtime changed: ' + name)
    return ('Checks passed: shared database, launcher, Plugin Manager and Proton runtime.\n'
            if not problems else '\n'.join(problems) + '\n')


def restore(config, name):
    base = Path(config['backups']).resolve()
    saved = (base / name).resolve()
    if saved.parent != base or not (saved / 'snapshot.json').is_file():
        raise RuntimeError('Choose one complete snapshot by its directory name.')
    metadata = json.loads((saved / 'snapshot.json').read_text())
    if metadata['paths'] != {k: config[k] for k in ('prefix', 'app')}:
        raise RuntimeError('This snapshot belongs to different installation paths.')
    # Copy into staging FIRST; retain the current trees so recovery never deletes them.
    token = stamp()
    staged = {}
    keys = snapshot_keys(config)
    if not all((saved / key).is_dir() for key in keys):
        raise RuntimeError('This snapshot is missing an installation folder.')
    for key in keys:
        live = Path(config[key])
        stage = live.with_name(live.name + '.restore-' + token)
        subprocess.run(['rsync', '-a', str(saved / key) + '/', str(stage) + '/'], check=True)
        staged[key] = stage
    moved = []
    try:
        for key in keys:
            live = Path(config[key])
            old = live.with_name(live.name + '.before-restore-' + token)
            live.rename(old)
            moved.append((live, old))
            staged[key].rename(live)
    except BaseException:
        for live, old in reversed(moved):
            if live.exists():
                live.rename(live.with_name(live.name + '.failed-restore-' + token))
            old.rename(live)
        raise
    return 'Restored. Previous live folders retained with .before-restore-' + token


def dialog(*args):
    result = subprocess.run(['zenity', *args], text=True, stdout=subprocess.PIPE)
    if result.returncode:
        return None
    return result.stdout.strip()


@contextlib.contextmanager
def progress(enabled):
    process = None
    if enabled:
        process = subprocess.Popen(['zenity', '--progress', '--pulsate', '--no-cancel',
                                    '--title=FL Studio Plugin Tools',
                                    '--text=Preparing a recovery backup. This can take a few minutes.'],
                                   stdin=subprocess.PIPE, stdout=subprocess.DEVNULL)
    try:
        yield
    finally:
        if process:
            process.terminate()
            process.wait()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', nargs='?', default='menu', choices=[
        'menu', 'launch', 'install', 'import', 'scan', 'backup', 'restore', 'inventory', 'doctor'])
    parser.add_argument('path', nargs='?')
    parser.add_argument('--gui', action='store_true')
    args, extra = parser.parse_known_args()
    if extra and args.action != 'launch':
        parser.error('Unexpected arguments: ' + ' '.join(extra))
    try:
        config = read_config()
    except (OSError, RuntimeError) as error:
        print(str(error), file=sys.stderr)
        return 1
    gui = args.gui or args.action == 'menu'
    if gui and not shutil.which('zenity'):
        print('Install Zenity for the graphical menu, or use a command from --help.', file=sys.stderr)
        return 1
    if args.action == 'menu':
        selected = dialog('--list', '--title=FL Studio Plugin Tools', '--width=680', '--height=420',
                          '--text=Keep plugins together. Close FL Studio before installing or scanning.',
                          '--column=Action', '--column=Description', '--hide-column=1', '--print-column=1',
                          'install', 'Install a Windows plugin (.exe / .msi)',
                          'import', 'Add extracted Windows plugin (.vst3 / .dll)',
                          'scan', 'Open Plugin Manager — scan and verify',
                          'inventory', 'Show installed plugins', 'backup', 'Create recovery backup',
                          'doctor', 'Check setup', 'backups', 'Open recovery backups',
                          'help', 'Read the plugin guide')
        if not selected:
            return 0
        if selected in ('help', 'backups'):
            subprocess.Popen(['xdg-open', str(ROOT / 'README.md' if selected == 'help' else Path(config['backups']))])
            return 0
        args.action = selected
    try:
        if args.action in ('inventory', 'doctor'):
            message = inventory(config) if args.action == 'inventory' else doctor(config)
            if gui:
                subprocess.run(['zenity', '--text-info', '--title=FL Studio Plugin Tools', '--width=950', '--height=620'],
                               input=message, text=True, check=False)
            else:
                print(message, end='')
            return 1 if args.action == 'doctor' and not message.startswith('Checks passed:') else 0
        if args.action in ('install', 'import') and not args.path:
            if not gui:
                raise RuntimeError('Supply a plugin installer or extracted plugin path.')
            args.path = dialog('--file-selection', '--title=Choose a Windows plugin installer' if args.action == 'install' else '--title=Choose an extracted Windows plugin',
                               '--filename=' + str(Path.home() / 'Downloads') + '/')
            if not args.path:
                return 0
        if args.action == 'install':
            args.path = str(validate_installer(args.path))
        with exclusive(config):
            if args.action in ('launch', 'install', 'scan', 'import'):
                status = doctor(config)
                if not status.startswith('Checks passed:'):
                    raise RuntimeError(status.strip())
            if args.action == 'launch':
                proton_run(config, Path(config['launcher']),
                           ([args.path] if args.path else []) + extra)
                return 0
            if args.action == 'backup':
                with progress(gui):
                    saved = snapshot(config, 'manual')
                message = 'Recovery backup created:\n' + str(saved)
            elif args.action == 'restore':
                if not args.path:
                    raise RuntimeError('Supply the snapshot directory name. Current folders will be retained.')
                message = restore(config, args.path)
            elif args.action in ('install', 'import'):
                with progress(gui):
                    saved = snapshot(config, 'before-install') if args.action == 'install' else import_plugin(config, args.path)
                if args.action == 'install':
                    path = Path(args.path)
                    if path.suffix.lower() == '.msi':
                        proton_run(config, 'msiexec', ['/i', 'Z:' + str(path).replace('/', '\\')])
                    else:
                        proton_run(config, path)
                message = ('Installer finished. Installation and playback still need verification.' if args.action == 'install' else 'Plugin files copied; a verified scan is still needed.')
                message += '\nBackup: ' + str(saved)
                if gui:
                    dialog('--info', '--title=Next: scan plugins', '--no-markup',
                           '--text=' + message + '\n\nPlugin Manager will open next. Enable Verify plugins, then Find installed plugins. For updates, also rescan previously verified plugins.')
                    proton_run(config, config['manager'])
            elif args.action == 'scan':
                with progress(gui):
                    saved = snapshot(config, 'before-scan')
                if gui:
                    dialog('--info', '--title=Scan plugins', '--no-markup',
                           '--text=Enable Verify plugins, then click Find installed plugins. For updates, also enable Rescan previously verified plugins. Close Plugin Manager when finished.')
                proton_run(config, config['manager'])
                message = 'Plugin Manager closed. Test plugins in FL Studio before relying on them.\nBackup: ' + str(saved)
            else:
                raise RuntimeError('Unsupported action.')
        print(message)
        if gui:
            dialog('--info', '--title=FL Studio Plugin Tools', '--no-markup', '--text=' + message)
        return 0
    except (OSError, RuntimeError, subprocess.CalledProcessError) as error:
        print(str(error), file=sys.stderr)
        if gui:
            dialog('--error', '--title=FL Studio Plugin Tools', '--no-markup', '--text=' + str(error))
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
