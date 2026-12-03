"""Identify a relocated product from its own manifest, without project writes."""

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from test_init import snapshot


ROOT = Path(__file__).resolve().parents[1]


class VersionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='mingspec version ')
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.product = self.root / 'moved product'
        shutil.copytree(ROOT / 'scripts', self.product / 'scripts')
        shutil.copy2(ROOT / 'plugin.json', self.product / 'plugin.json')
        self.project = self.root / 'business project'
        self.project.mkdir()
        (self.project / 'AGENTS.md').write_bytes(b'keep existing rules\n')
        (self.project / 'plugin.json').write_text('{"version":"99.0.0"}')
        self.cli = self.product / 'scripts/mingspec'

    def run_cli(self, *args, cli=None):
        before = snapshot(self.root)
        result = subprocess.run(
            [sys.executable, '-B', str(cli or self.cli), *args],
            cwd=self.project, capture_output=True, text=True, timeout=10)
        self.assertEqual(snapshot(self.root), before)
        return result

    def test_version_tracks_the_installed_manifest(self):
        manifest = json.loads((self.product / 'plugin.json').read_text())
        versions = [manifest['version'], '1.4.0-beta.3', '1.4.0',
                    '1.5.0-dev+local.123']
        for version in versions:
            with self.subTest(version=version):
                manifest['version'] = version
                (self.product / 'plugin.json').write_text(json.dumps(manifest))
                result = self.run_cli('--version')
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(result.stdout, f'mingspec {version}\n')
                self.assertEqual(result.stderr, '')

    def test_symlink_uses_the_real_product(self):
        link = self.project / 'mingspec-command'
        link.symlink_to(self.cli)
        version = json.loads((self.product / 'plugin.json').read_text())['version']
        result = self.run_cli('--version', cli=link)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, f'mingspec {version}\n')

    def test_missing_manifest_does_not_use_the_project_or_source(self):
        (self.product / 'plugin.json').unlink()
        result = self.run_cli('--version')
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertEqual(result.stdout, '')
        self.assertIn('plugin.json', result.stderr)
        self.assertNotIn('Traceback', result.stderr)

    def test_invalid_manifest_reports_a_version_error(self):
        invalid = [b'{', b'\xff', b'[]', b'{}', b'{"version":null}',
                   b'{"version":12}', b'{"version":""}',
                   b'{"version":"0.2"}', b'{"version":"01.2.3"}',
                   b'{"version":"1.2.3-beta..1"}',
                   b'{"version":"1.2.3-01"}',
                   b'{"version":"1.2.3","extra":NaN}',
                   b'{"version":"1.2.3","extra":Infinity}',
                   b'{"version":"1.2.3","extra":-Infinity}',
                   b'{"version":"1.2.3\\n"}']
        for content in invalid:
            with self.subTest(content=content):
                (self.product / 'plugin.json').write_bytes(content)
                result = self.run_cli('--version')
                self.assertEqual(result.returncode, 1, result.stderr)
                self.assertEqual(result.stdout, '')
                self.assertIn('mingspec --version:', result.stderr)
                self.assertIn('plugin.json', result.stderr)
                self.assertNotIn('Traceback', result.stderr)

    def test_manifest_directory_reports_a_read_error(self):
        manifest = self.product / 'plugin.json'
        manifest.unlink()
        manifest.mkdir()
        result = self.run_cli('--version')
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertEqual(result.stdout, '')
        self.assertIn(str(manifest), result.stderr)
        self.assertNotIn('Traceback', result.stderr)

    def test_init_still_works_without_a_manifest(self):
        (self.product / 'plugin.json').unlink()
        shutil.copytree(ROOT / 'templates', self.product / 'templates')
        original = snapshot(self.product)
        result = subprocess.run(
            [sys.executable, '-B', str(self.cli), 'init', str(self.project)],
            cwd=self.project, capture_output=True, text=True, timeout=10)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(snapshot(self.product), original)
        self.assertEqual((self.project / 'AGENTS.md').read_bytes(),
                         b'keep existing rules\n')
        self.assertTrue((self.project / 'mingspec/specs/readme.md').is_file())

    def test_help_does_not_require_a_manifest(self):
        (self.product / 'plugin.json').unlink()
        result = self.run_cli('--help')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('--version', result.stdout)
        init_help = self.run_cli('init', '--help')
        self.assertEqual(init_help.returncode, 0, init_help.stderr)

    def test_version_cannot_be_combined_with_a_command(self):
        for args in [(), ('--version', 'init'), ('init', '--version'),
                     ('--version', '--unknown')]:
            with self.subTest(args=args):
                result = self.run_cli(*args)
                self.assertEqual(result.returncode, 2, result.stderr)


if __name__ == '__main__':
    unittest.main()
