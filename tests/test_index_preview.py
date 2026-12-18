"""Generate and reopen an offline preview through the installed command."""

import base64
import hashlib
import json
import os
import re
import shlex
import shutil
import subprocess
import sys

if __package__:
    from .test_index_context import DOCUMENT, OTHER, SOURCE, TASKS
    from .test_index_impact import SPEC as IMPACT_SPEC
    from .test_index_search import BOOK, EXPERIENCE, PITFALLS, PATCH, HEADER
    from .test_index_search import CLI, CONFIG, CURRENT, DATABASE, MAIN, IndexProject
    from .test_tasks import snapshot, task
else:
    from test_index_context import DOCUMENT, OTHER, SOURCE, TASKS
    from test_index_impact import SPEC as IMPACT_SPEC
    from test_index_search import BOOK, EXPERIENCE, PITFALLS, PATCH, HEADER
    from test_index_search import CLI, CONFIG, CURRENT, DATABASE, MAIN, IndexProject
    from test_tasks import snapshot, task


OUTPUT = 'ming-index.html'


def partial_file_spec():
    """Nine associations for AC-05, three uncertain rows and two unrelated rows."""
    cells = ['01、05', 'AC-01 至 05、08', '01 至 05', '01 至 07', '01 至 08',
             'AC-05', '05 至 08', '01 至 07', '全部', '全部', '01、08', '全部',
             '01、02、07', '03 至 08']
    table = ('| 文件 | 操作及保持项 | 验收 | 状态 |\n| --- | --- | --- | --- |\n' +
             ''.join(f'| src/{n}.py | 保留 | {v} | 已登记 |\n' for n, v in enumerate(cells, 26)))
    text = IMPACT_SPEC.partition('| 文件 |')[0]
    return (text + '\n' * (23 - text.count('\n')) + table +
            '\n## 3. Behavior and Acceptance\n\n### Acceptance\n\n| ID | 条件 |\n| --- | --- |\n' +
            ''.join(f'| AC-{n:02} | 验证 {n} |\n' for n in range(1, 9)))


class PreviewProject(IndexProject):
    def preview(self, *options, code=0, cli=CLI, **kwargs):
        result = subprocess.run(
            [sys.executable, '-B', str(cli), 'index', 'preview', '--root', str(self.root), *options],
            cwd=self.root.parent, capture_output=True, encoding='utf-8', **kwargs)
        self.assertEqual(result.returncode, code, (result.stderr, result.stdout[:400]))
        return result

    def page(self, name=OUTPUT):
        text = (self.root / name).read_text(encoding='utf-8')
        match = re.search(r'<script type="application/json" id="snapshot">(.*?)</script>', text, re.S)
        self.assertIsNotNone(match)
        return json.loads(match[1])


class PreviewTests(PreviewProject):
    def test_alternate_file_rows_and_gaps_match_the_public_query_after_an_edit(self):
        text = partial_file_spec()
        source = self.write(SOURCE, text)
        self.invoke('--enable-cache')

        def check(expected):
            self.preview()
            page = self.page()
            item = next(r for r in page['ac'] if r['id'] == 'AC-05')
            info = item['info']
            result = subprocess.run(
                [sys.executable, '-B', str(CLI), 'index', 'context', '--root', str(self.root),
                 '--read-only', '--patch', PATCH, '--ac', 'AC-05', '--impact', '--json'],
                check=True, capture_output=True)
            data = json.loads(result.stdout)
            self.assertEqual(info['sid'], data['snapshot_id'])
            self.assertTrue(info['resolved'])
            self.assertFalse(info['complete'])
            self.assertEqual(info['fileTable'], 'needs_review')
            self.assertEqual(item['path'], SOURCE)
            self.assertEqual([r['line'] for r in info['files']], expected)
            self.assertEqual(info['files'], [
                dict(line=r['line'], table_line=24, file=r['file'], ac_cell=r['ac_cell'],
                     association=r['association'], sync='') for r in data['impact']['files']])
            gaps = [('file_table', SOURCE, n) for n in [34, 35, 37]]
            for view in (data, info):
                self.assertEqual([(g['code'], g['path'], g['line']) for g in view['gaps']], gaps)
            return page['snapshot_id'], info['sid']

        expected = list(range(26, 34)) + [39]
        before = check(expected)
        old = (self.root / OUTPUT).read_bytes()
        stats = source.stat()
        self.write(SOURCE, text.replace('AC-01 至 05、08', 'AC-01 至 04、08'))
        os.utime(source, ns=(stats.st_atime_ns, stats.st_mtime_ns))
        self.assertEqual((self.root / OUTPUT).read_bytes(), old)
        expected.remove(27)
        after = check(expected)
        self.assertTrue(all(x != y for x, y in zip(before, after)))
        self.assertEqual(check(expected), after)

    def test_file_query_version_affects_only_pages_with_resolved_acceptance_ids(self):
        self.invoke('--enable-cache')
        previous = self.instrument('product.FILE_TABLE_VERSION = 2\n', observer=False)
        text = partial_file_spec()
        for sample, resolved in [(text.replace('| ID |', '| 编号 |'), False), (text, True)]:
            self.write(SOURCE, sample)
            self.preview(env=previous)
            before = self.page()
            self.preview()
            current = self.page()
            self.assertEqual(bool(current['ac']), resolved)
            self.assertEqual(current['patch'][0]['review_lines'], [])
            self.assertEqual(before['base'], current['base'])
            self.assertEqual(before['snapshot_id'] != current['snapshot_id'], resolved)
            for a, b in zip(before['ac'], current['ac']):
                self.assertNotEqual(a['info']['sid'], b['info']['sid'])

    def test_regenerate_from_another_directory_and_reuse_an_unchanged_snapshot(self):
        self.invoke('--enable-cache')
        result = json.loads(self.preview('--json').stdout)
        self.assertEqual(result['output'], OUTPUT)
        data = self.page()
        self.assertEqual(data['project'], self.root.name)
        self.assertEqual(data['snapshot_id'], result['snapshot_id'])
        self.assertEqual(result['counts'], dict(domain=1, module=1, rule=1, patch=0,
                                                task=0, ac=0, book=0))
        self.assertEqual(data['rule'][0]['path'], MAIN)
        self.assertIn('退款需要审核', data['rule'][0]['body'])
        self.assertFalse((self.root.parent / OUTPUT).exists())
        self.assertEqual(result, json.loads(self.preview('--json').stdout))
        self.write(MAIN, CURRENT.replace('需要审核', '已修改'))
        self.assertIn(OUTPUT, self.preview().stdout)
        updated = self.page()
        self.assertNotEqual(updated['snapshot_id'], result['snapshot_id'])
        self.assertIn('退款已修改', updated['rule'][0]['body'])
        self.assertNotIn('退款需要审核', json.dumps(updated, ensure_ascii=False))
        (self.root / '本地 预览').mkdir()
        path = '本地 预览/任务.html'
        other = json.loads(self.preview('--out', path, '--json').stdout)
        self.assertEqual(other['output'], path)
        self.assertEqual(self.page(path)['snapshot_id'], updated['snapshot_id'])

    def test_uses_only_existing_activation_and_rejects_query_options(self):
        before = snapshot(self.root)
        error = json.loads(self.preview('--json', code=1).stdout)['error']
        self.assertEqual(error['code'], 'INDEX_NOT_ENABLED')
        self.assertIn('index search', error['message'])
        self.assertNotIn('--read-only', error['message'])
        for args in [('--enable-cache',), ('--read-only',), ('--cache-dir', 'cache'),
                     ('--out', 'x.html', '--out', 'y.html'), ('--json', '--json'),
                     ('--root', '.'), ('--ou', 'x.html'), ('--scope', 'current')]:
            with self.subTest(args=args):
                self.preview(*args, code=2)
        self.assertEqual(snapshot(self.root), before)

    def test_only_replaces_unchanged_previews_in_existing_project_directories(self):
        self.invoke('--enable-cache', '--cache-dir', 'my-db')
        self.preview()
        for name in ('/output.html', '../outside.html', 'C:/doc.html', r'..\out.html',
                     'nested/../other.html', 'skills.md', 'bad.html/', 'a.html/.', ''):
            with self.subTest(name=name):
                self.preview('--out', name, code=2)
        edited = (self.root / OUTPUT).read_bytes().replace(b'Ming Index', b'Edited')
        (self.root / OUTPUT).write_bytes(edited)
        self.write('custom.html', '<html>个人资料</html>')
        self.write('.git/keep', 'private')
        (self.root / 'dir.html').mkdir()
        (self.root / 'linked').symlink_to(self.root.parent, target_is_directory=True)
        (self.root / 'link.html').symlink_to(self.root / OUTPUT)
        (self.root / 'dangling.html').symlink_to(self.root / 'absent')
        self.preview('--out', 'second.html')
        os.link(self.root / 'second.html', self.root / 'hard.html')
        before = snapshot(self.root.parent)
        for name in (OUTPUT, 'missing/f.html', 'dir.html', 'custom.html', 'linked/away.html',
                     'link.html', 'dangling.html', 'hard.html', '.git/page.html', 'my-db/page.html'):
            with self.subTest(name=name):
                result = self.preview('--out', name, '--json', code=1)
                self.assertEqual(json.loads(result.stdout)['error']['code'], 'INDEX_ERROR')
                self.assertEqual(snapshot(self.root.parent), before)

    def test_bad_configuration_keeps_the_previous_page(self):
        self.invoke('--enable-cache')
        self.preview()
        self.write(CONFIG, '{}')
        before = snapshot(self.root)
        self.assertEqual(json.loads(self.preview('--json', code=1).stdout)['error']['code'],
                         'INDEX_ERROR')
        self.assertEqual(snapshot(self.root), before)

    def test_follows_registered_books_and_distinguishes_missing_task_lists(self):
        self.write(SOURCE, DOCUMENT)
        self.write(BOOK, '# Guide\n[Read](PITFALLS.md)\n')
        self.write(PITFALLS, EXPERIENCE)
        self.write('mingspec/runbook/unlisted.md', '# Hidden\n## Unlisted\n')
        self.invoke('--enable-cache')
        self.preview()
        data = self.page()
        self.assertEqual([x['line'] for x in data['book']], [3, 13])
        self.assertNotIn('解释器路径', json.dumps(data, ensure_ascii=False))
        self.assertEqual(data['patch'][0]['patch'], PATCH)
        self.assertIsNone(data['patch'][0]['task_count'])
        self.assertEqual(data['module'][0]['spec'], MAIN)
        self.assertEqual(data['task'], [])
        db = self.root / DATABASE
        initial = db.stat().st_mtime_ns, db.read_bytes()
        self.preview()
        self.assertEqual((db.stat().st_mtime_ns, db.read_bytes()), initial)
        self.write(PITFALLS, '# Lessons\n## New Entry\n')
        self.preview()
        self.assertNotEqual(data['snapshot_id'], self.page()['snapshot_id'])
        self.assertEqual([v['title'] for v in self.page()['book']], ['New Entry'])
        self.write(TASKS, HEADER + task())
        self.preview()
        self.assertEqual(self.page()['patch'][0]['task_count'], 1)
        (self.root / TASKS).unlink()
        self.preview()
        self.assertIsNone(self.page()['patch'][0]['task_count'])
        self.assertEqual(self.page()['task'], [])
        before = (self.root / OUTPUT).read_bytes()
        (self.root / PITFALLS).unlink()
        result = self.preview('--json', code=4)
        self.assertEqual(json.loads(result.stdout)['error']['code'], 'SOURCE_UNAVAILABLE')
        self.assertEqual((self.root / OUTPUT).read_bytes(), before)

    def observe_files(self, code):
        # Exercise the actual CLI process. Change a fixture on the specified
        # filesystem event, without replacing any Ming Index implementation.
        hook = self.root.parent / 'sitecustomize.py'
        hook.write_text('import os, sys\nfrom pathlib import Path\n'
                        f'root = Path({str(self.root)!r})\n' + code + '\nsys.addaudithook(observe)\n',
                        encoding='utf-8')
        return dict(os.environ, PYTHONPATH=str(hook.parent))

    def change_during_check(self, name):
        return self.observe_files(f'''
reads = 0
target = root / {name!r}
def observe(event, args):
    global reads
    if event == 'open' and args[:2] == (str(target), 'r'):
        reads += 1
        if reads == 2:
            with target.open('a', encoding='utf-8') as stream:
                stream.write('\\nEdited during preview\\n')
''')

    def test_bad_source_source_drift_and_failed_replace_preserve_previous_page(self):
        self.invoke('--enable-cache')
        self.preview()
        before = (self.root / OUTPUT).read_bytes()
        self.write(SOURCE, DOCUMENT)
        self.write(TASKS, HEADER + task() + task())
        error = json.loads(self.preview('--json', code=4).stdout)['error']
        self.assertEqual(error['path'], TASKS)
        self.assertEqual((self.root / OUTPUT).read_bytes(), before)
        self.write(TASKS, HEADER + task())
        result = self.preview('--json', env=self.change_during_check(MAIN), code=3)
        self.assertEqual(json.loads(result.stdout)['error']['code'], 'SNAPSHOT_CHANGED')
        self.assertIn('Edited during preview', (self.root / MAIN).read_text(encoding='utf-8'))
        self.assertEqual((self.root / OUTPUT).read_bytes(), before)
        env = self.observe_files('''
def observe(event, args):
    if event == 'os.rename' and args[1] == str(root / 'ming-index.html'):
        raise OSError('publication failed')
''')
        names = set(self.root.iterdir())
        self.assertIn('publication failed', self.preview('--json', env=env, code=1).stdout)
        self.assertEqual((self.root / OUTPUT).read_bytes(), before)
        self.assertEqual(set(self.root.iterdir()), names)

    def test_concurrent_first_publish_keeps_the_winner_without_exposing_temporary_paths(self):
        self.invoke('--enable-cache')
        original = set(self.root.iterdir())
        env = self.observe_files('''
def observe(event, args):
    if event == 'os.link' and args[1] == str(root / 'ming-index.html'):
        (root / 'ming-index.html').write_text('created first', encoding='utf-8')
''')
        error = json.loads(self.preview('--json', env=env, code=1).stdout)['error']
        self.assertEqual(error['code'], 'INDEX_ERROR')
        self.assertNotIn(str(self.root), error['message'])
        self.assertIn('占用', error['message'])
        self.assertEqual(error['path'], OUTPUT)
        self.assertEqual((self.root / OUTPUT).read_bytes(), b'created first')
        self.assertEqual(set(self.root.iterdir()), original | {self.root / OUTPUT})

    def test_impact_uses_scoped_task_identity_and_matches_the_public_context(self):
        self.write(SOURCE, IMPACT_SPEC)
        self.write(OTHER + '/spec.md', DOCUMENT)
        self.write(OTHER + '/tasks.md', HEADER + task())
        pair = ['spec.md#rule-check', 'spec.md#rule-check']
        primary = task(acs=['spec.md#AC-01'], rules=['../../spec.md#audit-v1'], questions=[pair])
        dependent = task('T2', blockers=['T1'], rules=['spec.md#rule-check'], acs=[])
        self.write(TASKS, HEADER + primary + dependent + '\n讨论 AC-01。\n')
        self.invoke('--enable-cache')
        self.preview()
        data = self.page()
        self.assertEqual(len(data['ac']), 7)
        ac = next(x for x in data['ac'] if x['id'] == 'AC-01')
        info = ac['info']
        query = subprocess.run(
            [sys.executable, '-B', str(CLI), 'index', 'context', '--root', str(self.root),
             '--read-only', '--patch', PATCH, '--ac', 'AC-01', '--impact', '--json'],
            check=True, capture_output=True)
        result = json.loads(query.stdout)
        self.assertEqual(info['sid'], result['snapshot_id'])
        self.assertTrue(info['resolved'])
        self.assertEqual(ac['line'], IMPACT_SPEC.splitlines().index('| AC-01 | A |') + 1)
        self.assertEqual([f['file'] for f in info['files']], ['`one.py`', '`three`'])
        self.assertEqual(info['history'][0]['version'], 'current-v1')
        history = info['history'][0]
        self.assertEqual(history['acs'], ['AC-01'])
        current = history['rules'][0]['current']
        self.assertEqual((current['id'], current['path'], current['line'], current['version']),
                         ('rule-refund-audit', MAIN, 11, 'current-v2'))
        self.assertTrue(history['rules'][0]['version_changed'])
        self.assertEqual(history['rules'][0]['link'], result['closure'][0]['rules'][0]['link'])
        refs = next(t for t in data['task'] if t['patch'] == PATCH and t['id'] == 'T1')['info']['refs']
        self.assertEqual([(r['role'], r['pair']) for r in refs if r['field'] == 'questions'],
                         [('question', pair), ('criterion', pair)])
        tasks = {t['key']: (t['patch'], t['id']) for t in data['task']}
        self.assertEqual(len(tasks), 3)
        self.assertEqual([tasks[d['key']] for d in info['direct']], [(PATCH, 'T1')])
        self.assertEqual([tasks[d['key']] for d in data['rule'][0]['info']['direct']], [(PATCH, 'T1')])
        self.assertEqual([(tasks[d['key']], d['distance']) for d in info['downstream']],
                         [((PATCH, 'T2'), 1)])
        self.assertEqual([tasks[d['key']] for d in info['mentions']], [(PATCH, 'T2')])
        self.assertEqual([(tasks[e['a']], tasks[e['b']]) for e in info['edges']],
                         [((PATCH, 'T1'), (PATCH, 'T2'))])
        self.write(TASKS, HEADER + primary + dependent.replace('["T1"]', '[]'))
        self.preview()
        changed = next(x for x in self.page()['ac'] if x['id'] == 'AC-01')
        self.assertEqual(changed['info']['downstream'], [])
        self.assertEqual(changed['info']['edges'], [])

    def test_same_length_task_edit_with_unchanged_timestamp_reassigns_the_whole_chain(self):
        self.write(SOURCE, DOCUMENT)
        listing = HEADER + task(acs=['spec.md#AC-1']) + task('T2', blockers=['T1'], acs=[])
        file = self.write(TASKS, listing)
        self.invoke('--enable-cache')
        self.preview()
        first = self.page()
        stamp = file.stat()
        self.write(TASKS, listing.replace('AC-1', 'AC-2'))
        os.utime(file, ns=(stamp.st_atime_ns, stamp.st_mtime_ns))
        self.assertEqual(file.stat().st_size, stamp.st_size)
        self.assertEqual(self.page()['snapshot_id'], first['snapshot_id'])
        self.preview()
        second = self.page()
        self.assertNotEqual(first['snapshot_id'], second['snapshot_id'])
        for page, changed in [(first, 'AC-1'), (second, 'AC-2')]:
            for ac in page['ac']:
                for field in ('direct', 'downstream', 'edges'):
                    self.assertEqual(len(ac['info'][field]), int(ac['id'] == changed), field)

    def test_link_parent_segments_keep_their_real_target_in_preview(self):
        self.write(SOURCE, DOCUMENT)
        self.write(OTHER + '/spec.md', DOCUMENT)
        (self.root / OTHER / 'child').mkdir()
        (self.root / PATCH / 'redirect').symlink_to('../other/child', target_is_directory=True)
        self.write(TASKS, HEADER + task() + '\n[对照](redirect/../spec.md#rule-one)\n')
        self.invoke('--enable-cache')
        self.preview()
        evidence = self.page()['task'][0]['info']['evidence'][0]
        self.assertEqual(evidence['status'], 'verified')
        self.assertEqual(evidence['target']['path'], OTHER + '/spec.md')

    def test_one_hop_evidence_and_ambiguous_definitions(self):
        self.write(SOURCE, DOCUMENT)
        name = PATCH + '/evidence.md'
        self.write(TASKS, HEADER + task() + '\n[Check](evidence.md#verified)\n')
        self.invoke('--enable-cache')
        self.preview()
        before = self.page()
        record = before['task'][0]['info']
        self.assertEqual(record['evidence'][0]['status'], 'missing')
        self.assertFalse(record['complete'])
        self.assertIn(name, record['review'])
        db = self.root / DATABASE
        previous = db.stat().st_mtime_ns, db.read_bytes()
        self.write(name, '# Verified\nOnly the reference belongs on the page.\n')
        self.preview()
        after = self.page()
        self.assertNotEqual(after['snapshot_id'], before['snapshot_id'])
        self.assertEqual(after['task'][0]['info']['evidence'][0]['status'], 'verified')
        self.assertNotIn('Only the reference', json.dumps(after))
        self.assertEqual((db.stat().st_mtime_ns, db.read_bytes()), previous)
        old_page = (self.root / OUTPUT).read_bytes()
        self.preview('--json', env=self.change_during_check(name), code=3)
        self.assertEqual((self.root / OUTPUT).read_bytes(), old_page)
        self.write(SOURCE, DOCUMENT.replace('| AC-1 |', '| AC-2 |'))
        self.preview()
        ac = self.page()['ac'][0]
        self.assertFalse(ac['info']['complete'])
        self.assertFalse(ac['info']['resolved'])
        self.assertEqual(ac['info']['lines'], [33, 34])
        self.assertNotIn('direct', ac['info'])
        self.assertEqual(ac['info']['review'], [SOURCE])
        self.assertEqual(ac['info']['gaps'][0]['code'], 'SOURCE_UNAVAILABLE')

    def test_excerpt_retains_version_and_rule_while_omitting_address_and_assigned_value(self):
        self.write(SOURCE, DOCUMENT)
        self.write(TASKS, HEADER + task() + '\n内核 6.6.114.1，版本号 1.2.3.4\n'
                   '密码：不得硬编码。地址 192.0.2.1\n密码：sample-value\npassword=sample-value\n'
                   'password=\nnext-line-value\n')
        self.invoke('--enable-cache')
        self.preview()
        body = self.page()['task'][0]['body']
        self.assertIn('内核 6.6.114.1，版本号 1.2.3.4', body)
        self.assertIn('密码：不得硬编码', body)
        self.assertNotIn('192.0.2.1', body)
        self.assertNotIn('sample-value', body)
        self.assertNotIn('next-line-value', body)

    def test_offline_document_treats_source_as_data_and_limits_excerpts(self):
        payload = '</script><script>window.injected=1</script> @@DATA@@ & "x"'
        self.write(SOURCE, DOCUMENT.replace('# Work', '# ' + payload))
        self.write(TASKS, HEADER + task() + '\n' + payload + '\npassword=sample-omitted\n'
                   + '长' * 2400 + '不应整段打包')
        self.invoke('--enable-cache')
        self.preview()
        page = (self.root / OUTPUT).read_text(encoding='utf-8')
        scripts = re.findall(r'<script>(.*?)</script>', page, re.S)
        self.assertEqual(len(scripts), 1)
        digest = base64.b64encode(hashlib.sha256(scripts[0].encode()).digest()).decode()
        self.assertIn("script-src 'sha256-" + digest + "'", page)
        self.assertIn("default-src 'none'", page)
        self.assertIn("connect-src 'none'", page)
        self.assertNotRegex(page, r'<(script|link|img)\b[^>]*\b(?:src|href)\s*=')
        self.assertNotIn('<script>window.injected', page)
        self.assertNotIn('sample-omitted', page)
        self.assertNotIn('不应整段打包', page)
        self.assertNotIn(str(self.root), page)
        self.assertIn(payload, self.page()['task'][0]['body'])
        self.assertIn('@@DATA@@', self.page()['patch'][0]['title'])

    def test_empty_map_and_incomplete_acceptance_table_expose_review_positions(self):
        self.invoke('--enable-cache')
        self.write(SOURCE, DOCUMENT.replace('| AC-1 | 验收 | 查看历史 |', '| AC-1 | 条件缺列 |'))
        self.preview()
        data = self.page()
        self.assertEqual(data['patch'][0]['review_lines'],
                         [DOCUMENT.splitlines().index('| AC-1 | 验收 | 查看历史 |') + 1])
        self.assertEqual([row['id'] for row in data['ac']], ['AC-2'])
        self.assertEqual(data['module'][0]['spec_line'], CURRENT.splitlines().index('# Returns') + 1)
        self.write('mingspec/specs/README.md', '# Empty\n')
        result = json.loads(self.preview('--json').stdout)
        self.assertTrue(all(count == 0 for count in result['counts'].values()))
        self.assertEqual(self.page()['patch'], [])

    def test_relocated_preview_is_self_contained_and_optional_for_existing_commands(self):
        scripts = self.root.parent / '搬迁 product' / 'scripts'
        shutil.copytree(CLI.parent, scripts)
        cli = scripts / 'mingspec'
        self.write('preview/layout.html', 'not an installed asset')
        self.invoke('--enable-cache')
        self.preview(cli=cli)
        self.assertEqual(self.page()['project'], self.root.name)
        env = self.observe_files('''
def observe(event, args):
    if event == 'import' and args[0] == 'sqlite3':
        raise ImportError('sqlite3 unavailable')
''')
        result = self.preview('--json', cli=cli, env=env, code=1)
        self.assertEqual(json.loads(result.stdout)['error']['code'], 'INDEX_ERROR')
        old = (self.root / OUTPUT).read_bytes()
        for name in ('preview/app.js', 'preview/theme.css', 'preview/layout.html',
                     'mingspec_index_preview.py'):
            with self.subTest(name=name):
                path = scripts / name
                path.rename(path.with_suffix('.hold'))
                result = self.preview('--json', cli=cli, code=1)
                self.assertEqual(json.loads(result.stdout)['error']['code'], 'INDEX_ERROR')
                self.assertEqual((self.root / OUTPUT).read_bytes(), old)
                self.assertEqual(self.search(cli=cli)['total'], 3)
                self.assertEqual(subprocess.run(
                    [sys.executable, '-B', str(cli), 'index', 'context', '--root', str(self.root),
                     '--spec', MAIN, '--rule', 'rule-refund-audit', '--read-only'],
                    capture_output=True).returncode, 0)
                path.with_suffix('.hold').rename(path)

    def test_preview_requires_its_own_modules_even_for_empty_maps_and_with_another_installation(self):
        scripts = self.root / 'tools/mingspec/scripts'
        shutil.copytree(CLI.parent, scripts)
        cli = scripts / 'mingspec'
        self.invoke('--enable-cache')
        other = dict(os.environ, PYTHONPATH=str(CLI.parent))
        self.preview(cli=cli, env=other)
        self.assertIn('tools/mingspec/scripts/mingspec', self.page()['regenerate'])
        original = (self.root / OUTPUT).read_bytes()
        self.write(MAIN, CURRENT.replace('需要审核', '已变更'))
        for name in ('mingspec_index', 'mingspec_index_preview', 'mingspec_index_impact',
                     'mingspec_index_context', 'mingspec_index_store', 'mingspec_index_markdown',
                     'mingspec_tasks'):
            with self.subTest(module=name):
                path = scripts / (name + '.py')
                backup = path.rename(path.with_suffix('.hold'))
                try:
                    error = json.loads(self.preview('--json', cli=cli, env=other, code=1).stdout)['error']
                    self.assertEqual(error['code'], 'INDEX_ERROR')
                    self.assertIn(name, error['message'])
                    self.assertEqual((self.root / OUTPUT).read_bytes(), original)
                finally:
                    backup.rename(path)
        self.write('mingspec/specs/README.md', '# Empty\n')
        (scripts / 'mingspec_index_impact.py').unlink()
        self.assertEqual(self.search(cli=cli)['total'], 0)
        for env in (dict(os.environ, PYTHONPATH=''), other):
            with self.subTest(pythonpath=env['PYTHONPATH']):
                result = self.preview('--json', cli=cli, env=env, code=1)
                self.assertEqual(json.loads(result.stdout)['error']['code'], 'INDEX_ERROR')
                self.assertEqual((self.root / OUTPUT).read_bytes(), original)

    def test_empty_or_foreign_preview_assets_cannot_replace_the_previous_page(self):
        scripts = self.root.parent / '搬迁 product' / 'scripts'
        shutil.copytree(CLI.parent, scripts)
        cli = scripts / 'mingspec'
        self.invoke('--enable-cache')
        self.preview(cli=cli)
        original = (self.root / OUTPUT).read_bytes()
        self.write(MAIN, CURRENT.replace('需要审核', '已变更'))
        for name in ('app.js', 'theme.css', 'layout.html'):
            path = scripts / 'preview' / name
            contents = path.read_bytes()
            for mode in ('blank', 'foreign'):
                with self.subTest(asset=name, mode=mode):
                    path.unlink()
                    try:
                        if mode == 'blank':
                            path.write_bytes(b'   \n')
                        else:
                            path.symlink_to(CLI.parent / 'preview' / name)
                        error = json.loads(self.preview('--json', cli=cli, code=1).stdout)['error']
                        self.assertEqual(error['code'], 'INDEX_ERROR')
                        self.assertEqual((self.root / OUTPUT).read_bytes(), original)
                    finally:
                        path.unlink()
                        path.write_bytes(contents)

    def test_first_runbook_registration_during_generation_invalidates_the_page(self):
        self.write(SOURCE, DOCUMENT)
        self.write(TASKS, HEADER + task() + '\n[Read](proof.md)\n')
        self.write(PATCH + '/proof.md', '# Proof\n')
        self.invoke('--enable-cache')
        self.preview()
        previous = (self.root / OUTPUT).read_bytes()
        env = self.observe_files('''
def observe(event, args):
    if event == 'open' and str(args[0]).endswith('/proof.md'):
        book = root / 'mingspec/runbook'
        if not book.exists():
            book.mkdir()
            (book / 'readme.md').write_text('# Guide', encoding='utf-8')
''')
        self.preview('--json', env=env, code=3)
        self.assertTrue((self.root / BOOK).exists())
        self.assertEqual((self.root / OUTPUT).read_bytes(), previous)

    def test_in_project_regeneration_hint_replays_the_same_destination(self):
        scripts = self.root / 'tools/mingspec/scripts'
        shutil.copytree(CLI.parent, scripts)
        self.invoke('--enable-cache')
        self.preview(cli=scripts / 'mingspec')
        base = 'python3 -B tools/mingspec/scripts/mingspec index preview --root .'
        self.assertEqual(self.page()['regenerate'], base)
        output = "local 'view' & test.html"
        self.preview('--out', output, cli=scripts / 'mingspec')
        command = shlex.split(self.page(output)['regenerate'])
        self.assertEqual(command, base.split() + ['--out', output])
        self.write(MAIN, CURRENT.replace('需要审核', '已更新'))
        subprocess.run([sys.executable, *command[1:]], cwd=self.root, check=True, capture_output=True)
        self.assertIn('已更新', self.page(output)['rule'][0]['body'])
        self.assertNotIn('已更新', self.page()['rule'][0]['body'])

    def test_runbook_and_task_evidence_cannot_publish_different_revisions_of_one_file(self):
        self.write(SOURCE, DOCUMENT)
        self.write(BOOK, '# Guide\n[Read](PITFALLS.md)\n')
        original = '# Guide\n## Stable\n'
        self.write(PITFALLS, original)
        (self.root / PATCH / 'alias.md').symlink_to(self.root / PITFALLS)
        self.write(TASKS, HEADER + task() + '\n[Audit](alias.md#stable)\n')
        self.invoke('--enable-cache')
        self.preview()
        page = self.page()
        self.assertEqual(page['book'][0]['title'], 'Stable')
        self.assertEqual(page['task'][0]['info']['evidence'][0]['status'], 'verified')
        before = (self.root / OUTPUT).read_bytes()
        env = self.observe_files(f'''
target = root / {PITFALLS!r}
reads = 0
def observe(event, args):
    global reads
    if event == 'open' and args[:2] == (str(target), 'r'):
        reads += 1
        # Runbook reads A, evidence reads B, final runbook check sees A again.
        if reads == 3:
            target.write_text('# Guide\\n## Changed\\n', encoding='utf-8')
        elif reads == 5:
            target.write_text({original!r}, encoding='utf-8')
''')
        error = json.loads(self.preview('--json', env=env, code=3).stdout)['error']
        self.assertEqual(error['code'], 'SNAPSHOT_CHANGED')
        self.assertEqual((self.root / OUTPUT).read_bytes(), before)
        self.write(PITFALLS, original)
        self.preview()
        self.assertEqual(self.page()['snapshot_id'], page['snapshot_id'])

    def test_same_byte_runbook_link_cannot_switch_only_for_the_task_evidence(self):
        self.write(SOURCE, DOCUMENT)
        self.write(TASKS, HEADER + task() + '\n[Audit](../../../../../runbook/PITFALLS.md#stable)\n')
        self.write(BOOK, '# Guide\n[Read](PITFALLS.md)\n')
        for name in ('A', 'B'):
            self.write('mingspec/runbook/' + name + '.md', '# Guide\n## Stable\n')
        (self.root / PITFALLS).symlink_to('A.md')
        self.invoke('--enable-cache')
        self.preview()
        before = (self.root / OUTPUT).read_bytes()
        env = self.observe_files(f'''
link = root / {PITFALLS!r}
reads = dict.fromkeys(('A.md', 'B.md'), 0)
def observe(event, args):
    if event != 'open' or args[1] != 'r' or not isinstance(args[0], str):
        return
    p = Path(args[0])
    if p.parent == link.parent and p.name in reads:
        reads[p.name] += 1
        if reads[p.name] == 2:
            link.unlink()
            link.symlink_to('B.md' if p.name == 'A.md' else 'A.md')
''')
        error = json.loads(self.preview('--json', env=env, code=3).stdout)['error']
        self.assertEqual(error['code'], 'SNAPSHOT_CHANGED')
        self.assertEqual((self.root / OUTPUT).read_bytes(), before)

    def test_same_byte_runbook_retarget_is_detected_without_changing_search_semantics(self):
        self.write(BOOK, '# Guide\n[Read](PITFALLS.md)\n')
        for name in ('A', 'B'):
            self.write('mingspec/runbook/' + name + '.md', '# Lessons\n## Advice\n')
        link = self.root / PITFALLS
        link.symlink_to('A.md')
        self.invoke('--enable-cache')
        search = self.search('--scope', 'runbook')
        self.preview()
        old = self.page()
        before = (self.root / OUTPUT).read_bytes()
        env = self.observe_files('''
def observe(event, args):
    if event == 'open' and args[:2] == (str(root / 'mingspec/runbook/A.md'), 'r'):
        link = root / 'mingspec/runbook/PITFALLS.md'
        link.unlink()
        link.symlink_to('B.md')
''')
        result = self.preview('--json', env=env, code=3)
        self.assertEqual(json.loads(result.stdout)['error']['code'], 'SNAPSHOT_CHANGED')
        self.assertEqual(os.readlink(link), 'B.md')
        self.assertEqual((self.root / OUTPUT).read_bytes(), before)
        self.preview()
        self.assertNotEqual(old['snapshot_id'], self.page()['snapshot_id'])
        self.assertEqual(self.page()['book'], old['book'])
        self.assertEqual(self.search('--scope', 'runbook'), search)
