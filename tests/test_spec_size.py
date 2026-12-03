"""Exercise size reminders through the distributed CLI and real projects."""

import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / 'scripts/mingspec'
SPEC = 'mingspec/specs/orders/checkout/spec.md'
CANDIDATE = 'mingspec/specs/orders/checkout/patches/P/spec.md'


class SpecSizeTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='mingspec size ')
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.spec = self.root / SPEC
        self.spec.parent.mkdir(parents=True)

    def run_cli(self, spec=SPEC, root=None, cli=CLI):
        return subprocess.run(
            [sys.executable, '-B', str(cli), 'spec-size',
             '--root', str(root or self.root), '--spec', spec],
            cwd=self.root, text=True, capture_output=True, timeout=10)

    def test_size_boundary_is_advisory_and_read_only(self):
        # Each block has five physical lines including a blank and a table row.
        block = b'# Rule\n\n| a | b |\n```text\n```\n'
        cases = [(b'', 0), (block * 60, 300),
                 (block * 60 + b'final', 301),
                 ((block * 60).replace(b'\n', b'\r\n'), 300),
                 ((block * 60 + b'final\n').replace(b'\n', b'\r\n'), 301)]
        for spec, content, expected in ((spec, content, expected)
                                      for spec in (SPEC, CANDIDATE)
                                      for content, expected in cases):
            with self.subTest(spec=spec, lines=expected, ending=content[-8:]):
                path = self.root / spec
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(content)
                before = {str(p.relative_to(self.root)): p.read_bytes()
                          for p in self.root.rglob('*') if p.is_file()}
                result = self.run_cli(spec=spec)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                self.assertIn(f'{spec}: {expected} 行', result.stdout)
                self.assertEqual('提醒' in result.stdout, expected > 300)
                if expected > 300:
                    self.assertIn('拆分', result.stdout)
                    self.assertIn('保留理由', result.stdout)
                self.assertEqual(before, {str(p.relative_to(self.root)): p.read_bytes()
                                         for p in self.root.rglob('*') if p.is_file()})

    def test_invalid_sources_are_not_reported_as_checked(self):
        self.spec.write_text('# Main\n', encoding='utf-8')
        for wrong in ('', str(self.spec), '../spec.md',
                      'mingspec/specs/orders/checkout/patches/P/tasks.md',
                      'mingspec/specs/orders/checkout/history/P/spec.md',
                      'mingspec/specs/orders/checkout/patches/P/nested/spec.md',
                      'mingspec/specs/orders/checkout/patches//spec.md',
                      'mingspec/specs/orders/checkout/patches/../spec.md',
                      'mingspec/specs/orders/checkout/patches/P/./spec.md',
                      'mingspec\\specs\\orders\\checkout\\patches\\P\\spec.md',
                      'mingspec/specs/orders/checkout/../checkout/spec.md'):
            with self.subTest(path=wrong):
                result = self.run_cli(spec=wrong)
                self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
        result = self.run_cli(root=self.root / 'missing')
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.spec.unlink()
        for kind in ('missing', 'directory', 'invalid-utf8', 'fifo'):
            with self.subTest(kind=kind):
                if self.spec.is_dir():
                    self.spec.rmdir()
                elif self.spec.exists():
                    self.spec.unlink()
                if kind == 'directory':
                    self.spec.mkdir()
                elif kind == 'invalid-utf8':
                    self.spec.write_bytes(b'\xff\n')
                elif kind == 'fifo':
                    import os
                    os.mkfifo(self.spec)
                result = self.run_cli()
                self.assertEqual(result.returncode, 4, result.stdout + result.stderr)
                self.assertIn('未检查', result.stdout + result.stderr)
                if self.spec.is_dir():
                    self.spec.rmdir()
                elif self.spec.exists():
                    self.spec.unlink()

    def test_links_cannot_escape_project_or_select_candidate(self):
        with tempfile.TemporaryDirectory() as outside:
            external = Path(outside) / 'spec.md'
            external.write_bytes(b'outside\n')
            candidate = self.spec.parent / 'patches/P/spec.md'
            candidate.parent.mkdir(parents=True)
            candidate.write_bytes(b'candidate\n' * 301)
            for target in (external, candidate, self.spec):
                with self.subTest(target=str(target)):
                    self.spec.symlink_to(target)
                    try:
                        result = self.run_cli()
                        self.assertEqual(result.returncode, 4, result.stdout + result.stderr)
                        self.assertIn('未检查', result.stdout)
                    finally:
                        self.spec.unlink()
            self.assertEqual(external.read_bytes(), b'outside\n')
            self.assertEqual(candidate.read_bytes(), b'candidate\n' * 301)

    def test_candidate_read_failures_are_reported_as_unchecked(self):
        path = self.root / CANDIDATE
        path.parent.mkdir(parents=True)
        for kind in ('missing', 'directory', 'invalid-utf8', 'fifo'):
            with self.subTest(kind=kind):
                if kind == 'directory':
                    path.mkdir()
                elif kind == 'invalid-utf8':
                    path.write_bytes(b'\xff\n')
                elif kind == 'fifo':
                    import os
                    os.mkfifo(path)
                result = self.run_cli(spec=CANDIDATE)
                self.assertEqual(result.returncode, 4, result.stdout + result.stderr)
                self.assertIn('未检查', result.stdout)
                if path.is_dir():
                    path.rmdir()
                elif path.exists():
                    path.unlink()

    def test_links_preserve_spec_kind_and_read_only_the_selected_target(self):
        with tempfile.TemporaryDirectory() as outside:
            external = Path(outside) / 'spec.md'
            external.write_bytes(b'external\n')
            for spec, other, wrong in (
                    (SPEC, 'mingspec/specs/orders/other/spec.md', CANDIDATE),
                    (CANDIDATE, 'mingspec/specs/orders/other/patches/Q/spec.md', SPEC)):
                path = self.root / spec
                path.parent.mkdir(parents=True, exist_ok=True)
                same_kind = self.root / other
                same_kind.parent.mkdir(parents=True, exist_ok=True)
                same_kind.write_bytes(b'line\n' * 301)
                opposite = self.root / wrong
                opposite.parent.mkdir(parents=True, exist_ok=True)
                opposite.write_bytes(b'wrong-kind\n')
                for target, code in ((same_kind, 0), (opposite, 4), (external, 4), (path, 4)):
                    with self.subTest(spec=spec, target=str(target)):
                        if path.exists():
                            path.unlink()
                        path.symlink_to(target)
                        try:
                            result = self.run_cli(spec=spec)
                            self.assertEqual(result.returncode, code, result.stdout + result.stderr)
                            if code == 0:
                                self.assertIn(f'{spec}: 301 行', result.stdout)
                            else:
                                self.assertIn('未检查', result.stdout)
                        finally:
                            path.unlink()
                self.assertEqual(same_kind.read_bytes(), b'line\n' * 301)
                self.assertEqual(opposite.read_bytes(), b'wrong-kind\n')
            self.assertEqual(external.read_bytes(), b'external\n')

    def test_relocated_product_checks_only_explicit_target(self):
        with tempfile.TemporaryDirectory(prefix='moved mingspec ') as directory:
            product = Path(directory)
            for name in ('scripts', 'skills', 'templates'):
                shutil.copytree(ROOT / name, product / name)
            self.spec.write_bytes(b'current\n' * 301)
            unrelated = self.root / 'mingspec/specs/other/module/spec.md'
            unrelated.parent.mkdir(parents=True)
            unrelated.write_bytes(b'\xff')
            candidate = self.spec.parent / 'patches/P/spec.md'
            candidate.parent.mkdir(parents=True)
            candidate.write_bytes(b'\xff')
            result = self.run_cli(cli=product / 'scripts/mingspec')
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertIn(f'{SPEC}: 301 行', result.stdout)
            self.assertNotIn('未检查', result.stdout)
            candidate.write_bytes(b'candidate\n' * 301)
            self.spec.write_bytes(b'\xff')
            result = self.run_cli(spec=CANDIDATE, cli=product / 'scripts/mingspec')
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertIn(f'{CANDIDATE}: 301 行', result.stdout)


if __name__ == '__main__':
    unittest.main()
