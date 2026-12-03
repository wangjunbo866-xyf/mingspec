"""Real file checks for canonical documents and linked document resources."""
import subprocess
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

CHECKER = Path(__file__).resolve().parents[1] / "scripts/check_documents.py"


class DocumentChecks(unittest.TestCase):
    def run_check(self, root, cwd=None, args=()):
        return subprocess.run([sys.executable, "-B", str(CHECKER), str(root), *args],
                              cwd=cwd, capture_output=True, text=True)

    def test_history_distinguishes_code_spans_reference_links_and_false_fences(self):
        begin = '<!-- mingspec:historical-paths begin: original output -->\n'
        end = '<!-- mingspec:historical-paths end -->\n'
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            cases = [
                (begin + '`[Source](/home/alice/old.md)`\n' + end, True),
                (begin + '``[Source](/home/alice/old.md)``\n' + end, True),
                (begin + '`old output\n[Source](/home/alice/old.md)`\n' + end, True),
                (begin + '[Source][src]\n[src]: /home/alice/old.md\n' + end, False),
                (begin + '[Source][src]\n[src]: </opt/old.md>\n' + end, False),
                ('```not-a-fence```\n[Source](/opt/old.md)\n', False),
                ('`unclosed example\n\n[Source](/opt/old.md)\n\nnext paragraph `\n', False),
                (r'\`[Source](/opt/old.md)\`' + '\n', False),
                ('`unclosed\n# Another Block\n[Source](/opt/old.md)\n`\n', False),
            ]
            for text, allowed in cases:
                with self.subTest(text=text):
                    (root / 'entry.md').write_text('# Entry\n' + text)
                    result = self.run_check(root, args=('--check', 'paths'))
                    self.assertEqual(result.returncode == 0, allowed, result.stdout)

    def test_checker_without_python_B_does_not_write_into_product(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            product = root / 'scripts'; product.mkdir()
            for name in ('check_documents.py', 'portable_paths.py'):
                shutil.copy2(CHECKER.parent / name, product / name)
            (root / 'entry.md').write_text('# Entry\n./tool --root .\n')
            before = {str(p.relative_to(root)): p.read_bytes() for p in root.rglob('*') if p.is_file()}
            result = subprocess.run([sys.executable, str(product / CHECKER.name), str(root),
                                     '--check', 'all'], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertEqual(before, {str(p.relative_to(root)): p.read_bytes()
                                      for p in root.rglob('*') if p.is_file()})
            self.assertFalse((product / '__pycache__').exists())

    def test_portable_paths_cover_prose_inline_and_command_blocks(self):
        paths = ['/home/alice/project', '/Users/alice/project', '/root/project',
                 '/mnt/c/Users/Alice/project', 'C:/work/project', r'C:\Users\Alice\repo',
                 r'C:\\Users\\Alice\\repo', r'\\server\share\repo', '//server/share/repo',
                 'file:///opt/local/repo', '%2Fhome%2Falice%2Frepo']
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for value in paths:
                for text in (f'# Entry\n\nRun {value}\n',
                             f'# Entry\n\n`{value}`\n',
                             f'# Entry\n\n```sh\nrun "{value}"\n```\n'):
                    with self.subTest(value=value, text=text):
                        (root / 'entry.md').write_text(text)
                        result = self.run_check(root, args=('--check', 'paths'))
                        self.assertNotEqual(result.returncode, 0, result.stdout)
                        self.assertIn('personal or machine-specific path', result.stdout)
                        self.assertRegex(result.stdout, r'entry\.md:[34]:')

    def test_portable_historical_blocks_preserve_bytes_but_not_active_links(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            p = root / 'entry.md'
            p.write_text('# Entry\n<!-- mingspec:historical-paths begin: original run -->\n'
                         '```sh\ncd /home/alice/old\n```\n'
                         '<!-- mingspec:historical-paths end -->\nRun ./tool --root .\n')
            before = p.read_bytes()
            result = self.run_check(root, args=('--check', 'paths'))
            self.assertEqual(result.returncode, 0, result.stdout)
            self.assertIn('Historical path lines retained: 1', result.stdout)
            self.assertEqual(p.read_bytes(), before)
            p.write_text(p.read_text().replace('cd /home/alice/old', '[Source](/home/alice/old.md)'))
            # A link in a code example is raw historical text, not an active link.
            self.assertEqual(self.run_check(root, args=('--check', 'paths')).returncode, 0)
            p.write_text(p.read_text().replace('```sh\n', '').replace('```\n', ''))
            result = self.run_check(root, args=('--check', 'paths'))
            self.assertNotEqual(result.returncode, 0)
            self.assertIn('local link must be relative', result.stdout)

    def test_bad_history_markers_cannot_hide_current_commands(self):
        begin = '<!-- mingspec:historical-paths begin: old run -->\n'
        end = '<!-- mingspec:historical-paths end -->\n'
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for text in (begin + '/home/alice/a\n', end,
                         begin + begin + end + end,
                         '<!-- mingspec:historical-paths begin: -->\n/home/alice/a\n' + end,
                         begin + '/home/alice/old\n' + end + 'run /home/alice/current\n'):
                with self.subTest(text=text):
                    (root / 'entry.md').write_text('# Entry\n' + text)
                    result = self.run_check(root, args=('--check', 'paths'))
                    self.assertNotEqual(result.returncode, 0, result.stdout)

    def test_portable_commands_survive_relocation_and_urls_are_not_paths(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            root = base / 'original'
            root.mkdir()
            (root / 'entry.md').write_text(
                '# Entry\n./.local/bin/mingspec tasks --root .\n'
                'python3 "$MINGSPEC_ROOT/scripts/mingspec" tasks --root .\n'
                'https://example.test/home/alice/repo\n'
                'ssh://git@example.test/project.git\n'
                'agentflow://runs/{runId}/artifacts/{artifactId}\n'
                'https://<token>.preview.example.test/\n'
                '[Web](https://example.test/C:/Users/alice)\n'
                '`/path/to/mingspec` `/home/<user>/repo` `/usr/bin/python3`\n')
            before = (root / 'entry.md').read_bytes()
            moved = base / 'another location'
            root.rename(moved)
            result = self.run_check(moved, args=('--check', 'all'))
            self.assertEqual(result.returncode, 0, result.stdout)
            self.assertEqual((moved / 'entry.md').read_bytes(), before)

    def test_portable_selection_is_explicit_confined_and_nonempty(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            root = base / 'project'
            root.mkdir()
            (root / 'current.md').write_text('# Entry\n./tool --root .\n')
            (root / 'old.md').write_text('# Old\n/home/alice/old\n')
            (base / 'outside.md').write_bytes(b'\xff')
            (root / 'outside-link.md').symlink_to(base / 'outside.md')
            result = self.run_check(root, args=('--check', 'paths', '--files', 'current.md'))
            self.assertEqual(result.returncode, 0, result.stdout)
            for selected in ('../outside.md', 'outside-link.md', 'missing.md', '.', str(root / 'current.md')):
                result = self.run_check(root, args=('--check', 'paths', '--files', selected))
                self.assertNotEqual(result.returncode, 0, (selected, result.stdout))
                self.assertNotIn('Traceback', result.stderr)
            self.assertNotEqual(self.run_check(root, args=('--check', 'paths', '--files')).returncode, 0)
            empty = base / 'empty'; empty.mkdir()
            self.assertNotEqual(self.run_check(empty, args=('--check', 'paths')).returncode, 0)

    def test_compatibility_link_uses_canonical_relative_resources(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "canonical").mkdir()
            (root / "compatibility").mkdir()
            (root / "canonical/entry.md").write_text("# Entry\n\n[Source](source.md#stable)\n")
            (root / "canonical/source.md").write_text('# Source\n\n<a id="stable"></a>\n')
            (root / "compatibility/spec.md").symlink_to("../canonical/entry.md")
            result = self.run_check(root)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            (root / "canonical/source.md").write_text("# Source\n")
            result = self.run_check(root)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("missing anchor", result.stdout)

    def test_broken_canonical_link_is_not_hidden_by_compatibility(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "canonical").mkdir()
            (root / "compatibility").mkdir()
            (root / "canonical/entry.md").write_text("# Entry\n\n[Missing](missing.md)\n")
            (root / "compatibility/spec.md").symlink_to("../canonical/entry.md")
            result = self.run_check(root)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("missing target", result.stdout)

    def test_relative_links_and_relative_or_absolute_root_are_read_only(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "project"
            (root / "docs").mkdir(parents=True)
            (root / "docs/source name.md").write_text('# Source\n\n<a id="stable"></a>\n')
            (root / "asset.txt").write_text("asset\n")
            (root / "docs/entry.md").write_text(
                "# Entry\n\n[Self](#entry) [Source](../docs/source%20name.md#stable)\n"
                "[Asset](../asset.txt) [Directory](../docs/)\n")
            before = {p.relative_to(root): p.read_bytes() for p in root.rglob('*') if p.is_file()}
            for argument in (root, Path("project")):
                with self.subTest(argument=argument):
                    result = self.run_check(argument, cwd=directory)
                    self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertEqual(before, {p.relative_to(root): p.read_bytes()
                                      for p in root.rglob('*') if p.is_file()})

    def test_machine_specific_links_are_rejected_even_when_targets_exist(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            target = root / "source.txt"
            target.write_text("exists\n")
            for link in (str(target), str(target).replace('/', '%2F'), target.as_uri(),
                         'FILE:///tmp/source.txt', 'file%3A///tmp/source.txt',
                         'C:/source.md', r'C:\source.md', 'C:source.md',
                         'C%3A%5Csource.md', r'\\server\share\source.md',
                         '//server/share/source.md', '%5C%5Cserver%5Cshare%5Csource.md'):
                with self.subTest(link=link):
                    (root / "entry.md").write_text(f"# Entry\n\n[Source]({link})\n")
                    result = self.run_check(root)
                    self.assertNotEqual(result.returncode, 0, result.stdout)
                    self.assertIn("local link must be relative", result.stdout)
                    self.assertNotIn("Traceback", result.stderr)

    def test_relative_escape_is_rejected_before_reading_external_anchors(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "project"
            root.mkdir()
            # A sibling whose name starts with the root name is still outside.
            sibling = root.parent / "project-other"
            sibling.mkdir()
            (sibling / "outside.md").write_bytes(b'\xff')
            for link in ('../project-other/outside.md#secret',
                         '%2E%2E/project-other/outside.md#secret'):
                with self.subTest(link=link):
                    (root / "entry.md").write_text(f"# Entry\n\n[Outside]({link})\n")
                    result = self.run_check(root)
                    self.assertNotEqual(result.returncode, 0)
                    self.assertIn("target outside root", result.stdout)
                    self.assertNotIn("Traceback", result.stderr)

    def test_scanned_markdown_symlink_cannot_read_external_document(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "project"
            root.mkdir()
            outside = root.parent / "outside.md"
            outside.write_bytes(b'\xff')
            (root / "entry.md").symlink_to(outside)
            result = self.run_check(root)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("document outside root", result.stdout)
            self.assertNotIn("Traceback", result.stderr)

    def test_linked_file_or_directory_symlink_cannot_escape(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "project"
            root.mkdir()
            outside = root.parent / "outside"
            outside.mkdir()
            (outside / "source.md").write_bytes(b'\xff')
            (root / "file-link").symlink_to(outside / "source.md")
            (root / "directory-link").symlink_to(outside, target_is_directory=True)
            for link in ('file-link#secret', 'directory-link/source.md#secret', 'directory-link/'):
                with self.subTest(link=link):
                    (root / "entry.md").write_text(f"# Entry\n\n[Outside]({link})\n")
                    result = self.run_check(root)
                    self.assertNotEqual(result.returncode, 0)
                    self.assertIn("target outside root", result.stdout)
                    self.assertNotIn("Traceback", result.stderr)

    def test_external_urls_are_reported_as_unchecked(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "entry.md").write_text(
                "# Entry\n\n[Web](https://example.invalid/missing#anchor)\n"
                "[Mail](mailto:owner@example.invalid)\n")
            result = self.run_check(root)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertIn("Skipped external links: 2 (not checked)", result.stdout)

    def test_control_characters_cannot_hide_local_addresses(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for link in ('fi\tle:///tmp/outside.md', '\x01file:///tmp/outside.md',
                         'C\t:/outside.md', 'fi%09le:///tmp/outside.md',
                         '%01file:///tmp/outside.md', 'C%0A:/outside.md'):
                with self.subTest(link=link):
                    (root / "entry.md").write_text(f"# Entry\n\n[Source]({link})\n")
                    result = self.run_check(root)
                    self.assertNotEqual(result.returncode, 0, result.stdout)
                    self.assertIn("invalid link: control character", result.stdout)
                    self.assertNotIn("Traceback", result.stderr)

    def test_unresolvable_paths_report_findings_without_tracebacks(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "loop.md").symlink_to("loop.md")
            (root / "entry.md").write_text("# Entry\n\n[Loop](loop.md#anchor)\n")
            result = self.run_check(root)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("cannot resolve", result.stdout)
            self.assertNotIn("Traceback", result.stderr)
