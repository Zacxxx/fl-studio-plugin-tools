import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

SPEC = importlib.util.spec_from_file_location('tools', Path(__file__).parents[1] / 'src/fl_studio_tools.py')
tools = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(tools)


class RecoveryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.config = {key: str(self.root / key) for key in ('prefix', 'app', 'backups', 'runtime')}
        for key in ('prefix', 'app'):
            Path(self.config[key]).mkdir()
        self.config_file = self.root / 'settings.json'
        self.config_file.write_text(json.dumps(self.config))
        self.patcher = patch.object(tools, 'CONFIG', self.config_file)
        self.patcher.start()
        self.addCleanup(self.patcher.stop)

    def test_incremental_snapshots_never_share_live_inodes_and_keep_prior_versions(self):
        live = Path(self.config['app']) / 'project.flp'
        live.write_bytes(b'original project')
        first = tools.snapshot(self.config, 'first')
        second = tools.snapshot(self.config, 'second')
        first_file = first / 'app/project.flp'
        second_file = second / 'app/project.flp'
        self.assertNotEqual(live.stat().st_ino, first_file.stat().st_ino)
        self.assertEqual(first_file.stat().st_ino, second_file.stat().st_ino)
        live.write_bytes(b'changed project of a different length')
        third = tools.snapshot(self.config, 'third')
        self.assertEqual(first_file.read_bytes(), b'original project')
        self.assertEqual((third / 'app/project.flp').read_bytes(), live.read_bytes())

    def test_restore_keeps_current_work_and_symlinks(self):
        live = Path(self.config['app']) / 'project.flp'
        live.write_bytes(b'original')
        link = Path(self.config['prefix']) / 'database'
        link.symlink_to(Path(self.config['app']))
        saved = tools.snapshot(self.config, 'first')
        live.write_bytes(b'new work')
        tools.restore(self.config, saved.name)
        self.assertEqual(live.read_bytes(), b'original')
        self.assertTrue(link.is_symlink())
        retained = list(self.root.glob('app.before-restore-*/project.flp'))
        self.assertEqual(len(retained), 1)
        self.assertEqual(retained[0].read_bytes(), b'new work')

    def test_restore_rejects_paths_outside_backup_store(self):
        with self.assertRaises(RuntimeError):
            tools.restore(self.config, '../app')

    def test_non_windows_installer_is_rejected(self):
        bad = self.root / 'setup.exe'
        bad.write_bytes(b'not a Windows binary')
        with self.assertRaises(RuntimeError):
            tools.validate_installer(bad)

    def test_concurrent_changes_are_blocked(self):
        with patch.object(tools, 'active_processes', return_value=[]):
            with tools.exclusive(self.config):
                with self.assertRaises(RuntimeError):
                    with tools.exclusive(self.config):
                        self.fail('Second lock must fail')

    def test_setup_requires_explicit_launcher_and_shared_database(self):
        config = {**self.config, **{key: str(self.root / key) for key in
                  ('steam', 'database', 'profile_database', 'launcher', 'manager')}}
        self.config_file.write_text(json.dumps(config))
        self.assertEqual(tools.read_config()['launcher'], config['launcher'])
        self.config_file.write_text(json.dumps({**config, 'backups': config['prefix'] + '/backups'}))
        with self.assertRaisesRegex(RuntimeError, 'separate'):
            tools.read_config()

    def test_prefix_backup_contains_nested_app_and_restores_it(self):
        app = Path(self.config['prefix']) / 'pfx/drive_c/FL Studio'
        app.mkdir(parents=True)
        config = {**self.config, 'app': str(app)}
        project = app / 'fixture.flp'
        project.write_text('before')
        saved = tools.snapshot(config, 'nested')
        self.assertFalse((saved / 'app').exists())
        project.write_text('after')
        tools.restore(config, saved.name)
        self.assertEqual(project.read_text(), 'before')

    def test_cli_launcher_and_manager_share_the_configured_prefix(self):
        config = {**self.config, **{key: str(self.root / key) for key in
                  ('steam', 'database', 'profile_database', 'launcher', 'manager')}}
        config['profile_database'] = config['database']
        for key in ('steam', 'database', 'runtime'):
            Path(config[key]).mkdir()
        (Path(config['prefix']) / 'pfx/drive_c').mkdir(parents=True)
        for key in ('launcher', 'manager'):
            Path(config[key]).touch()
        proton = Path(config['runtime']) / 'proton'
        proton.write_text('#!/bin/sh\nprintf "%s\\n" "$STEAM_COMPAT_DATA_PATH" "$@"\n')
        proton.chmod(0o755)
        self.config_file.write_text(json.dumps(config))
        env = {**os.environ, 'FL_STUDIO_TOOLS_CONFIG': str(self.config_file), 'XDG_STATE_HOME': str(self.root)}
        for key, command in (('launcher', 'launch'), ('manager', 'scan')):
            result = subprocess.run([sys.executable, tools.__file__, command], env=env, capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            logs = list((self.root / 'fl-studio-tools/logs').glob(f'*-{key}.log'))
            self.assertEqual(len(logs), 1)
            self.assertEqual(logs[0].read_text().splitlines(), [config['prefix'], 'run', config[key]])


if __name__ == '__main__':
    unittest.main()
