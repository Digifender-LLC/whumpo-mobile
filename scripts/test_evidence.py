"""Device-free checks of the Android harness evidence writer and legacy entry points."""
import os
from pathlib import Path
import runpy
import stat
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from PIL import Image

import device


class EvidenceTests(unittest.TestCase):
    def setUp(self):
        fixture = self.enterContext(TemporaryDirectory())
        self.root = Path(fixture).resolve()
        self.enterContext(patch.object(device, 'OUT', self.root))
        self.enterContext(patch.object(device, 'CUSTOM_ENDPOINT', True))
        self.report = self.root / 'artifacts' / 'flow-verification.json'

    def test_create_and_replace_report(self):
        print_payload = '{"passed": true, "label": "révision"}'
        with device.open_evidence(self.report) as output:
            self.assertFalse(self.report.exists())
            self.assertEqual(stat.S_IMODE(os.fstat(output.fileno()).st_mode), 0o600)
            output.write(print_payload.encode('utf-8'))
        self.assertEqual(self.report.read_text(encoding='utf-8'), print_payload)

        with device.open_evidence('artifacts/flow-verification.json') as output:
            output.write(b'{"passed": false}')
            self.assertEqual(self.report.read_text(encoding='utf-8'), print_payload)
        self.assertEqual(self.report.read_text(encoding='utf-8'), '{"passed": false}')
        self.assertEqual(list(self.report.parent.iterdir()), [self.report])

    def test_writer_and_publication_failures_clean_up_staging(self):
        device.write_evidence(self.report, 'prior')
        with self.assertRaisesRegex(OSError, 'write failed'):
            with device.open_evidence(self.report) as output:
                output.write(b'partial')
                raise OSError('write failed')
        with patch.object(device.os, 'replace', side_effect=OSError('publish failed')):
            with self.assertRaisesRegex(OSError, 'publish failed'):
                device.write_evidence(self.report, 'new')
        self.assertEqual(self.report.read_text(), 'prior')
        self.assertEqual(list(self.report.parent.iterdir()), [self.report])

    def test_clear_only_removes_the_report(self):
        device.clear_evidence(self.report)
        self.assertFalse(self.report.parent.exists())
        device.write_evidence(self.report, 'prior')
        other = self.report.parent / 'continuation.json'
        device.write_evidence(other, 'separate report')
        device.clear_evidence(self.report)
        self.assertEqual(list(self.report.parent.iterdir()), [other])

    def test_path_refusal_happens_before_open_or_unlink(self):
        with (
            patch.object(device, 'confine', side_effect=PermissionError('refused')),
            patch.object(device.os, 'open') as open_file,
            patch.object(device.os, 'unlink') as unlink,
        ):
            with self.assertRaisesRegex(PermissionError, 'refused'):
                device.write_evidence(self.report, 'payload')
            with self.assertRaisesRegex(PermissionError, 'refused'):
                device.clear_evidence(self.report)
        open_file.assert_not_called()
        unlink.assert_not_called()
        self.assertEqual(list(self.root.iterdir()), [])

    def test_idle_failure_preserves_raw_error_when_diagnostic_is_refused(self):
        raw = 'ERROR: could not get idle state'
        expected = self.root / 'artifacts' / 'v11-uiautomator-idle-failure.txt'
        failure = device._idle_failure(raw)
        self.assertIsInstance(failure, device.UiAutomatorIdleError)
        self.assertEqual(expected.read_text(), raw)
        with patch.object(device, 'write_evidence', side_effect=PermissionError('refused')):
            failure = device._idle_failure(raw)
        self.assertIsInstance(failure, device.UiAutomatorIdleError)
        self.assertIn(raw, str(failure))
        self.assertIn('could not save diagnostic', str(failure))

    def test_screenshot_stages_locally_and_removes_capture(self):
        def snapshot(argv, **kwargs):
            png = Path(argv[-1]) / 'capture.png'
            self.assertEqual(png.parent.parent, self.root)
            Image.new('RGB', (1080, 2400)).save(png)
            return str(png)

        with (
            patch.object(device, 'verify_endpoint'),
            patch.object(device.time, 'sleep'),
            patch.object(device.subprocess, 'check_output', side_effect=snapshot),
        ):
            device.shot('screenshots/android/today.png')
        self.assertEqual(list(self.root.iterdir()), [self.root / 'screenshots'])
        with Image.open(self.root / 'screenshots/android/today.png') as image:
            self.assertEqual(image.size, (1080, 2340))

    def test_failed_screenshot_removes_capture_without_publishing(self):
        with (
            patch.object(device, 'verify_endpoint'),
            patch.object(device.time, 'sleep'),
            patch.object(device.subprocess, 'check_output', side_effect=OSError('capture failed')),
        ):
            with self.assertRaisesRegex(OSError, 'capture failed'):
                device.shot('screenshots/android/today.png')
        self.assertEqual(list(self.root.iterdir()), [])

    def test_legacy_entry_points_refuse_before_chdir_device_or_console(self):
        scripts = (
            'capture_large.py', 'finalize_evidence.py', 'finalize_v11.py',
            'finish_android_v10.py', 'finish_native_checks.py',
            'record_keyboard_android.py', 'record_motion.py', 'verify_blur.py',
            'verify_dialog.py', 'verify_layout.py', 'verify_loaded_offline.py',
            'verify_motion.py', 'verify_sidebar_v9.py',
        )
        directory = Path(__file__).resolve().parent
        with (
            patch('sys.argv', ['legacy', 'android']),
            patch('os.chdir') as chdir,
            patch('device.adb') as adb,
            patch('device.launch') as launch,
            patch('emulator_console.console') as console,
            patch('socket.socket') as socket,
            patch.object(Path, 'write_text') as write_text,
            patch.object(Path, 'mkdir') as mkdir,
        ):
            for script in scripts:
                with self.subTest(script=script):
                    with self.assertRaisesRegex(PermissionError, 'refusing isolated mode'):
                        runpy.run_path(str(directory / script), run_name='__main__')
        for side_effect in (chdir, adb, launch, console, socket, write_text, mkdir):
            side_effect.assert_not_called()
        self.assertEqual(list(self.root.iterdir()), [])


if __name__ == '__main__':
    unittest.main()
