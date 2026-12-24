import importlib.util
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

SPEC = importlib.util.spec_from_file_location('pin_proton', Path(__file__).parents[1] / 'scripts/pin_proton.py')
pin = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(pin)


class PinTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        root = Path(temporary.name)
        self.source = root / 'steam/Proton 11.0'
        self.destination = root / 'private/Proton-11.0-3'
        for name in pin.PINNED_FILES:
            path = self.source / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(name)

    def test_pin_copies_runtime_and_is_idempotent(self):
        (self.source / 'relative-link').symlink_to('version')
        first = pin.pin_runtime(self.source, self.destination)
        second = pin.pin_runtime(self.source, self.destination)
        self.assertEqual(first, second)
        self.assertEqual(first['runtime_hashes'], pin.fingerprints(self.destination))
        self.assertTrue((self.destination / 'relative-link').is_symlink())
        self.assertNotEqual((self.source / 'proton').stat().st_ino, (self.destination / 'proton').stat().st_ino)

    def test_pin_preserves_existing_different_runtime(self):
        pin.pin_runtime(self.source, self.destination)
        (self.source / 'version').write_text('newer build')
        with self.assertRaisesRegex(RuntimeError, 'different runtime'):
            pin.pin_runtime(self.source, self.destination)
        self.assertEqual((self.destination / 'version').read_text(), 'version')

    def test_source_change_during_copy_does_not_publish_destination(self):
        real_copy = pin.shutil.copytree
        def changed_copy(*args, **kwargs):
            result = real_copy(*args, **kwargs)
            (self.source / 'version').write_text('changed')
            return result
        with patch.object(pin.shutil, 'copytree', side_effect=changed_copy):
            with self.assertRaisesRegex(RuntimeError, 'changed during copying'):
                pin.pin_runtime(self.source, self.destination)
        self.assertFalse(self.destination.exists())


if __name__ == '__main__':
    unittest.main()
