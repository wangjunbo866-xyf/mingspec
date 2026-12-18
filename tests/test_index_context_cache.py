"""Exercise context snapshots and the shared format-1 database via the CLI."""

from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import unittest

if __package__:
    from . import test_index_search as p1
else:
    import test_index_search as p1


SCOPES = ('current', 'patches', 'tasks', 'runbook')
PATCH = p1.PATCH
SPEC = PATCH + '/spec.md'
TASKS = PATCH + '/tasks.md'
DESIGN = PATCH + '/design.md'
EVIDENCE = PATCH + '/trial.md'
DETAILS = (p1.MAIN, SPEC, TASKS)
T4 = ('--patch', PATCH, '--task', 'T4')
AC = ('--patch', PATCH, '--ac', 'AC-03', '--impact')
DOCUMENT = p1.SPEC + '''
## 1. Goal and Scope
只定位退款记录。

## 2. Current State and Impact

| 文件 | AC | 同步结果 |
| --- | --- | --- |
| docs/review.md | 03 | 待核对 |

## 3. Behavior and Acceptance

<a id="rule-work"></a>
### Work
应复核退款。

<a id="q1"></a>
退款是否已核实？

### Acceptance

| ID | 条件 | 预期 | 验法 |
| --- | --- | --- | --- |
| AC-03 | 退款 | 复核 | 试用 |
| AC-09 | 验收 | 复核 | 试用 |
'''
LISTING = p1.HEADER + '''## T1 Check Result
- state: completed
- blocked_by: []
- rules: ["spec.md#rule-work"]
- acs: ["spec.md#AC-03"]
- questions: []

## T4 Verify
- state: pending
- blocked_by: ["T1"]
- rules: ["spec.md#rule-work", "design.md#decision"]
- acs: ["spec.md#AC-09"]
- questions: [["spec.md#q1", "spec.md#q1"]]

验证时回读[试用](trial.md#trial)。
'''
NOTES = '# Trial\n\noutside-evidence-A\n'
DECISION = '# Decision\n\noutside-definition-A\n'

# Count actual parser calls, distinguishing unregistered definitions and
# evidence from structures eligible for reuse. A marker guards against a
# missing hook being mistaken for a successful zero-parse cache hit.
OBSERVE = '''
import json, mingspec_index_context as ctx
def trace(parser, kind):
    def count(path, text, role):
        print(json.dumps([kind, path, role]), file=sys.stderr)
        return parser(path, text, role)
    return count
product.parse_source = trace(product.parse_source, 'search')
ctx.parse_detail = trace(ctx.parse_detail, 'detail')
print('observing', file=sys.stderr)
'''


class ContextProject(p1.IndexProject):
    def setUp(self):
        super().setUp()
        self.write(SPEC, DOCUMENT)
        self.write(TASKS, LISTING)
        self.write(DESIGN, DECISION)
        self.write(EVIDENCE, NOTES)
        self.write(p1.BOOK, '# Experience\n[Lessons](PITFALLS.md)\n')
        self.write(p1.PITFALLS, p1.EXPERIENCE)
        self.db = self.root / p1.DATABASE
        self.config = self.root / p1.CONFIG

    def command(self, *args, cli=p1.CLI):
        return [sys.executable, '-B', str(cli), 'index', 'context', '--root', str(self.root), *args]

    def context(self, *args, code=0, hook='', observed=None, cli=p1.CLI, **options):
        if observed is not None:
            hook = OBSERVE + hook
        if hook:
            options['env'] = self.instrument(hook, observer=False)
        result = subprocess.run(self.command(*args, '--json', cli=cli), encoding='utf-8',
                                capture_output=True, timeout=30, **options)
        self.assertEqual(result.returncode, code, (result.stderr, result.stdout))
        if observed is not None:
            messages = result.stderr.splitlines()
            self.assertEqual(messages[:1], ['observing'], result.stderr)
            observed.extend(json.loads(line) for line in messages[1:])
        else:
            self.assertEqual(result.stderr, '')
        data = json.loads(result.stdout)
        if code:
            self.assertEqual(set(data), {'error'})
            error = data['error']
            self.assertTrue(error['message'])
            if code in (3, 4):
                self.assertEqual(error['code'], {3: 'SNAPSHOT_CHANGED', 4: 'SOURCE_UNAVAILABLE'}[code])
            return error
        self.assertIs(data['fresh'], True)
        self.assertEqual(data['complete'], not data['gaps'])
        return data

    def compare(self, *args, sources=(), details=(), hook=''):
        events = []
        data = self.context(*args, observed=events, hook=hook)
        self.assertCountEqual([(kind, path) for kind, path, role in events if role != 'extra'],
                              [('search', path) for path in sources] +
                              [('detail', path) for path in details])
        self.assertEqual(data, self.context(*args, '--read-only', hook=hook))
        return data

    def enable(self):
        return self.search('--enable-cache', read_only=False)

    def tree(self):
        return {p.relative_to(self.root).as_posix():
                os.readlink(p) if p.is_symlink() else p.read_bytes() if p.is_file() else None
                for p in self.root.rglob('*')}

    def baseline(self, scopes=SCOPES):
        """Inspect the committed rows before any search can repair a damaged scope."""
        with closing(sqlite3.connect(self.db.as_uri() + '?mode=ro', uri=True)) as db:
            self.assertEqual(db.execute('SELECT * FROM project').fetchall(),
                             [(str(self.root.resolve()), Path(p1.DATABASE).parent.as_posix(), 1)])
            marks = ','.join('?' for _ in scopes)
            rows = {table: db.execute(
                f'SELECT rowid, * FROM {table} WHERE scope IN ({marks}) ORDER BY rowid',
                scopes).fetchall() for table in ('manifests', 'sources', 'owners', 'entries')}
            rows['documents'] = db.execute(
                f'''SELECT DISTINCT d.rowid, d.* FROM documents d JOIN sources s
                    USING(path, role, digest, version) WHERE s.scope IN ({marks})
                    ORDER BY d.rowid''', scopes).fetchall()
            return rows

    def assert_unchanged_error(self, code, *args, **options):
        before = self.tree()
        error = self.context(*args, code=code, **options)
        self.assertEqual(self.tree(), before)
        return error


class CompatibilityTests(ContextProject):
    def setUp(self):
        super().setUp()
        # The public package can always exercise its own five-file search
        # client. Set MINGSPEC_P1_ROOT to replay with the preserved original.
        old = os.environ.get('MINGSPEC_P1_ROOT')
        source = Path(old) / 'scripts' if old else p1.CLI.parent
        install = self.root.parent / 'five scripts' / 'scripts'
        install.mkdir(parents=True)
        for name, digest in (('mingspec', '3c4ca523d3ce'), ('mingspec_tasks.py', '7612786d135a'),
                             ('mingspec_index.py', 'd151e97b55cb'),
                             ('mingspec_index_store.py', '117cdeab9206'),
                             ('mingspec_index_markdown.py', 'f221d653af13')):
            path = Path(shutil.copy2(source / name, install))
            if old:
                self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest()[:12], digest)
        self.old = install / 'mingspec'
        self.warm = {scope: self.search('--scope', scope, *(() if i else ('--enable-cache',)),
                                        read_only=False, cli=self.old)
                     for i, scope in enumerate(SCOPES)}
        self.before = self.baseline()
        self.assertEqual({row[1] for row in self.before['manifests']}, set(SCOPES))
        for table in ('sources', 'owners', 'entries'):
            self.assertEqual({row[1] for row in self.before[table]}, set(SCOPES))
        task, = [json.loads(row[-2]) for row in self.before['documents'] if row[2] == 'tasks']
        self.assertEqual([i['id'] for i in task['items']], ['T1', 'T4'])
        for item in task['items']:
            self.assertNotIn('field_lines', item)
            self.assertNotIn('fields', item)
        self.saved = self.config.read_bytes(), self.config.stat().st_ino, self.db.stat().st_ino

    def assert_original_database(self):
        self.assertEqual((self.config.read_bytes(), self.config.stat().st_ino, self.db.stat().st_ino),
                         self.saved)
        self.assertEqual(self.baseline(), self.before)

    def assert_search(self, client):
        for scope in SCOPES:
            self.assertEqual(self.search('--scope', scope, read_only=False, cli=client),
                             self.warm[scope])
        self.assert_original_database()

    def test_context_v1_is_refreshed_once_without_touching_search_or_changing_format(self):
        # Seed version-1 keys through a separate process. Never let a v1
        # snapshot authorize a write or reuse a detail from that generation.
        prior = self.compare(*T4, details=DETAILS, hook='product.CONTEXT_VERSION = 1\n')
        self.assert_unchanged_error(3, *T4, '--snapshot', prior['snapshot_id'])
        self.assert_original_database()
        latest = self.compare(*T4, details=DETAILS)
        self.assertNotEqual(latest['snapshot_id'], prior['snapshot_id'])
        self.assert_original_database()
        cached = self.db.read_bytes()
        self.assert_search(self.old)
        self.assertEqual(self.compare(*T4), latest)
        self.assertEqual(self.db.read_bytes(), cached)

    def test_context_fills_only_its_own_roles_and_keeps_every_search_baseline(self):
        task = self.compare(*T4, details=DETAILS)
        self.assert_original_database()
        target = task['target']
        self.assertEqual(target['fields'], dict(
            state='pending', blocked_by=['T1'], rules=['spec.md#rule-work', 'design.md#decision'],
            acs=['spec.md#AC-09'], questions=[['spec.md#q1', 'spec.md#q1']]))
        self.assertEqual(target['field_lines'], dict(state=13, blocked_by=14, rules=15,
                                                      acs=16, questions=17))
        self.assertTrue(task['complete'], task['gaps'])
        self.assertEqual(task['evidence'][0]['status'], 'verified')
        cached = self.db.read_bytes()
        for marker in (b'outside-evidence-A', b'outside-definition-A'):
            self.assertNotIn(marker, cached)
        impact = self.compare(*AC)
        self.assertEqual([t['id'] for t in impact['impact']['downstream']], ['T4'])
        self.assertNotEqual(task['snapshot_id'], impact['snapshot_id'])
        self.assertEqual(task, self.compare(*T4))
        self.write(EVIDENCE, NOTES.replace('A', 'B'))
        latest = self.compare(*T4)
        self.assertNotEqual(task['snapshot_id'], latest['snapshot_id'])
        self.assertNotEqual(task['evidence'][0]['sha256'], latest['evidence'][0]['sha256'])
        self.assertEqual(impact, self.compare(*AC))  # T4 is downstream, not direct.
        self.assertEqual(self.db.read_bytes(), cached)
        self.assert_original_database()
        self.assert_search(p1.CLI)
        self.assert_search(self.old)
        self.assertEqual(latest, self.compare(*T4))
        self.assertEqual(self.db.read_bytes(), cached)

    def test_switch_directly_to_original_search_then_reuse_its_one_source_update(self):
        task = self.compare(*T4, details=DETAILS)
        self.assert_original_database()
        self.assert_search(self.old)
        unchanged = ('current', 'patches', 'runbook', 'context')
        before = self.baseline(unchanged)
        self.write(SPEC, DOCUMENT.replace('revision: R2', 'revision: R3'))
        updates = self.search('--scope', 'tasks', read_only=False, cli=self.old)
        self.assertEqual([item['revision'] for item in updates['items']], ['R3', 'R3'])
        self.assertEqual(self.baseline(unchanged), before)
        old_tasks = {row[2]: row[4] for row in self.before['sources'] if row[1] == 'tasks'}
        new_tasks = {row[2]: row[4] for row in self.baseline(('tasks',))['sources']}
        self.assertEqual(set(old_tasks), set(new_tasks))
        self.assertEqual([p for p in old_tasks if old_tasks[p] != new_tasks[p]], [SPEC])
        updated = self.baseline()
        latest = self.compare(*T4, details=[SPEC])
        self.assertEqual(self.baseline(), updated)
        self.assertEqual(latest['target']['revision'], 'R3')
        self.assertNotEqual(task['snapshot_id'], latest['snapshot_id'])
        self.assertEqual(latest, self.compare(*T4))
        self.assertEqual(self.search('--scope', 'tasks', read_only=False, cli=self.old), updates)

    def test_unrecognized_format_is_preserved_and_never_used_in_strict_mode(self):
        with closing(sqlite3.connect(self.db)) as db, db:
            db.execute('UPDATE project SET format=2')
        before = self.tree()
        for client in (self.old, p1.CLI):
            for scope in SCOPES:
                error = self.search('--scope', scope, read_only=False, cli=client, code=1)
                self.assertEqual(error['code'], 'INDEX_ERROR')
                self.assertEqual(self.search('--scope', scope, cli=client), self.warm[scope])
        self.assertEqual(self.context(*T4, code=1)['code'], 'INDEX_ERROR')
        self.assertTrue(self.context(*T4, '--read-only')['complete'])
        self.assertEqual(self.tree(), before)


class FileTableCacheTests(ContextProject):
    def test_reuse_warm_scopes_and_query_time_file_associations(self):
        # Use a genuine pre-upgrade install when available. The portable
        # package can exercise the same warm-scope checks with its own CLI.
        previous = os.environ.get('MINGSPEC_FILE_TABLE_V2_ROOT')
        client = Path(previous).resolve() / 'scripts/mingspec' if previous else p1.CLI
        if previous:
            for name, digest in [('mingspec_index.py', 'd3b2fa29a19b'),
                                 ('mingspec_index_impact.py', '94ba38db4444')]:
                self.assertEqual(hashlib.sha256((client.parent / name).read_bytes()).hexdigest()[:12],
                                 digest)
        text = DOCUMENT.replace('文件 | AC |', '文件 | AC / 核对依据 |').replace(
            '03 | 待核对 |', 'AC-03（对照） | 待核对 |\n\n'
            '| 文件 | 操作 | 验收 |\n| --- | --- | --- |\n| a | 改 | AC-03 至 04 |').replace(
            '| AC-09 |', '| AC-04 | B | B | B |\n| AC-09 |')
        self.write(SPEC, text)
        pristine = self.tree()
        strict = self.context(*AC, '--read-only')
        self.assertEqual(self.tree(), pristine)
        self.assertEqual([f['line'] for f in strict['impact']['files']], [15, 19])
        self.search('--enable-cache', cli=client, read_only=False)
        scopes = {s: self.search('--scope', s, cli=client, read_only=False) for s in SCOPES}
        same = [AC[:-1], (*T4, '--impact'), ('--patch', PATCH, '--rule', 'rule-work', '--impact')]
        others = [self.context(*args, cli=client) for args in same]
        old = self.context(*AC, cli=client)
        before = self.tree()
        mtime = self.db.stat().st_mtime_ns
        if previous:
            self.assertEqual(old['impact']['files'], [])
            self.assertEqual([(g['code'], g['line']) for g in old['gaps']],
                             [('file_table', 15), ('file_table', 17)])
            self.assert_unchanged_error(3, *AC, '--snapshot', old['snapshot_id'])
            self.assert_unchanged_error(3, *AC, '--snapshot', strict['snapshot_id'], cli=client)
        self.assertEqual(self.compare(*AC), strict)
        for args, result in zip(same, others):
            self.assertEqual(self.compare(*args, '--snapshot', result['snapshot_id']), result)
        for scope, result in scopes.items():
            self.assertEqual(self.search('--scope', scope, '--snapshot', result['snapshot_id'],
                                         read_only=False), result)
        with ThreadPoolExecutor(max_workers=6) as pool:
            queries = [(cli, result) for cli, result in [(client, old), (p1.CLI, strict)] * 3]
            readers = [pool.submit(self.context, *AC, '--snapshot', r['snapshot_id'], cli=cli)
                       for cli, r in queries]
            for reader, (_, expected) in zip(readers, queries):
                self.assertEqual(reader.result(), expected)
        self.assertEqual(self.tree(), before)
        self.assertEqual(self.db.stat().st_mtime_ns, mtime)


class SnapshotTests(ContextProject):
    def setUp(self):
        super().setUp()
        self.search_id = self.enable()['snapshot_id']
        self.task = self.compare(*T4, sources=(TASKS, SPEC), details=DETAILS)
        self.snapshot = self.task['snapshot_id']

    def stale(self, *args, snapshot=None, **options):
        error = self.assert_unchanged_error(3, *args, '--snapshot', snapshot or self.snapshot, **options)
        for term in ('参数', '来源'):
            self.assertIn(term, error['message'])

    def test_file_table_version_affects_only_ac_impact_not_cached_documents(self):
        prior = 'product.FILE_TABLE_VERSION = 2\n'
        before = self.tree()
        for version in (1, 2):
            previous = self.context(*AC, hook=f'product.FILE_TABLE_VERSION = {version}\n')
            self.stale(*AC, snapshot=previous['snapshot_id'])
        data = self.compare(*AC)
        self.assertTrue(data['complete'], data['gaps'])
        self.assertEqual([r['file'] for r in data['impact']['files']], ['docs/review.md'])
        for args in (AC[:-1], (*T4, '--impact'), T4, ('--patch', PATCH, '--rule', 'rule-work', '--impact')):
            old = self.context(*args, hook=prior)
            self.assertEqual(self.compare(*args, '--snapshot', old['snapshot_id']), old)
        self.assertEqual(self.tree(), before)

    def test_file_row_edits_restore_snapshots_and_only_invalidate_the_changed_structure(self):
        text = DOCUMENT.replace('文件 | AC | 同步结果', '仓内位置 | 变化 | 覆盖').replace(
            'docs/review.md | 03 | 待核对', 'notes | 保留 | 03 |\n| src | 修改 | AC-03 至 05').replace(
            '| AC-09 |', '| AC-04 | B | B | B |\n| AC-05 | C | C | C |\n| AC-09 |')
        source = self.write(SPEC, text)

        def refresh(files, *options):
            result = self.compare(*AC, *options, sources=[SPEC], details=[SPEC])
            self.assertEqual([f['file'] for f in result['impact']['files']], files)
            self.assertEqual(self.compare(*AC), result)
            return result

        first = refresh(['notes', 'src'])
        sid = first['snapshot_id']
        before = source.stat()
        self.write(SPEC, text.replace('保留 | 03', '保留 | 09'))
        os.utime(source, ns=(before.st_atime_ns, before.st_mtime_ns))
        self.assertEqual(source.stat().st_size, before.st_size)
        self.stale(*AC, snapshot=sid)
        changed = refresh(['src'])
        self.write(SPEC, text)
        self.stale(*AC, snapshot=changed['snapshot_id'])
        self.assertEqual(refresh(['notes', 'src'], '--snapshot', sid), first)
        for invalid in (text.replace('| AC-03 | 退款', '| AC-33 | 退款'),
                        text.replace('| AC-04 | B', '| AC-03 | B')):
            self.write(SPEC, invalid)
            self.assert_unchanged_error(4, *AC, '--snapshot', sid)
        self.write(SPEC, text.replace('| AC-04 | B | B | B |\n', ''))
        self.stale(*AC, snapshot=sid)
        missing = refresh(['notes'])
        self.assertEqual([(g['code'], g['line']) for g in missing['gaps']], [('file_table', 16)])
        self.write(SPEC, text.replace('| notes | 保留 | 03 |\n', ''))
        self.stale(*AC, snapshot=sid)
        self.assertTrue(refresh(['src'])['complete'])

    def test_query_identity_includes_requested_id_but_not_mode_or_path_spelling(self):
        self.assertEqual(self.task, self.compare('--patch', './' + PATCH + '/../first/',
                                                 '--task', 'T4', '--snapshot', self.snapshot))
        text = subprocess.run(self.command(*T4, '--snapshot', self.snapshot, '--read-only'),
                              capture_output=True, encoding='utf-8')
        self.assertEqual(text.returncode, 0, text.stderr)
        self.assertIn(self.snapshot, text.stdout)
        self.assertNotEqual(self.snapshot, self.search_id)
        self.stale(*T4, snapshot=self.search_id)
        self.search('--snapshot', self.snapshot, read_only=False, code=3)
        for args in ((*T4, '--impact'), (*T4[:3], 'T1'), AC):
            self.stale(*args)
        rule = ('--spec', p1.MAIN, '--rule', 'rule-refund-audit')
        sid = self.compare(*rule)['snapshot_id']
        self.stale(*rule[:3], 'audit-v1', snapshot=sid)
        for invalid in ('../' + PATCH, PATCH + '-missing'):
            self.assert_unchanged_error(4, '--patch', invalid, '--task', 'T4', '--snapshot', self.snapshot)
        self.assert_unchanged_error(4, *T4[:3], 'T9', '--snapshot', self.snapshot)

    def test_equal_size_and_mtime_edits_missing_and_restored_extra_inputs(self):
        cached = self.db.read_bytes()
        for path, text in ((DESIGN, DECISION), (EVIDENCE, NOTES)):
            source = self.root / path
            before = source.stat()
            self.write(path, text.replace('-A', '-B'))
            os.utime(source, ns=(before.st_atime_ns, before.st_mtime_ns))
            self.assertEqual(source.stat().st_size, before.st_size)
            self.stale(*T4)
            data = self.compare(*T4)
            self.assertNotEqual(data['snapshot_id'], self.snapshot)
            field = 'references' if path == DESIGN else 'evidence'
            self.assertNotEqual(self.task[field], data[field])
            source.unlink()
            self.stale(*T4, snapshot=data['snapshot_id'])
            missing = self.compare(*T4)
            self.assertFalse(missing['complete'])
            self.write(path, text)
            self.stale(*T4, snapshot=missing['snapshot_id'])
            self.assertEqual(self.compare(*T4), self.task)
            self.assertEqual(self.db.read_bytes(), cached)

    def test_list_and_balanced_label_evidence_is_tracked_even_when_missing(self):
        for body in ('1. 记录\n    - 见[原始记录](extra.md#run)', '见[原始记录 [1]](extra.md#run)'):
            with self.subTest(body=body):
                extra = self.root / PATCH / 'extra.md'
                extra.unlink(missing_ok=True)
                self.write(TASKS, LISTING + '\n' + body + '\n')
                args = (*T4, '--impact')
                data = self.compare(*args, sources=[TASKS], details=[TASKS])
                self.assertFalse(data['complete'])
                self.assertEqual([e['status'] for e in data['evidence']], ['verified', 'missing'])
                cached = self.db.read_bytes()
                for content in ('# Run\nA\n', '# Run\nB\n'):
                    extra.write_text(content, encoding='utf-8')
                    self.stale(*args, snapshot=data['snapshot_id'])
                    self.stale(*args, '--read-only', snapshot=data['snapshot_id'])
                    data = self.compare(*args)
                    self.assertTrue(data['complete'], data['gaps'])
                    self.assertEqual(data['evidence'][-1]['sha256'],
                                     hashlib.sha256(extra.read_bytes()).hexdigest())
                    self.assertEqual(self.db.read_bytes(), cached)

    @unittest.skipUnless(os.name == 'posix', 'Uses symbolic links')
    def test_retargeting_same_bytes_is_observable_for_base_or_extra_inputs(self):
        for path in (DESIGN, EVIDENCE, SPEC):
            original = self.root / path
            other = original.with_name('other.md')
            original.rename(other)
            original.symlink_to(other)
            self.stale(*T4)
            switched = self.compare(*T4)
            self.assertNotEqual(switched['snapshot_id'], self.snapshot)
            original.unlink()
            other.rename(original)
            self.assertEqual(self.compare(*T4), self.task)

    @unittest.skipUnless(os.name == 'posix', 'Uses symbolic links')
    def test_swapping_legacy_owners_keeps_the_set_of_paths_and_all_digests(self):
        (self.root / SPEC).unlink()
        listings = LISTING.replace('format:', 'legacy_spec: proposal.md\nformat:')
        listings = listings.replace('spec.md#', 'proposal.md#')
        sources = [self.write(p1.MODULE + '/' + name + '.md', DOCUMENT) for name in ('a', 'b')]
        links = []
        for patch, source in zip((PATCH, PATCH + '-other'), sources):
            self.write(patch + '/tasks.md', listings)
            link = self.root / patch / 'proposal.md'
            link.symlink_to(source)
            links.append(link)
        first = self.context(*T4)
        rows = self.baseline(('context',))['sources']
        for link, source in zip(links, reversed(sources)):
            link.unlink()
            link.symlink_to(source)
        self.stale(*T4, snapshot=first['snapshot_id'])
        second = self.compare(*T4)
        self.assertEqual(self.baseline(('context',))['sources'], rows)
        self.assertEqual(first['target']['spec'], p1.MODULE + '/a.md')
        self.assertEqual(second['target']['spec'], p1.MODULE + '/b.md')

    def test_ignored_structure_and_map_add_rename_remove_refresh_only_affected_sources(self):
        self.write('.gitignore', 'mingspec/\n')
        ignored = PATCH + '-other/spec.md'
        renamed = PATCH + '-renamed/spec.md'
        source = self.write(ignored, DOCUMENT)
        self.stale(*T4)
        added = self.compare(*T4, sources=[ignored], details=[ignored])
        self.assertEqual(added['scope']['patches'], 2)
        source.parent.rename(self.root / Path(renamed).parent)
        moved = self.compare(*T4, sources=[renamed], details=[renamed])
        self.assertNotEqual(added['snapshot_id'], moved['snapshot_id'])
        shutil.rmtree(self.root / Path(renamed).parent)
        self.assertEqual(self.compare(*T4), self.task)
        rows = self.baseline(('context',))['sources']
        self.assertFalse({row[2] for row in rows} & {ignored, renamed})
        index = self.root / p1.MAPS[1]
        index.write_bytes(index.read_bytes().replace(b'orders.refund', b'orders.return'))
        self.stale(*T4)
        updated = self.compare(*T4, sources=[p1.MAPS[1]])
        self.assertEqual(updated['target']['module_id'], 'orders.return')

    def test_each_single_source_change_refreshes_only_its_associations(self):
        impact = self.compare(*AC)
        self.assertEqual(len(impact['impact']['edges']), 1)
        for before, after, field in [
            ('state: completed', 'state: pending', 'blockers'),
            ('["T1"]', '[]', 'blockers'),
            ('spec.md#AC-09', 'spec.md#AC-03', 'references'),
        ]:
            self.write(TASKS, LISTING.replace(before, after))
            self.stale(*T4)
            changed = self.compare(*T4, sources=[TASKS], details=[TASKS])
            self.assertNotEqual(changed[field], self.task[field])
            if after == 'state: pending':
                self.assertEqual(changed['blockers'][0]['target']['state'], 'pending')
            if after == '[]':
                self.assertEqual(self.compare(*AC)['impact']['edges'], [])
            self.write(TASKS, LISTING)
            self.assertEqual(self.compare(*T4, sources=[TASKS], details=[TASKS]), self.task)
        closure = '''
## Closure

| 模块 | 版本 | 实际规则位置 | AC |
| --- | --- | --- | --- |
| orders.refund | current-v2 | [Refund](../../spec.md#rule-refund-audit) | AC-09 |
'''
        self.write(SPEC, DOCUMENT + closure)
        original = self.compare(*T4, sources=[SPEC], details=[SPEC])
        self.assertFalse(original['closure'][0]['rules'][0]['version_changed'])
        self.write(p1.MAIN, p1.CURRENT.replace('current-v2', 'current-v3'))
        self.stale(*T4, snapshot=original['snapshot_id'])
        latest = self.compare(*T4, sources=[p1.MAIN], details=[p1.MAIN])
        self.assertTrue(latest['closure'][0]['rules'][0]['version_changed'])
        self.assertTrue(latest['complete'])

    def test_backslash_upgrade_refreshes_only_the_affected_source_and_its_detail(self):
        # Same Markdown bytes on both sides of the upgrade. The old search
        # scope must keep its own baseline while context refreshes this file.
        self.write(SPEC, DOCUMENT.replace('退款 | 复核', r'`out\` 和 `log` | 复核'))
        prior = 'product.PARSER_VERSION = product.CONTEXT_VERSION = 2\n'
        args = ('--scope', 'patches')
        old_search = self.search(*args, read_only=False, env=self.instrument(prior, False))
        old = self.context(*T4, hook=prior)
        search_before = self.baseline()
        self.stale(*T4, snapshot=old['snapshot_id'])
        current = self.compare(*T4, sources=[SPEC], details=[SPEC])
        self.assertTrue(current['complete'], current['gaps'])
        self.assertEqual(self.baseline(), search_before)
        self.assertEqual(self.compare(*T4), current)

        before = self.tree()
        error = self.search(*args, '--snapshot', old_search['snapshot_id'], read_only=False, code=3)
        self.assertEqual(error['code'], 'SNAPSHOT_CHANGED')
        self.assertEqual(self.tree(), before)
        self.assertEqual(self.search(*args, read_only=False), self.search(*args))
        stable = self.tree()
        self.assertEqual(self.compare(*T4), current)
        self.assertEqual(self.tree(), stable)

    def test_upgrade_never_reinterprets_old_raw_task_records(self):
        before = self.baseline()
        upgrade = 'product.CONTEXT_VERSION += 1\n'
        self.stale(*T4, hook=upgrade)
        changed = self.compare(*T4, details=DETAILS, hook=upgrade)
        self.assertNotEqual(self.snapshot, changed['snapshot_id'])
        self.assertEqual(self.compare(*T4, hook=upgrade), changed)
        self.assertEqual(self.baseline(), before)
        self.assertEqual(self.compare(*T4, details=DETAILS), self.task)
        self.assertEqual(self.baseline(), before)

    def test_missing_database_not_recreated_before_snapshot_or_target_validation(self):
        self.db.unlink()
        self.stale(*T4, '--impact')
        self.assert_unchanged_error(4, *T4[:3], 'absent', '--snapshot', self.snapshot)
        self.assertFalse(self.db.exists())
        self.assertEqual(self.compare(*T4, '--snapshot', self.snapshot,
                                      sources=(*p1.MAPS, *DETAILS), details=DETAILS), self.task)
        self.assertTrue(self.db.is_file())
        self.assertEqual(self.compare(*T4), self.task)


class IntegrityTests(ContextProject):
    def test_sqlite_error_after_writes_rolls_back_the_whole_refresh(self):
        self.enable()
        self.context(*T4)
        self.write(SPEC, DOCUMENT + 'changed\n')
        hook = '''
import mingspec_index_store as storage
sync = storage.synchronize
def interrupted(*args):
    sync(*args)
    raise sqlite3.OperationalError('interrupted after synchronize')
storage.synchronize = interrupted
'''
        error = self.assert_unchanged_error(1, *T4, hook=hook)
        self.assertEqual(error['code'], 'INDEX_ERROR')
        self.assertIn('interrupted after synchronize', error['message'])
        self.compare(*T4, sources=[SPEC], details=[SPEC])

    def test_source_errors_or_dangling_links_for_target_and_unrelated_tasks(self):
        self.enable()
        self.context(*T4)
        other = PATCH + '-other'
        self.write(other + '/spec.md', DOCUMENT)
        for path, old, new, line, code, check in [
            (other + '/tasks.md', 'mingspec-tasks-v1', 'v0', 2, 4, 0),
            (TASKS, '- blocked_by: ["T1"]', '', 12, 4, 3),
            (TASKS, '["T1"]', '["T999"]', 14, 0, 3),
            (TASKS, ', "spec.md#q1"', '', 17, 4, 3),
            (TASKS, ', "spec.md#q1"', ', "spec.md#missing-criterion"', 17, 0, 3),
        ]:
            with self.subTest(path=path, replacement=new):
                self.assertEqual(LISTING.count(old), 1)
                self.write(path, LISTING.replace(old, new))
                for strict in (False, True):
                    for impact in (False, True):
                        args = list(T4)
                        if impact:
                            args.append('--impact')
                        if strict:
                            args.append('--read-only')
                        if code:
                            result = self.assert_unchanged_error(code, *args)
                            self.assertEqual(result['path'], path)
                            self.assertIn(f'第 {line} 行', result['message'])
                            if path != TASKS:
                                self.assertIn('非目标 Patch', result['message'])
                                self.assertIn(PATCH, result['message'])
                        else:
                            result = self.context(*args)
                            self.assertFalse(result['complete'])
                            self.assertEqual([(g['path'], g['line']) for g in result['gaps']],
                                             [(TASKS, line)])
                            if line == 14:
                                self.assertIsNone(result['blockers'][0]['target'])
                            if line == 17:
                                self.assertEqual(result['gaps'][0]['role'], 'criterion')
                    self.search('--scope', 'tasks', '--patch', PATCH, '--id', 'T4',
                                read_only=strict, code=code)
                result = subprocess.run([sys.executable, '-B', str(p1.CLI), 'tasks', '--root',
                                         str(self.root), '--patch', PATCH], capture_output=True)
                self.assertEqual(result.returncode, check, (result.stdout, result.stderr))
                self.write(path, LISTING)
        self.assertTrue(self.context(*T4)['complete'])

    def test_strict_mode_skips_configuration_database_and_writes_even_if_broken(self):
        audit = '''
import mingspec_index_store as storage
def forbidden(*args, **kwargs):
    raise RuntimeError('accessed disk cache')
storage.read_config = storage.database_exists = forbidden
def audit(event, args):
    if event == 'sqlite3.connect' and os.fsdecode(args[0]) != ':memory:':
        forbidden()
    if event == 'open':
        path, mode, flags = args
        if '.ming-index' in str(path) or 'index.sqlite' in str(path) or flags & (
                os.O_CREAT | os.O_RDWR | os.O_WRONLY):
            forbidden()
    if event in ('os.mkdir', 'os.remove', 'os.rename', 'os.link', 'os.rmdir'):
        forbidden()
sys.addaudithook(audit)
'''
        error = self.assert_unchanged_error(1, *T4)
        self.assertEqual(error['code'], 'INDEX_NOT_ENABLED')
        self.assertIn('index search --enable-cache', error['message'])
        self.assertIn('--read-only', error['message'])
        before = self.tree()
        strict = self.context(*T4, '--read-only', hook=audit)
        self.assertEqual(self.tree(), before)
        self.enable()
        self.assertEqual(self.context(*T4), strict)
        for path in (self.db, self.config):
            path.write_bytes(b'broken')
            self.assertEqual(self.assert_unchanged_error(1, *T4)['code'], 'INDEX_ERROR')
            before = self.tree()
            self.assertEqual(self.context(*T4, '--read-only', hook=audit), strict)
            self.assertEqual(self.tree(), before)

    def test_custom_directory_and_corrupt_context_records_do_not_affect_search(self):
        custom = 'cache with spaces/team'
        warm = self.search('--enable-cache', '--cache-dir', custom, read_only=False)
        dbpath = self.root / custom / 'index.sqlite'
        strict = self.context(*T4, '--read-only')
        self.assertEqual(strict, self.context(*T4))
        healthy = dbpath.read_bytes()
        for sql in ["UPDATE documents SET parsed='{}' WHERE role='context:tasks'",
                    "DELETE FROM manifests WHERE scope='context'",
                    "DELETE FROM sources WHERE scope='context' AND role='context:tasks'"]:
            dbpath.write_bytes(healthy)
            with closing(sqlite3.connect(dbpath)) as db, db:
                self.assertGreater(db.execute(sql).rowcount, 0)
            self.assertEqual(self.assert_unchanged_error(1, *T4)['code'], 'INDEX_ERROR')
            self.assertEqual(self.search(read_only=False), warm)
            self.assertEqual(self.context(*T4, '--read-only'), strict)
        self.assertFalse(self.db.exists())

    @unittest.skipUnless(os.name == 'posix', 'Requires POSIX permissions')
    def test_read_only_access_does_not_grant_ordinary_cache_access(self):
        self.enable()
        data = self.context(*T4)
        cli = self.root.parent / 'installation' / 'mingspec'
        shutil.copytree(p1.CLI.parent, cli.parent)
        for path in (self.root.parent, self.root, self.root / '.cache', self.db.parent):
            path.chmod(0o755)
        self.config.chmod(0o644)
        self.db.chmod(0o444)
        identity = dict(user=65534, group=65534, extra_groups=()) if os.geteuid() == 0 else {}
        options = dict(identity, cwd=self.root, cli=cli)
        error = self.assert_unchanged_error(1, *T4, **options)
        self.assertEqual(error['code'], 'INDEX_ERROR')
        self.assertIn('不可写', error['message'])
        self.assertEqual(self.context(*T4, '--read-only', **options), data)


@unittest.skipUnless(os.name == 'posix', 'Process interleaving uses POSIX pipes and directory locks')
class ConcurrencyTests(ContextProject):
    def setUp(self):
        super().setUp()
        self.warm = self.enable()
        self.task = self.context(*T4)

    def pause(self, hook, *args, search=False, selector=T4, cli=p1.CLI):
        import select
        command = self.command(*selector, *args, '--json', cli=cli)
        if search:
            command = [sys.executable, '-B', str(p1.CLI), 'index', 'search',
                       '--root', str(self.root), *args, '--json']
        env = self.instrument(hook, observer=False)
        if cli != p1.CLI:
            # sitecustomize must import the paused client's own modules.
            env['PYTHONPATH'] = os.pathsep.join([env['PYTHONPATH'].split(os.pathsep)[0], str(cli.parent)])
        process = subprocess.Popen(command, env=env,
                                   stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                   encoding='utf-8')

        def stop():
            if process.poll() is None:
                process.kill()
                process.communicate()
        self.addCleanup(stop)
        self.assertTrue(select.select([process.stderr], [], [], 10)[0])
        self.assertEqual(process.stderr.readline(), 'paused\n')
        return process

    def finish(self, process, code=0):
        out, err = process.communicate('\n', timeout=15)
        self.assertEqual((process.returncode, err), (code, ''), (out, err))
        return json.loads(out)

    def reject(self, process):
        data = self.finish(process, code=3)
        self.assertEqual(set(data), {'error'})
        self.assertEqual(data['error']['code'], 'SNAPSHOT_CHANGED')

    def pause_read(self, path, occurrence, *args):
        return self.pause(f'''
from pathlib import Path
read = Path.read_bytes
calls = 0
def pause(path):
    global calls
    raw = read(path)
    if path == Path({str(self.root / path)!r}):
        calls += 1
        if calls == {occurrence}:
            print('paused', file=sys.stderr, flush=True)
            sys.stdin.readline()
    return raw
Path.read_bytes = pause
''', *args)

    def test_shared_structure_mixed_within_initial_scan_or_recheck_never_commits(self):
        legacy = p1.HEADER.replace('format:', 'legacy_spec: ../first/spec.md\nformat:')
        self.write(PATCH + '-legacy/tasks.md', legacy + p1.TASK.replace(
            'spec.md#rule-missing', '../first/spec.md#rule-work'))
        for occurrence in (1, 3):  # The two owners read the same file on each pass.
            for mode in ((), ('--read-only',)):
                with self.subTest(occurrence=occurrence, mode=mode):
                    before = self.db.read_bytes()
                    child = self.pause_read(SPEC, occurrence, *mode)
                    self.write(SPEC, DOCUMENT.replace('revision: R2', 'revision: R3'))
                    self.reject(child)
                    self.assertEqual(self.db.read_bytes(), before)
                    self.write(SPEC, DOCUMENT)
        self.assertEqual(self.context(*T4), self.context(*T4, '--read-only'))

    def test_extra_source_mixed_during_initial_read_or_missing_on_recheck(self):
        self.write(TASKS, LISTING + '[第二处](trial.md#trial)\n')
        before = self.db.read_bytes()
        child = self.pause_read(EVIDENCE, 1)
        self.write(EVIDENCE, NOTES.replace('-A', '-B'))
        self.reject(child)
        self.assertEqual(self.db.read_bytes(), before)
        # Pause after the structural write, while the transaction is open.
        hook = '''
import mingspec_index_store as storage
sync = storage.synchronize
def pause(*args):
    sync(*args)
    print('paused', file=sys.stderr, flush=True)
    sys.stdin.readline()
storage.synchronize = pause
'''
        for source, text in ((EVIDENCE, NOTES), (DESIGN, DECISION)):
            for restore in (False, True):
                child = self.pause(hook)
                if restore:
                    self.write(source, text)
                else:
                    (self.root / source).unlink()
                self.reject(child)
                self.assertEqual(self.db.read_bytes(), before)
                self.assertEqual(list(self.db.parent.iterdir()), [self.db])
        data = self.compare(*T4, sources=[TASKS], details=[TASKS])
        self.assertEqual(len(data['evidence']), 2)

    def test_old_cache_reader_or_writer_cannot_overwrite_a_newer_commit(self):
        for stage, revision in (('hit', 'R3'), ('refresh', 'R5')):
            if stage == 'refresh':
                self.write(SPEC, DOCUMENT.replace('revision: R2', 'revision: R4'))
            # Pause the hit before rechecking, the writer after its first scan.
            child = self.pause(f'''
discover = product.Scan.discover
def pause(scan):
    is_recheck = bool(scan.parsed)
    if is_recheck != {stage == 'hit'}:
        return discover(scan)
    product.Scan.discover = discover
    if not is_recheck:
        result = discover(scan)
    print('paused', file=sys.stderr, flush=True)
    sys.stdin.readline()
    return discover(scan) if is_recheck else result
product.Scan.discover = pause
''')
            self.write(SPEC, DOCUMENT.replace('revision: R2', 'revision: ' + revision))
            tasks = self.search('--scope', 'tasks', read_only=False)
            self.assertEqual({i['revision'] for i in tasks['items']}, {revision})
            latest = self.compare(*T4, details=[SPEC])
            self.assertEqual(latest['target']['revision'], revision)
            committed = self.tree()
            self.reject(child)
            self.assertEqual(self.tree(), committed)
            self.assertEqual(self.compare(*T4), latest)
            self.assertEqual(self.search('--scope', 'tasks', read_only=False), tasks)

    def test_interleaved_file_table_refresh_discards_the_first_revision(self):
        previous = os.environ.get('MINGSPEC_FILE_TABLE_V2_ROOT')
        cli = Path(previous).resolve() / 'scripts/mingspec' if previous else p1.CLI
        text = DOCUMENT.replace('文件 | AC | 同步结果', '文件 | 内容 | 判据').replace(
            '03 | 待核对', '保留 | 09')
        self.write(SPEC, text)
        child = self.pause('''
discover = product.Scan.discover
def pause(scan):
    product.Scan.discover = discover
    result = discover(scan)
    print("paused", file=sys.stderr, flush=True)
    sys.stdin.readline()
    return result
product.Scan.discover = pause
''', selector=AC, cli=cli)
        self.write(SPEC, text.replace('保留 | 09', '保留 | 03'))
        latest = self.compare(*AC, sources=[SPEC], details=[SPEC])
        self.assertEqual([f['line'] for f in latest['impact']['files']], [15])
        committed = self.tree()
        self.reject(child)
        self.assertEqual(self.tree(), committed)
        self.assertEqual(self.compare(*AC), latest)

    def test_context_waits_for_a_search_transaction_then_shares_its_committed_source(self):
        self.write(SPEC, DOCUMENT.replace('revision: R2', 'revision: R3'))
        searcher = self.pause('''
import mingspec_index_store as storage
sync = storage.synchronize
def pause(*args):
    sync(*args)
    print('paused', file=sys.stderr, flush=True)
    sys.stdin.readline()
storage.synchronize = pause
''', '--scope', 'tasks', search=True)
        # A pending rollback journal belongs to the search writer. Observe
        # actual contention before releasing it, without relying on a sleep.
        waiter = self.pause('''
import fcntl
lock = fcntl.flock
def pause(*args):
    try:
        return lock(*args)
    except BlockingIOError:
        fcntl.flock = lock
        print('paused', file=sys.stderr, flush=True)
        sys.stdin.readline()
        raise
fcntl.flock = pause
def unexpected(*args):
    raise RuntimeError('did not reuse the search writer’s update')
product.parse_source = unexpected
''')
        tasks = self.finish(searcher)
        committed = self.baseline()
        data = self.finish(waiter)
        self.assertEqual(data['target']['revision'], 'R3')
        self.assertEqual(self.baseline(), committed)
        self.assertEqual(self.compare(*T4), data)
        self.assertEqual(self.search('--scope', 'tasks', read_only=False), tasks)

    def test_directory_wait_and_sqlite_writer_timeouts_have_distinct_causes(self):
        import fcntl
        self.write(SPEC, DOCUMENT + '\n')
        short = 'import mingspec_index_store as storage\nstorage.DIRECTORY_TIMEOUT = storage.TIMEOUT = 0.1\n'
        for folder in (self.root, self.db.parent):
            fd = os.open(folder, os.O_DIRECTORY | os.O_RDONLY)
            try:
                fcntl.flock(fd, fcntl.LOCK_EX)
                error = self.assert_unchanged_error(1, *T4, hook=short)
                self.assertEqual((error['code'], error['path']), ('INDEX_ERROR', str(folder)))
                self.assertIn('超时', error['message'])
            finally:
                os.close(fd)
        # Opening and closing another descriptor for this DB in the lock
        # holder can release POSIX record locks. Compare only outside the hold.
        before = self.tree()
        with closing(sqlite3.connect(self.db)) as writer:
            writer.execute('BEGIN IMMEDIATE')
            error = self.context(*T4, code=1, hook=short)
            self.assertEqual((error['code'], error['path']), ('INDEX_ERROR', str(self.db)))
            self.assertIn('locked', error['message'])
            self.assertEqual(self.search(read_only=False), self.warm)
        self.assertEqual(self.tree(), before)
        refreshed = self.compare(*T4, sources=[SPEC], details=[SPEC])
        self.assertNotEqual(refreshed['snapshot_id'], self.task['snapshot_id'])
        with closing(sqlite3.connect(self.db)) as writer:
            writer.execute('BEGIN IMMEDIATE')
            self.assertEqual(self.compare(*T4), refreshed)
