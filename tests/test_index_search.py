"""Exercise index search through the installed CLI against isolated Markdown trees."""

import json
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time
import unittest


CLI = Path(__file__).resolve().parents[1] / 'scripts/mingspec'
MODULE = 'mingspec/specs/shop/returns'
MAIN = MODULE + '/spec.md'
PATCH = MODULE + '/patches/first'
SPEC = '---\nstatus: ready\nrevision: R2\n---\n# Work\n摘要\n'
HEADER = '---\nformat: mingspec-tasks-v1\n---\n# Work Items\n'
TASK = '''## T1 Check Result
- state: completed
- blocked_by: []
- rules: ["spec.md#rule-missing"]
- acs: []
- questions: []

细节。
'''
MAPS = ['mingspec/specs/README.md', 'mingspec/specs/shop/README.md', MODULE + '/readme.md']
CONFIG = '.ming-index.local.json'
DATABASE = '.cache/ming-index/index.sqlite'
OBSERVER = '''import atexit, json, os, sys
import mingspec_index as product

channel = int(os.environ['TEST_EVENTS'])
original = product.parse_source
def record(event):
    os.write(channel, (json.dumps(event) + '\\n').encode())
def count(path, text, role):
    record(path)
    return original(path, text, role)
product.parse_source = count
atexit.register(record, None)
'''
CURRENT = '''---
status: current
version: current-v2
---
# Returns

## Behavior

<a id="rule-refund-audit"></a>
<a id="audit-v1"></a>
### Refund Audit

退款需要审核。
'''


class IndexProject(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / '示例 project'
        self.write('mingspec/specs/README.md',
                   '# Product\n\n| ID | Domain | Responsibility |\n| --- | --- | --- |\n'
                   '| `orders` | [订单](shop/README.md) | 订单管理 |\n')
        self.write('mingspec/specs/shop/README.md', '# Shop\n\n'
                   '| ID | Module | Responsibility |\n| --- | --- | --- |\n'
                   '| `orders.refund` | [售后](returns/readme.md) | 退货处理 |\n')
        self.write(MODULE + '/readme.md', '# Refunds\n\n[当前规格](spec.md)\n')
        self.write(MAIN, CURRENT)

    def write(self, path, text):
        target = self.root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding='utf-8')
        return target

    def invoke(self, *args, code=0, root=None, cli=CLI, **kwargs):
        result = subprocess.run(
            [sys.executable, '-B', str(cli), 'index', 'search', '--root',
             str(self.root if root is None else root), *args],
            capture_output=True, text=True, encoding='utf-8', **kwargs)
        self.assertEqual(result.returncode, code, (result.stderr, result.stdout))
        return result

    def search(self, *args, read_only=True, code=0, **kwargs):
        if read_only:
            args += ('--read-only',)
        result = self.invoke(*args, '--json', code=code, **kwargs)
        self.assertEqual(result.stderr, '')
        data = json.loads(result.stdout)
        if code:
            self.assertEqual(set(data), {'error'})
            self.assertTrue(data['error']['message'])
            return data['error']
        self.assertEqual(set(data), {'snapshot_id', 'fresh', 'items', 'total', 'review_paths'})
        self.assertIs(data['fresh'], True)
        self.assertEqual(data['total'], len(data['items']))
        self.assertTrue(data['snapshot_id'])
        return data

    def instrument(self, hook='', observer=True):
        folder = self.root.parent / 'observation'
        folder.mkdir(exist_ok=True)
        base = OBSERVER if observer else 'import os, sys, sqlite3, mingspec_index as product\n'
        (folder / 'sitecustomize.py').write_text(base + hook, encoding='utf-8')
        return dict(os.environ, PYTHONPATH=os.pathsep.join([str(folder), str(CLI.parent)]))

    def observed(self, paths, *args, read_only=False, hook='', **kwargs):
        if os.name != 'posix':
            self.skipTest('Observation requires inherited POSIX pipe descriptors')
        reader, writer = os.pipe()
        with os.fdopen(reader) as events:
            try:
                env = self.instrument(hook)
                env['TEST_EVENTS'] = str(writer)
                data = self.search(*args, read_only=read_only, env=env, pass_fds=(writer,), **kwargs)
            finally:
                os.close(writer)
            observed = [json.loads(line) for line in events]
        self.assertEqual(observed[-1:], [None], 'parse observer did not finish')
        self.assertCountEqual(observed[:-1], paths)
        return data


class CurrentTests(IndexProject):
    def test_indented_headings_stop_rules_before_uncovered_and_outside_text(self):
        for title, review in [('  ### Old', [MAIN]), ('   ## References', [])]:
            self.write(MAIN, CURRENT + '\n' + title + '\n七天退货期\n')
            with self.subTest(title=title):
                result = self.search('退货期')
                self.assertEqual((result['items'], result['review_paths']), ([], review))
        self.write(MAIN, CURRENT + '\n    ### Code\n七天退货期\n')
        self.assertEqual(self.search('退货期')['total'], 1)

    def test_unpaired_backtick_does_not_pair_with_an_escaped_one(self):
        self.write(MAIN, CURRENT + '\n单个 `\n<a id="audit-v1"></a>\n### Other\n转义 \\`\n')
        self.assertIn('audit-v1', self.search(code=4)['message'])

    def test_directory_in_code_cannot_hide_the_next_rule_or_expose_a_fake_alias(self):
        text = CURRENT + r'''
路径 ``<a id="audit-v1"></a> `临时` C:\out\``
<a id="rule-install"></a>
### Install
再看 ``配置``。
'''
        self.write(MAIN, text)
        data = self.search('--id', 'rule-install')
        self.assertEqual([item['line'] for item in data['items']],
                         [text.splitlines().index('### Install') + 1])
        self.assertEqual(self.search('--id', 'audit-v1')['items'][0]['id'], 'rule-refund-audit')

    def test_each_arg_is_checked_before_another_occurrence_can_replace_it(self):
        for args in [
            ['--cache-dir', ' ', '--cache-dir', 'local'], ['--id', '', '--id', 'orders'],
            ['--root', ' ', '--root', str(self.root)], ['--module', '', '--module', 'refund'],
            ['--scope', 'tasks', '--patch', '/absolute', '--patch', PATCH],
        ]:
            with self.subTest(args=args):
                result = self.invoke('--enable-cache', '--json', *args, code=2)
                self.assertEqual(result.stdout, '')
                self.assertIn('usage:', result.stderr)
                self.assertFalse((self.root / CONFIG).exists())
                self.assertFalse((self.root / 'local').exists())

    def test_multiline_registration_and_history_column(self):
        for row in [
            '- `orders` [订单](shop/README.md)\n  订单管理',
            '- 组\n    - `orders` [订单](shop/README.md)\n      订单管理',
            '- [订单](shop/README.md)（orders） 订单管理',
            '- `orders`\n  [订单](shop/README.md) 订单管理',
            '| ID | Domain | Scope | History |\n| --- | --- | --- | --- |\n'
            '| `orders` | [订单](shop/README.md) | 订单管理 | 历史摘要 |',
        ]:
            self.write(MAPS[0], '# Product\n\n' + row)
            with self.subTest(row=row):
                self.assertEqual([i['id'] for i in self.search('订单管理')['items']], ['orders'])
                self.assertEqual(self.search('历史摘要')['items'], [])

    def test_one_html_anchor_can_repeat_its_id_as_name(self):
        tag = '<a id="audit-v1" name="audit-v1"></a>'
        self.write(MAIN, CURRENT.replace('<a id="audit-v1"></a>', tag))
        self.assertEqual(self.search('--id', 'audit-v1'), self.search('--id', 'rule-refund-audit'))
        self.write(MAIN, CURRENT.replace('<a id="audit-v1"></a>', tag + tag))
        self.assertIn('audit-v1', self.search(code=4)['message'])

    def test_indented_fence_does_not_end_a_top_level_example(self):
        example = '\n```md\n    ```\n<a id="rule-fake"></a>\n### Fake\n'
        self.write(MAIN, CURRENT + example + '   ```\n')
        self.assertEqual(self.search('--id', 'rule-fake')['items'], [])
        self.write(MAIN, CURRENT + example)
        self.assertIn('行', self.search(code=4)['message'])

    def test_anchor_attributes_empty_prefix_and_ambiguous_paragraph(self):
        self.write(MAIN, CURRENT.replace('id="rule-refund-audit"', 'id="rule-"'))
        empty = self.search('--id', 'rule-')
        self.assertEqual((empty['items'], empty['review_paths']), ([], [MAIN]))
        canonical = CURRENT.replace('id="rule-refund-audit"', 'class="old" id="rule-refund-audit"')
        self.write(MAIN, canonical)
        data = self.search('--id', 'audit-v1')
        self.assertEqual([i['id'] for i in data['items']], ['rule-refund-audit'])
        self.write(MAIN, canonical + '<a class="note" name="audit-v1"></a>Paragraph.\n')
        self.assertIn('audit-v1', self.search(code=4)['message'])

    def test_map_accepts_list_separators_without_adding_them_to_the_id(self):
        for row in ('- `orders` - [订单](shop/README.md) - 订单管理',
                    '- [订单](shop/README.md)（`orders`） 订单管理',
                    '1. orders：[订单](shop/README.md) — 订单管理'):
            self.write(MAPS[0], '# Domains\n\n' + row)
            with self.subTest(row=row):
                self.assertEqual(self.search('--domain', 'orders')['total'], 3)
                self.assertEqual(self.search('订单管理')['total'], 1)

    def test_recheck_does_not_parse_sources_twice(self):
        self.assertEqual(self.observed(MAPS + [MAIN], read_only=True), self.search())

    def test_current_query_resolves_alias_to_canonical_rule(self):
        data = self.search('--module', 'orders.refund', '--id', 'audit-v1')
        self.assertEqual(data['review_paths'], [])
        self.assertEqual(data['items'], [{
            'kind': 'rule', 'id': 'rule-refund-audit', 'anchor': 'rule-refund-audit',
            'title': 'Refund Audit', 'line': 11, 'path': MAIN, 'domain_id': 'orders',
            'module_id': 'orders.refund', 'version': 'current-v2',
        }])
        self.assertEqual(self.search('退款需要审核'), data)

    def test_uncovered_content_and_exact_anchor_review(self):
        old = '\n### Refund Window\n七天退货期\n'
        group = CURRENT.replace('<a id="rule-', '### Refund Policy\n\n<a id="rule-').replace(
            '### Refund Audit', '#### Refund Audit')
        api = '\n## Interfaces and Compatibility\n\n<a id="rule-api-limit"></a>\n### API Limit\n每分钟一次。\n'
        ordinary = '\n<a id="interface-and-input"></a>\n## Interfaces and Compatibility\n'
        parent = 'rule-refund-audit'
        for case, spec, queries in [
            ('old sibling', CURRENT + old, [
                (['退货期'], [], True), (['--id', parent], [parent], True)]),
            ('leaf', CURRENT + '\n### Refund Window\n', [(['--id', 'missing-id'], [], True)]),
            ('intro', CURRENT.replace('## Behavior', '## Behavior\n\n七天退货期'), [
                (['退货期'], [], True)]),
            ('group', group, [(['--id', 'audit-v1'], [parent], False)]),
            ('group prose', group.replace('Refund Policy', 'Refund Policy\n七天退货期'), [
                (['退货期'], [], True)]),
            ('scenario', CURRENT + '\n#### Refund Window\n七天退货期\n', [
                (['退货期'], [parent], False)]),
            ('paragraph', CURRENT + '\n<a id="refund-note"></a>\n说明。\n', [
                (['--id', 'refund-note'], [], True)]),
            ('outside rule', CURRENT + api, [
                (['--id', 'rule-api-limit'], [], True), (['--id', 'audit-v1'], [parent], True),
                (['--id', 'missing-id'], [], True)]),
            ('outside anchor', CURRENT + ordinary, [
                (['--id', 'interface-and-input'], [], True), (['--id', 'audit-v1'], [parent], False),
                (['--id', 'missing-id'], [], False), (['退货期'], [], False)]),
            ('combined', CURRENT.replace('## Behavior', '## Behavior and Interfaces'), [
                (['--id', 'audit-v1'], [], True)]),
            ('legacy', CURRENT.replace('rule-refund-audit', 'old-audit'), [
                (['--id', 'audit-v1'], [], True)]),
        ]:
            self.write(MAIN, spec)
            for params, ids, review in queries:
                with self.subTest(case=case, params=params):
                    data = self.search('--module', 'orders.refund', *params)
                    self.assertEqual(data['review_paths'], [MAIN] if review else [])
                    self.assertEqual([i['id'] for i in data['items']], ids)
                    for item in data['items']:
                        self.assertEqual(item['anchor'], parent)
                        self.assertEqual(item['path'], MAIN)
                        self.assertTrue(spec.splitlines()[item['line'] - 1].endswith('Refund Audit'))
        text = self.invoke('--read-only', '--id', 'audit-v1').stdout
        self.assertIn(MAIN, text)
        self.assertIn('回读', text)
        self.assertIn('total: 0', text)

    def test_explicit_id_conflicts_and_rule_prefix(self):
        chapter = '<a id="rules"></a>\n## Behavior'
        self.write(MAIN, CURRENT.replace('## Behavior', chapter))
        self.assertEqual(self.search()['review_paths'], [])
        self.assertEqual(self.search('--id', 'rules')['review_paths'], [MAIN])
        for extra in [
            '<a id="dup"></a>\n### Old\n<a name="dup"></a>\n### Other',
            '<a name="audit-v1"></a>\nIndependent paragraph.',
            '<a id="dup"></a>\nOne\n<a name="dup"></a>\nTwo',
            '<a id="rule-refund-audit"></a>\n### Another',
        ]:
            with self.subTest(extra=extra):
                self.write(MAIN, CURRENT + '\n' + extra)
                error = self.search('--module', 'other', code=4)
                self.assertEqual((error['code'], error['path']), ('SOURCE_UNAVAILABLE', MAIN))
                self.assertIn('行', error['message'])

    def test_parent_registrations_and_nested_lists(self):
        data = self.search('订单管理')
        self.assertEqual(data['items'], [dict(
            kind='domain', domain_id='orders', module_id=None, version=None, id='orders',
            path='mingspec/specs/shop/README.md', line=1, title='订单', anchor='shop')])
        self.assertEqual(self.search('退货处理')['items'], [dict(
            kind='module', domain_id='orders', module_id='orders.refund', version='current-v2',
            id='orders.refund', path=MODULE + '/readme.md', line=1, title='售后', anchor='refunds')])
        for query in ['Shop', 'Refunds', 'returns', '%', '.*', 'refund audit。']:
            self.assertEqual(self.search(query)['total'], 0)
        self.assertEqual(self.search('reFUnd aud')['total'], 1)
        self.assertEqual(self.search('--id', 'AUDIT-V1')['total'], 0)
        self.assertEqual(self.search('--domain', 'orders', '--module', 'other')['total'], 0)
        self.write('mingspec/specs/README.md', '''# Project

    - `wrong` [示例](missing/README.md) 示例
- 外层
    - `orders` [订单](./shop/README.md#shop) — 订单管理
''')
        self.write('mingspec/specs/shop/README.md', '''# Shop

1. 模块
\t- orders.refund [售后](returns/readme.md) 退货处理
''')
        self.assertEqual(self.search('订单管理')['items'], data['items'])
        self.assertEqual(self.search('--domain', 'orders')['total'], 3)
        self.write('mingspec/specs/README.md', '# Product\n')
        self.assertEqual(self.search()['items'], [])

    def test_case_insensitive_lookup_does_not_duplicate_a_home(self):
        # On a Windows volume mounted in WSL both spellings resolve, while
        # the directory lists only the spelling used when creating the file.
        hook = '''
from pathlib import Path
original = Path.lstat
def lookup(path):
    try:
        return original(path)
    except FileNotFoundError:
        if path.name not in ('README.md', 'readme.md'):
            raise
        return original(path.with_name('readme.md' if path.name == 'README.md' else 'README.md'))
Path.lstat = lookup
'''
        env = self.instrument(hook, False)
        self.assertEqual(self.search(env=env)['total'], 3)
        self.write('mingspec/runbook/readme.md', '# Runbook\n')
        self.assertEqual(self.search('--scope', 'runbook', env=env)['total'], 0)

    def test_invalid_or_ambiguous_map_never_returns_partial_results(self):
        home = 'mingspec/specs/README.md'
        item = '| `orders` | [订单](shop/README.md) | 订单管理 |\n'
        for line in ['- [订单](shop/README.md) 订单管理', item + item,
                     item + item.replace('orders', 'payments'), item.replace('订单管理', ''),
                     item.replace('[订单]', '[]'), item.replace('shop/', 'ghost/'),
                     item.replace('orders', ''), item.replace('README.md', 'readme.md')]:
            self.write(home, '# Product\n\n' + line)
            with self.subTest(line=line):
                self.assertEqual(self.search('--id', 'none', code=4)['code'], 'SOURCE_UNAVAILABLE')
        self.write(home, '# Product\n' + item)
        alias = self.root / 'mingspec/specs/readme.md'
        if not alias.exists():  # Only possible on a case-sensitive volume.
            alias.write_text('# Duplicate', encoding='utf-8')
            self.search(code=4)
            alias.unlink()
        self.write('mingspec/specs/shop/README.md', 'No primary heading')
        self.search(code=4)

    def test_registration_and_main_spec_are_a_pair(self):
        page = MODULE + '/readme.md'
        link = '[现行](./spec.md#behavior)'
        ignored = '''# Service
[邻居](../other/spec.md)
[候选](patches/work/spec.md)
`[link](spec.md)`
## Historical Sources
### Archive
[历史](spec.md)
'''
        self.write(page, ignored)
        self.search(code=4)
        (self.root / MAIN).unlink()
        self.assertIsNone(self.search('--id', 'orders.refund')['items'][0]['version'])
        self.write(page, ignored + '## Current\n' + link)
        self.search(code=4)
        for bad in [
            '', CURRENT.replace('---\n#', '#'), CURRENT.replace('status: current', 'status: draft'),
            CURRENT.replace('version: current-v2', ''), CURRENT.replace('current-v2', ' '),
            CURRENT.replace('current-v2', 'current-v2\nversion: second'),
            CURRENT.replace('status: current', 'status: current\nstatus: current'),
            CURRENT.replace('# Returns', 'No H1'),
        ]:
            self.write(MAIN, bad)
            with self.subTest(bad=bad[:60]):
                self.assertEqual(self.search(code=4)['path'], MAIN)
        self.write(MAIN, CURRENT)
        self.assertEqual(self.search()['total'], 3)
        target = self.write(MODULE + '/patches/work/spec.md', CURRENT)
        for make in (os.symlink, os.link):
            (self.root / MAIN).unlink()
            make(target, self.root / MAIN)
            self.assertEqual(self.search(code=4)['path'], MAIN)

    def test_patches_can_name_a_domain_or_module_without_hiding_a_main_spec(self):
        page = self.root / MAPS[0]
        for name in ('shop', 'returns'):
            text = page.read_text(encoding='utf-8').replace(f'({name}/', '(patches/')
            page.write_text(text, encoding='utf-8')
            folder = page.parent / name
            folder.rename(page.parent / 'patches')
            self.assertEqual(self.search('--id', 'rule-refund-audit')['total'], 1)
            page = page.parent / 'patches' / 'README.md'
        main = page.parent / 'spec.md'
        patch = main.parent / 'patches/work/spec.md'
        patch.parent.mkdir(parents=True)
        main.rename(patch)
        main.symlink_to(patch)
        self.assertEqual(self.search(code=4)['code'], 'SOURCE_UNAVAILABLE')

    def test_linked_main_cannot_double_as_another_modules_patch(self):
        for home, row in [
            (MAPS[0], '| shipping | [物流](shipping/README.md) | 配送 |'),
            (MAPS[1], '| orders.sell | [销售](sales/README.md) | 销售 |'),
        ]:
            with (self.root / home).open('a', encoding='utf-8') as stream:
                stream.write(row + '\n')
        self.write('mingspec/specs/shipping/README.md',
                   '# Shipping\n\n- shipping.send [发货](send/README.md) 配送\n')
        modules = ['mingspec/specs/shop/sales', 'mingspec/specs/shipping/send']
        for folder in modules:
            self.write(folder + '/README.md', '# Module\n')
        gold = self.search('--enable-cache', read_only=False)
        database = self.root / DATABASE
        saved = database.read_bytes()
        # A backup outside Patch directories is a valid hard link.
        os.link(self.root / MAIN, self.root / 'backup.md')
        self.assertEqual(self.search(), gold)
        for folder in modules:
            patch = self.root / folder / 'patches/work'
            patch.mkdir(parents=True)
            for name in ('spec.md', 'change.md'):
                os.link(self.root / MAIN, patch / name)
                for read_only in (False, True):
                    with self.subTest(folder=folder, name=name, read_only=read_only):
                        error = self.search('--module', 'orders.refund', read_only=read_only, code=4)
                        self.assertEqual(error['path'], MAIN)
                        self.assertEqual(database.read_bytes(), saved)
                (patch / name).unlink()
        self.assertEqual(self.search(read_only=False), gold)
        self.assertEqual(database.read_bytes(), saved)

    def test_example_boundaries_preserve_original_lines_and_text(self):
        examples = '''~~~md
<!--
<a id="audit-v1"></a>
## Behavior
~~~

    <!--
    <a id="audit-v1"></a>

`<!--` and `<a id="audit-v1"></a>`
<!--
` and ```
<a name="audit-v1"></a>
-->
``a ` spanning
<a name="audit-v1"></a>
### Code
ends``
'''
        self.write(MAIN, CURRENT + examples + '\n单个`符号\n\n转义\\`字符\n')
        for term in ['单个`', '转义\\`', 'a ` spanning', '### Code']:
            data = self.search(term)
            self.assertEqual(data['review_paths'], [])
            self.assertEqual([i['id'] for i in data['items']], ['rule-refund-audit'])
        for bad in ['~~~\n', '<!--\n', '```\n~~\n', '段落<!--\n```\n']:
            self.write(MAIN, CURRENT + bad)
            self.assertIn('行', self.search(code=4)['message'])
        self.write('mingspec/specs/README.md', '''# Only

```md
- `orders` [订单](shop/README.md) 订单管理
```

`before
- ghost [示例](ghost/README.md) 示例
after`
<!-- [示例](ghost/README.md) -->
''')
        self.assertEqual(self.search()['total'], 0)

    def test_sibling_body_and_cross_module_review(self):
        extra = MODULE.replace('returns', 'delivery')
        domain = 'mingspec/specs/shop/README.md'
        self.write(domain, (self.root / domain).read_text() +
                   '| orders.delivery | [配送](delivery/README.md) | 物流 |\n')
        self.write(extra + '/README.md', '# Delivery\n[正文](spec.md)\n')
        self.write(extra + '/spec.md', CURRENT.replace('audit-v1', 'interface-and-input'))
        self.write(MAIN, CURRENT + '\n<a id="interface-and-input"></a>\n## Interfaces\n')
        data = self.search('--domain', 'orders', '--id', 'interface-and-input')
        self.assertEqual(data['review_paths'], [MAIN])
        other = self.search('--module', 'orders.delivery', '--id', 'interface-and-input')
        self.assertEqual(other['review_paths'], [])
        self.assertEqual(data['items'], other['items'])
        self.assertEqual([i['path'] for i in data['items']], [extra + '/spec.md'])
        self.assertEqual(self.search('interface-and-input')['total'], 0)
        self.assertEqual([i['path'] for i in self.search('--id', 'rule-refund-audit')['items']],
                         [extra + '/spec.md', MAIN])
        for p in (MAIN, extra + '/spec.md'):
            self.write(p, CURRENT + '\n### Legacy')
        self.assertEqual(self.search('not found')['review_paths'], [extra + '/spec.md', MAIN])
        self.assertEqual(self.search('--module', 'orders.refund')['review_paths'], [MAIN])

    def test_invalid_arguments_precede_roots_and_configuration(self):
        invalid = [
            ['query', '--id', 'id'], ['--scope', 'not-real'], ['--patch', PATCH],
            ['--scope', 'tasks', '--patch', '/absolute'], ['--scope', 'tasks', '--patch', r'C:\Work'],
            ['--enable-cache', '--read-only'], ['--cache-dir', 'cache'],
        ] + [['--scope', 'runbook', option, 'example']
             for option in ('--domain', '--module', '--patch', '--id')]
        for space in ('', ' \t'):
            invalid += [[space], ['--scope', 'tasks', '--patch', space],
                        ['--enable-cache', '--cache-dir', space]]
            invalid += [[option, space] for option in ('--scope', '--domain', '--module',
                                                       '--root', '--id', '--snapshot')]
        self.write('.ming-index.local.json', '{')
        for args in invalid:
            with self.subTest(args=args):
                result = self.invoke(*args, '--json', code=2)
                self.assertEqual(result.stdout, '')
                self.assertIn('usage:', result.stderr)
        for args in [[], ['search', '--json']]:
            result = subprocess.run([sys.executable, '-B', str(CLI), 'index', *args],
                                    text=True, capture_output=True)
            self.assertEqual((result.returncode, result.stdout), (2, ''))
            self.assertIn('usage:', result.stderr)

    def test_real_root_snapshot_and_diagnostics(self):
        folder = self.root.parent
        link = folder / 'link'
        link.symlink_to(self.root)
        sid = self.search()['snapshot_id']
        self.assertEqual(self.search('--id', 'absent', '--snapshot', sid,
                                     root=link)['snapshot_id'], sid)
        loop = folder / 'loop'
        loop.symlink_to(loop)
        for bad in (folder / 'missing', loop, self.root / MAIN):
            self.assertEqual(self.search(root=bad, code=1)['code'], 'INDEX_ERROR')
        self.assertFalse((folder / 'missing').exists())
        self.write(MAIN, CURRENT + 'New')
        self.assertEqual(self.search('--snapshot', sid, code=3)['code'], 'SNAPSHOT_CHANGED')
        outside = folder / 'outside.md'
        outside.write_text(CURRENT)
        (self.root / MAIN).unlink()
        (self.root / MAIN).symlink_to(outside)
        error = self.invoke('--read-only', code=4)
        self.assertEqual(error.stdout, '')
        self.assertIn('SOURCE_UNAVAILABLE', error.stderr)
        self.assertIn(MAIN, error.stderr)


class PatchProject(IndexProject):
    def make_patch(self, patch=PATCH, tasks=HEADER + TASK, spec=SPEC):
        if spec is not None:
            self.write(patch + '/spec.md', spec)
        if tasks is not None:
            self.write(patch + '/tasks.md', tasks)


class TaskTests(PatchProject):
    def test_indented_task_examples_and_fence_contents_are_not_tasks(self):
        self.make_patch(tasks=HEADER + TASK + '''
  ## T2 Indented Example
  - state: done
```md
    ```
## T3 Code
```
''')
        self.assertEqual([r['id'] for r in self.search('--scope', 'tasks')['items']], ['T1'])

    def test_task_identity_and_patch_metadata_are_independent(self):
        tasks = HEADER + TASK + TASK.replace('T1 ', 'T10 ') + TASK.replace('T1 ', '1.1 ')
        second = PATCH + '-next'
        self.make_patch(tasks=tasks)
        self.make_patch(second)
        self.make_patch(PATCH + '-empty', tasks=None)
        result = self.search('--scope', 'tasks', '--id', 'T1')
        self.assertEqual(result['review_paths'], [])
        common = dict(domain_id='orders', module_id='orders.refund', patch=PATCH,
                      revision='R2', status='ready', legacy=False)
        task = dict(kind='task', id='T1', title='Check Result', line=5, anchor='t1-check-result',
                    path=PATCH + '/tasks.md', state='completed', **common)
        two = dict(task, path=second + '/tasks.md', patch=second)
        self.assertEqual(result['items'], sorted([task, two], key=lambda x: x['path']))
        self.assertEqual(self.search('--scope', 'tasks', '--patch', './' + PATCH,
                                     '--id', 'T1')['items'], [task])
        self.assertEqual(self.search('--scope', 'tasks', '--id', '1.1')['items'], [
            dict(task, id='1.1', anchor='11-check-result', line=21)])
        self.assertEqual(self.search('--scope', 'tasks', '--id', 'T10')['total'], 1)
        patches = self.search('--scope', 'patches', '--patch', PATCH, '摘要')
        self.assertEqual(patches['review_paths'], [])
        self.assertEqual(patches['items'], [dict(kind='patch', id='first', title='Work',
                         path=PATCH + '/spec.md', line=5, anchor='work', task_count=3, **common)])
        self.assertIsNone(self.search('--scope', 'patches', '--id', 'first-empty')['items'][0]['task_count'])
        self.assertNotEqual(patches['snapshot_id'], result['snapshot_id'])
        self.write(MAIN, '<!--')
        self.assertEqual(self.search('--scope', 'tasks', '--id', 'T1'), result)
        self.assertEqual(self.search('--scope', 'patches', '--patch', PATCH, '摘要'), patches)
        for bad in (PATCH + '-none', MODULE, PATCH + '/spec.md', '../first'):
            self.assertEqual(self.search('--scope', 'tasks', '--patch', bad, code=4)['code'],
                             'SOURCE_UNAVAILABLE')

    def test_historical_sources_and_fallback_locations(self):
        legacy = HEADER.replace('format:', 'legacy_spec: proposal.md\nformat:') + TASK
        self.make_patch(spec=None, tasks=legacy)
        self.write(PATCH + '/proposal.md', '旧行为\n## Rule\n')
        self.write(PATCH + '/change.md', '# Not used\n')
        other = PATCH + '2'
        self.write(other + '/change.md', 'Only text')
        expected = dict(kind='patch', id='first', domain_id='orders', module_id='orders.refund',
                        patch=PATCH, path=PATCH + '/proposal.md', title='Rule', line=2, anchor='rule',
                        legacy=True, status=None, revision=None, task_count=1)
        self.assertEqual(self.search('--scope', 'patches')['items'], [
            expected, dict(expected, id='first2', path=other + '/change.md', patch=other,
                           title='change.md', line=1, anchor=None, task_count=None)])
        task = self.search('--scope', 'tasks')['items'][0]
        self.assertEqual((task['legacy'], task['status'], task['revision']), (True, None, None))
        self.write(PATCH + '/tasks.md', legacy.replace('proposal.md', 'change.md'))
        self.assertEqual(self.search('--scope', 'patches', '--id', 'first')['items'][0]['title'],
                         'Not used')

    def test_search_masks_code_before_comments_and_checks_only_one_document(self):
        self.make_patch(tasks=HEADER + TASK.replace('blocked_by: []', 'blocked_by: ["T1"]') + '''
`<!--`
    <!--
    ## T3 Not A Task
    - state: done
~~~md
<!--
## T4 Not A Task
~~~
<!--
## T5 Not A Task
-->
`start
## T6 Not A Task
- state: done
end`
The `T7` checkbox is not a task.
''')
        self.assertEqual(self.search('--scope', 'tasks')['total'], 1)
        self.assertEqual(self.search('--scope', 'patches')['items'][0]['task_count'], 1)
        self.write(PATCH + '/tasks.md', HEADER + TASK + '<!--')
        self.both_sources_fail()

    def both_sources_fail(self):
        for scope in ('patches', 'tasks'):
            error = self.search('--scope', scope, '--module', 'other', code=4)
            self.assertEqual(error['code'], 'SOURCE_UNAVAILABLE')
            self.assertIn(PATCH, error['path'])
            self.assertNotIn('Traceback', error['message'])

    def test_bad_declarations_reject_the_whole_scope(self):
        self.make_patch(PATCH + '2')
        for spec in [SPEC.replace('ready', 'completed'), SPEC.replace('status: ready', ''),
                     SPEC.replace('R2', 'R2\nrevision: R3'), SPEC.replace('# Work', 'no title')]:
            self.make_patch(spec=spec)
            with self.subTest(spec=spec):
                self.both_sources_fail()
        for tasks in [
            HEADER, HEADER + TASK * 2, HEADER + TASK + '## No\n',
            HEADER + TASK + '- [x] done\n', HEADER + TASK + '- state: pending\n',
            HEADER + TASK.replace('completed', 'done'), HEADER + TASK.replace('## T1 Check Result', '## T1  '),
            HEADER + TASK.replace('["spec.md#rule-missing"]', '[]'),
            HEADER + TASK.replace('- questions: []', ''), HEADER + TASK.replace('acs: []', 'acs: [1]'),
            HEADER + TASK.replace('spec.md#rule-missing', 'bad'),
            HEADER.replace('format:', 'legacy_spec: proposal.md\nformat:') + TASK,
            HEADER.replace('format:', 'format: other\nformat:') + TASK,
        ]:
            self.make_patch(tasks=tasks)
            with self.subTest(tasks=tasks):
                self.both_sources_fail()

    def test_illegal_legacy_spec_never_falls_back_to_change(self):
        self.write(PATCH + '/change.md', '# Change\n')
        self.write(PATCH + '/proposal.md', '  ')
        tasks = self.write(PATCH + '/tasks.md', HEADER + TASK)
        self.both_sources_fail()
        (tasks.parent / 'alias.md').symlink_to(tasks)
        os.link(tasks, tasks.parent / 'other.md')
        for name in ['missing.md', 'proposal.md', 'tasks.md', 'alias.md', 'other.md',
                     '/abs.md', 'change.md#id', 'wrong.txt']:
            self.write(PATCH + '/tasks.md',
                       HEADER.replace('format:', f'legacy_spec: {name}\nformat:') + TASK)
            with self.subTest(name=name):
                self.both_sources_fail()
        tasks.unlink()
        self.write(PATCH + '/change.md', '\n')
        self.both_sources_fail()
        (tasks.parent / 'change.md').unlink()
        self.both_sources_fail()


class CacheTests(PatchProject):
    def test_cache_corruption_checks_values_before_query_filtering(self):
        expected = self.cached('--enable-cache')
        database = self.root / DATABASE
        healthy = database.read_bytes()
        for statement in (
                "UPDATE entries SET item=replace(item,'Refund Audit','Stale Title')",
                "UPDATE entries SET searchable=replace(searchable,'审核','复核')",
                "UPDATE entries SET aliases='[]'", "UPDATE entries SET item='{}'",
                "UPDATE entries SET module='other'", "UPDATE entries SET owner='other'",
                'DELETE FROM owners', 'INSERT INTO entries SELECT * FROM entries',
                'DELETE FROM manifests; DELETE FROM sources',
                'DELETE FROM manifests; DELETE FROM sources; DELETE FROM entries',
                'DELETE FROM manifests; DELETE FROM sources; DELETE FROM owners',
                'UPDATE documents SET parsed=NULL', "UPDATE entries SET item=x'00ff'",
                "UPDATE manifests SET snapshot='wrong'", 'PRAGMA journal_mode=WAL'):
            with self.subTest(statement=statement):
                database.write_bytes(healthy)
                db = sqlite3.connect(database)
                try:
                    db.executescript(statement)
                finally:
                    db.close()
                saved = self.tree()
                self.assertEqual(self.cached('审核', code=1)['code'], 'INDEX_ERROR')
                self.assertEqual(self.tree(), saved)
                self.assertEqual(self.search(), expected)

    def test_sqlite_does_not_take_ownership_of_unrelated_sidecars(self):
        self.cached('--enable-cache')
        for suffix in ('-wal', '-shm', '-journal'):
            with self.subTest(suffix=suffix):
                file = self.write(DATABASE + suffix, 'unrelated file')
                self.write(MAIN, CURRENT + suffix)
                before = self.tree()
                self.assertEqual(self.cached(code=1)['code'], 'INDEX_ERROR')
                self.assertEqual(self.tree(), before)
                file.unlink()

    def test_exchanging_two_legacy_links_invalidates_both_scopes(self):
        legacy = HEADER.replace('format:', 'legacy_spec: proposal.md\nformat:') + TASK
        a = self.write(MODULE + '/A.md', SPEC.replace('Work', 'A'))
        b = self.write(MODULE + '/B.md', SPEC.replace('Work', 'B').replace('R2', 'R3'))
        links = []
        for folder, target in [(PATCH, a), (PATCH + '2', b)]:
            self.make_patch(folder, tasks=legacy, spec=None)
            path = self.root / folder / 'proposal.md'
            path.symlink_to(target)
            links.append(path)
        before = {s: self.cached('--enable-cache', '--scope', s)
                  for s in ('patches', 'tasks')}
        for path, target in zip(links, [b, a]):
            path.unlink()
            path.symlink_to(target)
        for scope, old in before.items():
            args = ('--scope', scope)
            self.assertNotEqual(self.search(*args)['snapshot_id'], old['snapshot_id'])
            self.cached(*args, '--snapshot', old['snapshot_id'], code=3)
            after = self.compare([], *args)
            revisions = {i['patch']: i['revision'] for i in after['items']}
            self.assertEqual(revisions, {PATCH: 'R3', PATCH + '2': 'R2'})

    def shared_spec(self, both_legacy):
        other = PATCH + '2'
        target = 'shared.md' if both_legacy else f'{Path(other).name}/spec.md'
        reference = '../' + target
        legacy = HEADER.replace('format:', f'legacy_spec: {reference}\nformat:')
        listing = legacy + TASK.replace('spec.md#', reference + '#')
        self.make_patch(tasks=listing, spec=None)
        self.make_patch(other, tasks=listing if both_legacy else HEADER + TASK, spec=None)
        return self.write(Path(PATCH).parent / target, SPEC + '<a id="rule-missing"></a>\n')

    @unittest.skipUnless(os.name == 'posix', 'Pausing uses POSIX pipes')
    def test_shared_source_change_between_two_reads_rejects_the_whole_scan(self):
        original = self.root
        for scope in ('patches', 'tasks'):
            for both_legacy in (False, True):
                for mode in ('--read-only', '--enable-cache', ''):
                    with self.subTest(scope=scope, both_legacy=both_legacy, mode=mode):
                        self.root = original.with_name(f'{scope}-{both_legacy}-{mode}')
                        shutil.copytree(original, self.root)
                        path = self.shared_spec(both_legacy)
                        args = ('--scope', scope)
                        if not mode:
                            self.assertEqual(self.cached(*args, '--enable-cache'), self.search(*args))
                        child = self.child(*args, *([mode] if mode else []), hook=f'''
from pathlib import Path
read = Path.read_bytes
def pause(path):
    data = read(path)
    if str(path) == {str(path.resolve())!r}:
        Path.read_bytes = read
        print('paused', file=sys.stderr, flush=True)
        sys.stdin.readline()
    return data
Path.read_bytes = pause
''')
                        path.write_bytes(path.read_bytes().replace(b'R2', b'R3'))
                        saved = self.tree()
                        self.assertEqual(self.finish(child, code=3)['error']['code'], 'SNAPSHOT_CHANGED')
                        self.assertEqual(self.tree(), saved)
                        latest = self.search(*args)
                        self.assertEqual([i['revision'] for i in latest['items']], ['R3', 'R3'])
                        self.assertEqual(self.cached(*args, '--enable-cache'), latest)
                        self.assertEqual(self.cached(*args, '--snapshot', latest['snapshot_id']), latest)

    def test_shared_source_change_during_recheck_rolls_back_the_refresh(self):
        path = self.shared_spec(False)
        args = ('--scope', 'tasks')
        self.cached(*args, '--enable-cache')
        listing = self.root / PATCH / 'tasks.md'
        listing.write_bytes(listing.read_bytes() + b'changed')
        before = self.tree()
        # The first recheck read sees R3, but the second sees R2 again.
        hook = f'''
from pathlib import Path
read = Path.read_bytes
count = 0
def flip(path):
    global count
    data = read(path)
    if str(path) == {str(path.resolve())!r}:
        count += 1
        if count == 2:
            path.write_bytes(data.replace(b'R2', b'R3'))
        if count == 3:
            path.write_bytes(data.replace(b'R3', b'R2'))
    return data
Path.read_bytes = flip
'''
        self.assertEqual(self.cached(*args, code=3, env=self.instrument(hook, False))['code'],
                         'SNAPSHOT_CHANGED')
        self.assertEqual(self.tree(), before)
        self.assertEqual(self.cached(*args), self.search(*args))

    def test_version_one_mixed_revisions_are_rebuilt_on_upgrade(self):
        self.shared_spec(False)
        # Model a v1 commit with self-consistent checksums but a stale first
        # owner and a snapshot of the second read. A checksum alone cannot help.
        hook = '''
import mingspec_index_store as store
product.PARSER_VERSION = 1
sync = store.synchronize
def stale(db, scope, snapshot, version, parsed, groups):
    groups[min(groups)][0]['revision'] = 'R1'
    sync(db, scope, snapshot, version, parsed, groups)
store.synchronize = stale
'''
        for scope in ('patches', 'tasks'):
            args = ('--scope', scope)
            old = self.cached(*args, '--enable-cache', env=self.instrument(hook, False))
            self.assertEqual([i['revision'] for i in old['items']], ['R1', 'R2'])
            saved = self.tree()
            self.assertEqual(self.cached(*args, '--snapshot', old['snapshot_id'], code=3)['code'],
                             'SNAPSHOT_CHANGED')
            self.assertEqual(self.tree(), saved)
            latest = self.search(*args)
            self.assertEqual([i['revision'] for i in latest['items']], ['R2', 'R2'])
            self.assertEqual(self.cached(*args), latest)
            self.assertEqual(self.observed([], *args), latest)

    def test_publisher_defers_to_a_valid_configuration_that_appears_first(self):
        # A completed configuration from a different cache directory wins the
        # exclusive link, even if this process didn't request a specific path.
        expected = self.cached('--enable-cache', '--cache-dir', 'existing')
        (self.root / CONFIG).rename(self.root / 'winner')
        hook = '''
link = os.link
def publish_winner(src, dst):
    os.rename(dst.with_name('winner'), dst)
    link(src, dst)
os.link = publish_winner
'''
        self.assertEqual(self.cached('--enable-cache', env=self.instrument(hook, False)), expected)
        self.assertFalse((self.root / '.cache').exists())
        self.assertEqual(self.observed([]), expected)

    def cached(self, *args, **kwargs):
        return self.search(*args, read_only=False, **kwargs)

    def tree(self):
        return {p.relative_to(self.root).as_posix():
                os.readlink(p) if p.is_symlink() else p.read_bytes() if p.is_file() else None
                for p in self.root.rglob('*')}

    def test_activation_reuse_and_read_only_converge(self):
        before = self.tree()
        self.assertEqual(self.cached(code=1)['code'], 'INDEX_NOT_ENABLED')
        strict = self.search()
        self.assertEqual(before, self.tree())
        self.assertEqual(self.observed(MAPS + [MAIN], '--enable-cache'), strict)
        files = self.tree()
        self.assertEqual(files.keys() - before.keys(), {
            CONFIG, '.cache', '.cache/ming-index', DATABASE})
        self.assertTrue(files[DATABASE].startswith(b'SQLite format 3'))
        self.assertEqual(self.observed([], '--enable-cache'), strict)
        self.assertEqual(self.observed([], '审核', cwd=self.root.parent), self.search('审核'))
        self.assertEqual(self.observed([], '--id', 'audit-v1'), self.search('--id', 'audit-v1'))
        self.assertEqual(self.tree(), files)
        source = self.root / MAIN
        stat = source.stat()
        self.write(MAIN, CURRENT.replace('审核', '复核'))
        os.utime(source, ns=(stat.st_atime_ns, stat.st_mtime_ns))
        self.assertEqual(self.cached('--snapshot', strict['snapshot_id'], code=3)['code'],
                         'SNAPSHOT_CHANGED')
        latest = self.search('复核')
        self.assertEqual(latest['total'], 1)
        self.assertNotEqual(strict['snapshot_id'], latest['snapshot_id'])
        self.assertEqual(self.tree()[DATABASE], files[DATABASE])
        self.assertEqual(self.observed([MAIN], '复核'), latest)
        self.assertEqual(self.observed([], '审核')['total'], 0)
        self.assertEqual(self.cached('--snapshot', latest['snapshot_id']), self.search())

    def test_custom_cache_disablement_rebuild_and_version_change(self):
        folder = self.root / '专用 dir/index'
        database = folder / 'index.sqlite'
        config = self.root / CONFIG
        original = self.observed(MAPS + [MAIN], '--enable-cache', '--cache-dir', '专用 dir/index')
        self.assertTrue(database.is_file())
        inode = config.stat().st_ino
        for options in [[], ['--enable-cache'], ['--enable-cache', '--cache-dir', './专用 dir/index']]:
            self.assertEqual(self.observed([], *options, cwd=folder), original)
            self.assertEqual(config.stat().st_ino, inode)
        files = self.tree()
        self.assertEqual(self.cached('--enable-cache', '--cache-dir', 'different', code=1)['code'],
                         'INDEX_ERROR')
        self.assertEqual(self.tree(), files)
        config.unlink()
        self.assertEqual(self.cached(code=1)['code'], 'INDEX_NOT_ENABLED')
        self.assertTrue(database.is_file())
        self.assertEqual(self.observed([], '--enable-cache', '--cache-dir', '专用 dir/index'), original)
        database.unlink()
        self.assertEqual(self.observed(MAPS + [MAIN]), original)
        database.unlink()
        folder.rmdir()
        self.assertEqual(self.observed(MAPS + [MAIN]), original)
        other = self.observed(MAPS + [MAIN], hook='product.PARSER_VERSION += 1\n')
        self.assertNotEqual(other['snapshot_id'], original['snapshot_id'])
        self.assertEqual(other['items'], original['items'])
        self.assertEqual(self.observed(MAPS + [MAIN]), original)

    def test_preflight_rejects_stale_snapshot_and_bad_sources_before_creation(self):
        old = self.search()['snapshot_id']
        self.write(MAIN, CURRENT + 'Changed')
        before = self.tree()
        self.assertEqual(self.cached('--enable-cache', '--snapshot', old, code=3)['code'],
                         'SNAPSHOT_CHANGED')
        self.assertEqual(self.tree(), before)
        self.write(MAIN, '<!--')
        before = self.tree()
        self.assertEqual(self.cached('--enable-cache', code=4)['code'], 'SOURCE_UNAVAILABLE')
        self.assertEqual(self.tree(), before)
        self.write(MAIN, CURRENT)
        self.assertEqual(self.cached('--enable-cache', '--snapshot', old), self.search())

    def compare(self, paths, *args):
        data = self.observed(paths, *args)
        self.assertEqual(data, self.search(*args))
        return data

    def test_scope_baselines_and_dependent_records(self):
        self.make_patch()
        spec, tasks = PATCH + '/spec.md', PATCH + '/tasks.md'
        ps, ts = ('--scope', 'patches'), ('--scope', 'tasks')
        first = self.observed(MAPS + [spec, tasks], '--enable-cache', *ps)
        self.assertEqual(first, self.search(*ps))
        self.assertEqual(self.compare([], *ts)['items'][0]['revision'], 'R2')
        self.cached(*ts, '--snapshot', first['snapshot_id'], code=3)
        self.write(spec, SPEC.replace('ready', 'implemented').replace('R2', 'R3'))
        self.assertEqual(self.compare([spec], *ps)['items'][0]['status'], 'implemented')
        task = self.compare([], *ts)['items'][0]
        self.assertEqual((task['revision'], task['status'], task['state']),
                         ('R3', 'implemented', 'completed'))
        self.write(tasks, HEADER + TASK + TASK.replace('T1', 'T2'))
        self.assertEqual(self.compare([tasks], *ts)['total'], 2)
        self.assertEqual(self.compare([], *ps)['items'][0]['task_count'], 2)
        db = (self.root / DATABASE).read_bytes()
        self.write(tasks, HEADER + TASK + TASK)
        for scope in (ps, ts):
            self.cached(*scope, code=4)
            self.assertEqual((self.root / DATABASE).read_bytes(), db)
        (self.root / tasks).unlink()
        self.assertIsNone(self.compare([], *ps)['items'][0]['task_count'])
        self.assertEqual(self.compare([], *ts)['total'], 0)
        self.write(tasks, HEADER + TASK)
        self.assertEqual(self.compare([tasks], *ts)['total'], 1)
        self.assertEqual(self.compare([], *ps)['items'][0]['task_count'], 1)
        new = PATCH + '-new'
        self.make_patch(new, tasks=None)
        self.assertEqual(self.compare([new + '/spec.md'], *ts)['total'], 1)
        self.assertEqual(self.compare([], *ps)['total'], 2)
        (self.root / new / 'spec.md').unlink()
        (self.root / new).rmdir()
        (self.root / PATCH).rename(self.root / new)
        self.assertEqual(self.compare([new + '/spec.md', new + '/tasks.md'], *ps)['total'], 1)
        self.assertEqual(self.compare([], *ts)['items'][0]['path'], new + '/tasks.md')
        # Another scope can advance a shared map, but cannot advance our baseline.
        self.assertEqual(self.compare([MAIN])['total'], 3)
        self.write(MAPS[1], '# Shop\n')
        self.assertEqual(self.compare([MAPS[1]])['total'], 1)
        self.assertEqual(self.compare([], *ts)['total'], 0)
        self.assertEqual(self.compare([], *ps)['total'], 0)

    def test_legacy_dependency_and_workspace_identity(self):
        legacy = HEADER.replace('format:', 'legacy_spec: proposal.md\nformat:') + TASK
        self.make_patch(tasks=legacy, spec=None)
        path = PATCH + '/proposal.md'
        self.write(path, '# Before')
        args = ('--scope', 'tasks')
        second = self.root.parent / 'second'
        shutil.copytree(self.root, second)
        data = self.cached('--enable-cache', *args)
        self.search(*args, '--snapshot', data['snapshot_id'], root=second, code=3)
        self.write(path, SPEC)
        self.assertEqual(self.compare([path], *args)['items'][0]['revision'], 'R2')
        self.write(PATCH + '/other.md', '# Alternative')
        self.write(PATCH + '/tasks.md', legacy.replace('proposal.md', 'other.md'))
        self.assertIsNone(self.compare([PATCH + '/tasks.md', PATCH + '/other.md'],
                                       *args)['items'][0]['revision'])
        (self.root / PATCH / 'other.md').unlink()
        self.cached(*args, code=4)

    def test_cached_review_paths_are_recomputed_for_each_query(self):
        chapter = '\n<a id="interface-and-input"></a>\n## Interfaces and Compatibility\n'
        self.write(MAIN, CURRENT + chapter)
        warm = self.cached('--enable-cache')
        for key, paths in [('interface-and-input', [MAIN]), ('audit-v1', []),
                           ('missing-id', []), ('interface-and-input', [MAIN])]:
            data = self.compare([], '--module', 'orders.refund', '--id', key)
            self.assertEqual(data['snapshot_id'], warm['snapshot_id'])
            self.assertEqual(data['review_paths'], paths)
        self.assertEqual(self.compare([], '--module', 'other', '--id',
                                      'interface-and-input')['review_paths'], [])
        api = '\n<a id="rule-api-limit"></a>\n### API Limit\n每分钟一次。\n'
        unbound = '\n### Refund Window\n七天退货期\n'
        for old, now, args in [
            (CURRENT + unbound, CURRENT + '\n<a id="rule-refund-window"></a>' + unbound, ['退货期']),
            (CURRENT + chapter + api, CURRENT + api + chapter, ['--id', 'rule-api-limit']),
            (CURRENT.replace('## Behavior', '## Behavior and Interfaces'), CURRENT, ['--id', 'audit-v1']),
        ]:
            self.write(MAIN, old)
            before = self.compare([MAIN], *args)
            self.assertEqual((before['items'], before['review_paths']), ([], [MAIN]))
            self.write(MAIN, now)
            after = self.compare([MAIN], *args)
            self.assertEqual((after['total'], after['review_paths']), (1, []))
            self.write(MAIN, old)
            self.assertEqual(self.compare([MAIN], *args), before)

    def test_unusable_directories_do_not_activate(self):
        outside = self.root.parent / 'outside'
        outside.mkdir()
        (self.root / 'link').symlink_to(outside)
        self.write('scripts/main.py', 'x')
        self.write('nested/sub/item', 'x')
        self.write('orphan/index.sqlite-journal', 'x')
        for name in [str(self.root / 'absolute'), '.', '..', 'a/../b', '.git/local',
                     'mingspec/temp', 'link/child', 'nested', 'scripts', 'orphan']:
            with self.subTest(directory=name):
                before = self.tree()
                error = self.cached('--enable-cache', '--cache-dir', name, code=1)
                self.assertEqual(error['code'], 'INDEX_ERROR')
                self.assertEqual(self.tree(), before)
                self.assertEqual(list(outside.iterdir()), [])

    def test_damaged_and_foreign_files_are_preserved(self):
        original = self.cached('--enable-cache')
        foreign = self.root.parent / 'foreign'
        shutil.copytree(self.root, foreign)
        self.assertEqual(self.cached(root=foreign, code=1)['code'], 'INDEX_ERROR')
        (foreign / CONFIG).unlink()
        self.assertEqual(self.cached('--enable-cache', root=foreign, code=1)['code'], 'INDEX_ERROR')
        for name in (CONFIG, DATABASE):
            path = self.root / name
            saved = path.read_bytes()
            for value in [b'', b'other', saved[:len(saved) // 2]]:
                path.write_bytes(value)
                before = self.tree()
                self.assertEqual(self.cached(code=1)['code'], 'INDEX_ERROR')
                self.assertEqual(self.search(), original)
                self.assertEqual(self.tree(), before)
            path.write_bytes(saved)
            dest = self.root.parent / path.name
            path.rename(dest)
            for make in (os.link, os.symlink):
                make(dest, path)
                self.assertEqual(self.cached(code=1)['code'], 'INDEX_ERROR')
                self.assertEqual(self.search(), original)
                self.assertEqual(dest.read_bytes(), saved)
                path.unlink()
            dest.rename(path)
        database = self.root / DATABASE
        for filename in ('extra', 'index.sqlite-wal', 'index.sqlite-shm', 'index.sqlite-journal'):
            bad = database.with_name(filename)
            bad.symlink_to(self.root / MAIN)
            before = self.tree()
            self.assertEqual(self.cached(code=1)['code'], 'INDEX_ERROR')
            self.assertEqual(self.tree(), before)
            bad.unlink()
        self.assertEqual(self.cached(), original)

    def test_failure_to_publish_or_commit_cleans_only_new_files(self):
        before = self.tree()
        failed_publish = '''
def fail(*args):
    raise OSError('no link support')
os.link = fail
'''
        failed_commit = '''
def fail(*args):
    raise sqlite3.OperationalError('transaction interrupted')
product.results = fail
'''
        for failure in [failed_publish, failed_commit]:
            error = self.cached('--enable-cache', code=1, env=self.instrument(failure, False))
            self.assertEqual(error['code'], 'INDEX_ERROR')
            self.assertEqual(self.tree(), before)
        self.cached('--enable-cache')
        (self.root / CONFIG).unlink()
        before = self.tree()
        self.cached('--enable-cache', code=1, env=self.instrument(failed_publish, False))
        self.assertEqual(self.tree(), before)

    def test_cache_hits_can_read_while_another_writer_holds_a_reservation(self):
        self.make_patch()
        scopes = ('current', 'patches', 'tasks')
        expected = {scope: self.cached('--enable-cache', '--scope', scope) for scope in scopes}
        database = self.root / DATABASE
        before = database.read_bytes()
        writer = sqlite3.connect(database)
        try:
            writer.execute('BEGIN IMMEDIATE')
            readers = [self.child('--scope', scope) for scope in scopes]
            for scope, child in zip(scopes, readers):
                self.assertEqual(self.finish(child), expected[scope])
            self.assertEqual(self.cached('--id', 'missing')['total'], 0)
        finally:
            writer.close()
        self.assertEqual(database.read_bytes(), before)

    @unittest.skipUnless(os.name == 'posix', 'Pausing uses POSIX pipes')
    def test_cached_recheck_releases_sqlite_and_still_detects_source_changes(self):
        self.cached('--enable-cache')
        reader = self.child(hook='''
discover = product.Scan.discover
def pause(scan):
    if scan.parsed:
        print('paused', file=sys.stderr, flush=True)
        sys.stdin.readline()
    return discover(scan)
product.Scan.discover = pause
''')
        self.write(MAIN, CURRENT + 'New version')
        latest = self.cached(timeout=10)
        self.assertEqual(self.finish(reader, code=3)['error']['code'], 'SNAPSHOT_CHANGED')
        self.assertEqual(latest, self.search())
        self.assertEqual(self.observed([], '--snapshot', latest['snapshot_id']), latest)

    @unittest.skipUnless(os.name == 'posix', 'Pausing uses POSIX pipes')
    def test_large_refresh_keeps_in_flight_lookups_readable(self):
        self.make_patch()
        expected = self.cached('--enable-cache')
        self.cached('--scope', 'patches')
        # This reader passed the directory check before a writer appeared.
        reader = self.child(hook='''
import mingspec_index_store as store
store.TIMEOUT = 0.1
lookup = store.Store.lookup
def pause(*args):
    store.Store.lookup = lookup
    print('paused', file=sys.stderr, flush=True)
    sys.stdin.readline()
    return lookup(*args)
store.Store.lookup = pause
''')
        self.write(PATCH + '/spec.md', SPEC + ('updated text\n' * 8000))
        # A tiny page cache reproduces a multi-megabyte update in a small fixture.
        writer = self.child('--scope', 'patches', hook='''
import mingspec_index_store as store
sync = store.synchronize
def small_cache(db, *args):
    db.execute('PRAGMA cache_size=4')
    return sync(db, *args)
store.synchronize = small_cache
result = product.results
def pause(*args):
    print('paused', file=sys.stderr, flush=True)
    sys.stdin.readline()
    return result(*args)
product.results = pause
''')
        reader.stdin.write('\n')
        reader.stdin.flush()
        with self.assertRaises(subprocess.TimeoutExpired):
            reader.wait(timeout=0.5)
        self.assertEqual(self.finish(writer), self.search('--scope', 'patches'))
        self.assertEqual(self.finish(reader), expected)

    @unittest.skipUnless(os.name == 'posix', 'Pausing uses POSIX pipes')
    def test_slow_refresh_does_not_time_out_a_second_scope(self):
        for stage in ('activation', 'reservation', 'journal', 'rebuild'):
            with self.subTest(stage=stage):
                self.make_patch(spec=SPEC + stage)
                enable = ('--enable-cache',) if stage == 'activation' else ()
                if stage == 'rebuild':
                    (self.root / DATABASE).unlink()
                pause_at = 'store.synchronize' if stage == 'reservation' else 'product.results'
                writer = self.child(*enable, '--scope', 'patches', hook=f'''
import mingspec_index_store as store
original = {pause_at}
def pause(*args):
    print('paused', file=sys.stderr, flush=True)
    sys.stdin.readline()
    return original(*args)
{pause_at} = pause
''')
                self.assertEqual((self.root / (DATABASE + '-journal')).exists(),
                                 stage != 'reservation')
                waiter = self.child(*enable, '--scope', 'tasks', hook='''
import mingspec_index_store as store
store.TIMEOUT = 0.1
print('paused', file=sys.stderr, flush=True)
''')
                # Keep the first writer paused past the short busy timeout.
                with self.assertRaises(subprocess.TimeoutExpired):
                    waiter.wait(timeout=0.5)
                self.assertEqual(self.finish(writer), self.search('--scope', 'patches'))
                self.assertEqual(self.finish(waiter), self.search('--scope', 'tasks'))
                for scope in ('patches', 'tasks'):
                    self.assertEqual(self.observed([], '--scope', scope), self.search('--scope', scope))

    @unittest.skipUnless(os.name == 'posix', 'Directory locks require POSIX')
    def test_slow_concurrent_creators_do_not_starve_each_other(self):
        self.make_patch()
        scopes = ('current', 'patches', 'tasks')
        gold = {scope: self.search('--scope', scope) for scope in scopes}
        hook = '''
import time, mingspec_index_store as store
store.DIRECTORY_TIMEOUT = 3.0
exists = store.database_exists
def slow(*args, **kwargs):
    time.sleep(0.05)
    return exists(*args, **kwargs)
store.database_exists = slow
print('paused', file=sys.stderr, flush=True)
sys.stdin.readline()
'''
        for args in [('--enable-cache',), ()]:
            if not args:
                (self.root / DATABASE).unlink()
            clients = [(s, self.child(*args, '--scope', s, hook=hook)) for s in scopes * 3]
            for _, child in clients:
                child.stdin.write('\n')
                child.stdin.flush()
                time.sleep(0.008)
            for scope, child in clients:
                self.assertEqual(self.finish(child), gold[scope])
            self.assertEqual(list((self.root / DATABASE).parent.iterdir()), [self.root / DATABASE])
            for scope in scopes:
                self.assertEqual(self.observed([], '--scope', scope), gold[scope])

    @unittest.skipUnless(os.name == 'posix', 'Directory locks require POSIX')
    def test_waiter_can_join_readers_after_peer_activation_or_rebuild(self):
        import fcntl
        for args in [('--enable-cache',), ()]:
            with self.subTest(args=args):
                if not args:
                    (self.root / DATABASE).unlink()
                waiter = self.child(*args, hook='''
import fcntl, mingspec_index_store as store
store.DIRECTORY_TIMEOUT = 1.0
flock = fcntl.flock
def pause(fd, operation):
    if operation & fcntl.LOCK_EX:
        fcntl.flock = flock
        print('paused', file=sys.stderr, flush=True)
        sys.stdin.readline()
    return flock(fd, operation)
fcntl.flock = pause
''')
                # Someone else finished creating the database. A new reader
                # can now hold a shared lock for longer than the wait budget.
                expected = self.cached(*args)
                fd = os.open(self.root, os.O_RDONLY | os.O_DIRECTORY)
                try:
                    fcntl.flock(fd, fcntl.LOCK_SH)
                    self.assertEqual(self.finish(waiter), expected)
                finally:
                    os.close(fd)

    @unittest.skipUnless(os.name == 'posix', 'Directory locks require POSIX')
    def test_repeated_enable_shares_project_lock_and_refresh_wait_is_bounded(self):
        import fcntl
        env = self.instrument('''
import mingspec_index_store as store
store.DIRECTORY_TIMEOUT = 0.1
''', False)
        project = os.open(self.root, os.O_RDONLY | os.O_DIRECTORY)
        self.addCleanup(os.close, project)
        fcntl.flock(project, fcntl.LOCK_SH)
        empty = self.tree()
        error = self.cached('--enable-cache', env=env, code=1, timeout=5)
        self.assertEqual(error['code'], 'INDEX_ERROR')
        self.assertIn('超时', error['message'])
        self.assertEqual(self.tree(), empty)
        fcntl.flock(project, fcntl.LOCK_UN)
        expected = self.cached('--enable-cache')
        before = self.tree()
        fcntl.flock(project, fcntl.LOCK_SH)
        self.assertEqual(self.cached('--enable-cache', env=env), expected)
        folder = os.open((self.root / DATABASE).parent, os.O_RDONLY | os.O_DIRECTORY)
        self.addCleanup(os.close, folder)
        fcntl.flock(folder, fcntl.LOCK_EX)
        self.assertEqual(self.cached(env=env), expected)
        error = self.cached('--scope', 'tasks', env=env, code=1, timeout=5)
        self.assertEqual(error['code'], 'INDEX_ERROR')
        self.assertIn('超时', error['message'])
        self.assertEqual(self.tree(), before)
        fcntl.flock(folder, fcntl.LOCK_UN)
        self.assertEqual(self.cached('--scope', 'tasks'), self.search('--scope', 'tasks'))

    def test_rollback_stale_read_and_writer_timeout(self):
        before = self.cached('--enable-cache')
        self.write(MAIN, CURRENT + 'New version')
        db = self.root / DATABASE
        saved = db.read_bytes()
        hook = '''
def interrupt(*args):
    raise sqlite3.OperationalError('query interrupted')
product.results = interrupt
'''
        error = self.cached(code=1, env=self.instrument(hook, False))
        self.assertIn('interrupted', error['message'])
        self.assertEqual(db.read_bytes(), saved)
        hook = '''
result = product.results
def edit(*args):
    data = result(*args)
    source = product.Path(sys.argv[sys.argv.index('--root')+1]) / %r
    source.write_text(source.read_text() + 'Moved again')
    return data
product.results = edit
''' % MAIN
        error = self.cached(code=3, env=self.instrument(hook, False))
        self.assertEqual(error['code'], 'SNAPSHOT_CHANGED')
        self.assertEqual(db.read_bytes(), saved)
        writer = sqlite3.connect(db)
        try:
            writer.execute('BEGIN IMMEDIATE')
            error = self.cached(code=1, timeout=10)
            self.assertEqual(error['code'], 'INDEX_ERROR')
            self.assertEqual(db.read_bytes(), saved)
        finally:
            writer.close()
        self.assertNotEqual(self.compare([MAIN])['snapshot_id'], before['snapshot_id'])

    def test_strict_mode_skips_config_and_database_at_every_stage(self):
        hook = '''
def audit(event, args):
    if event == 'sqlite3.connect' and os.fsdecode(args[0]) != ':memory:':
        record('disk SQLite')
    if event == 'open':
        path, mode, flags = args
        if '.ming-index' in str(path) or 'index.sqlite' in str(path) or flags & (
                os.O_CREAT | os.O_RDWR | os.O_WRONLY):
            record('unexpected open ' + str(path))
    if event in ('os.mkdir', 'os.remove', 'os.rename', 'os.link', 'os.rmdir'):
        record('unexpected ' + event)
sys.addaudithook(audit)
'''
        def strict():
            before = self.tree()
            data = self.observed(MAPS + [MAIN], read_only=True, hook=hook)
            self.assertEqual(self.tree(), before)
            return data
        self.assertEqual(strict(), self.cached('--enable-cache'))
        self.write(MAIN, CURRENT + 'new')
        self.assertEqual(strict(), self.observed([MAIN]))
        self.write(DATABASE, 'not SQLite')
        strict()
        self.write(CONFIG, 'not JSON')
        strict()

    def child(self, *args, hook=''):
        command = [sys.executable, '-B', str(CLI), 'index', 'search', '--root', str(self.root),
                   '--json', *args]
        child = subprocess.Popen(command, env=self.instrument(hook, False) if hook else None,
                                 stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                 stderr=subprocess.PIPE, text=True, encoding='utf-8')
        def stop():
            if child.poll() is None:
                child.kill()
                child.communicate()
        self.addCleanup(stop)
        if hook:
            import select
            self.assertTrue(select.select([child.stderr], [], [], 10)[0])
            self.assertEqual(child.stderr.readline(), 'paused\n')
        return child

    def finish(self, child, code=0):
        out, err = child.communicate('\n', timeout=10)
        self.assertEqual((child.returncode, err), (code, ''), (out, err))
        return json.loads(out)

    @unittest.skipUnless(os.name == 'posix', 'Pausing uses POSIX pipes')
    def test_unpublished_database_survives_contender_timeout(self):
        first = self.child('--enable-cache', hook='''
link = os.link
def pause(src, dst):
    print('paused', file=sys.stderr, flush=True)
    sys.stdin.readline()
    link(src, dst)
os.link = pause
''')
        self.assertFalse((self.root / CONFIG).exists())
        inode = (self.root / DATABASE).stat().st_ino
        env = self.instrument('import mingspec_index_store as store\nstore.DIRECTORY_TIMEOUT = 0.1', False)
        error = self.cached('--enable-cache', code=1, timeout=10, env=env)
        self.assertEqual(error['code'], 'INDEX_ERROR')
        self.assertIn('超时', error['message'])
        self.assertEqual(self.finish(first), self.search())
        self.assertEqual((self.root / DATABASE).stat().st_ino, inode)
        self.assertEqual(self.observed([]), self.search())

    @unittest.skipUnless(os.name == 'posix', 'Pausing uses POSIX pipes')
    def test_concurrent_first_publish_same_and_different_directories(self):
        for other in ['first', 'second']:
            with self.subTest(other=other):
                first = self.child('--enable-cache', '--cache-dir', 'first', hook='''
link = os.link
def pause(src, dst):
    link(src, dst)
    print('paused', file=sys.stderr, flush=True)
    sys.stdin.readline()
os.link = pause
''')
                self.assertEqual((self.root / CONFIG).stat().st_nlink, 2)
                second = self.child('--enable-cache', '--cache-dir', other)
                data = self.finish(first)
                result = self.finish(second, 0 if other == 'first' else 1)
                if other == 'first':
                    self.assertEqual(data, result)
                else:
                    self.assertEqual(result['error']['code'], 'INDEX_ERROR')
                self.assertFalse((self.root / 'second').exists())
                self.assertEqual(self.observed([]), data)
                self.assertEqual(list(self.root.glob(CONFIG + '.*')), [])
                (self.root / CONFIG).unlink()
                shutil.rmtree(self.root / 'first')

    def test_interrupted_publication_requires_explicit_recovery(self):
        hook = '''
link = os.link
def interrupt(src, dst):
    link(src, dst)
    os._exit(71)
os.link = interrupt
'''
        self.invoke('--enable-cache', env=self.instrument(hook, False), code=71)
        extra, = self.root.glob(CONFIG + '.*')
        self.assertTrue((self.root / CONFIG).samefile(extra))
        for _ in range(2):
            before = self.tree()
            error = self.cached(code=1)
            self.assertEqual(error['code'], 'INDEX_ERROR')
            self.assertIn('临时', error['message'])
            self.assertEqual(before, self.tree())
            (self.root / DATABASE).unlink(missing_ok=True)
        extra.unlink()
        self.assertEqual(self.observed(MAPS + [MAIN]), self.search())

    @unittest.skipUnless(os.name == 'posix', 'Pausing uses POSIX pipes')
    def test_outdated_writer_cannot_replace_newer_commit(self):
        self.cached('--enable-cache')
        self.write(MAIN, CURRENT + 'intermediate')
        first = self.child(hook='''
discover = product.Scan.discover
def pause(scan):
    value = discover(scan)
    product.Scan.discover = discover
    print('paused', file=sys.stderr, flush=True)
    sys.stdin.readline()
    return value
product.Scan.discover = pause
''')
        self.write(MAIN, CURRENT + 'latest')
        latest = self.cached(timeout=10)
        self.assertEqual(self.finish(first, code=3)['error']['code'], 'SNAPSHOT_CHANGED')
        self.assertEqual(self.observed([], '--snapshot', latest['snapshot_id']), latest)

    @unittest.skipUnless(os.name == 'posix', 'Requires POSIX permissions')
    def test_denied_writes_and_unreadable_sources(self):
        cli = self.root.parent / 'installation' / 'mingspec'
        shutil.copytree(CLI.parent, cli.parent)
        self.root.parent.chmod(0o755)
        self.cached('--enable-cache')
        database = self.root / DATABASE
        for directory in [self.root, self.root / '.cache', database.parent]:
            directory.chmod(0o755)
        (self.root / CONFIG).chmod(0o644)
        identity = dict(user=65534, group=65534, extra_groups=()) if os.geteuid() == 0 else {}
        options = dict(identity, cwd=self.root, cli=cli)
        try:
            for mode, parent_mode, denied in [(0o444, 0o777, database), (0o666, 0o555, database.parent)]:
                database.chmod(mode)
                database.parent.chmod(parent_mode)
                for extra in ('', 'Changed'):
                    self.write(MAIN, CURRENT + extra)
                    before = self.tree()
                    with self.subTest(path=denied, extra=extra):
                        error = self.cached(code=1, **options)
                        self.assertEqual(error['code'], 'INDEX_ERROR')
                        self.assertEqual(Path(error['path']).name, denied.name)
                        self.assertIn('不可写', error['message'])
                        self.assertEqual(self.search(**options), self.search())
                        self.assertEqual(self.tree(), before)
        finally:
            database.parent.chmod(0o700)
            database.chmod(0o600)
        source = self.root / MAIN
        source.chmod(0)
        try:
            self.assertEqual(self.search(code=4, **options)['code'], 'SOURCE_UNAVAILABLE')
        finally:
            source.chmod(0o644)

    def test_config_duplicate_keys_and_missing_sqlite_rows_are_corruption(self):
        self.cached('--enable-cache')
        config = self.root / CONFIG
        content = config.read_text()
        config.write_text('{"root":"other",' + content[1:])
        self.assertEqual(self.cached(code=1)['code'], 'INDEX_ERROR')
        config.write_text(content)
        db = sqlite3.connect(self.root / DATABASE)
        try:
            db.execute("DELETE FROM entries WHERE scope='current'")
            db.commit()
        finally:
            db.close()
        saved = self.tree()
        self.assertEqual(self.cached(code=1)['code'], 'INDEX_ERROR')
        self.assertEqual(self.tree(), saved)
        self.assertEqual(self.search()['total'], 3)


BOOK = 'mingspec/runbook/readme.md'
PITFALLS = 'mingspec/runbook/PITFALLS.md'
EXPERIENCE = '''# Lessons

## Permission Tests
条件
### Test Execution
解释器路径

```
## Example
```
<!-- ## Another -->
[Do not recurse](absent.md)
## Permission Tests
另一个条目
'''


class RunbookTests(IndexProject):
    scope = ('--scope', 'runbook')

    def test_only_directly_linked_knowledge_in_subdirectories_is_indexed(self):
        path = 'mingspec/runbook/ops/build.md'
        self.write(BOOK, '# Runbook\n[Build](ops/build.md)\n')
        self.write(path, '# Build\n## Setup\n[More](missing.md)\n')
        data = self.search(*self.scope, '--enable-cache', read_only=False)
        self.assertEqual(data, self.search(*self.scope))
        self.assertEqual(data['items'], [dict(kind='experience', id=None, title='Setup',
                                             path=path, anchor='setup', line=2)])

    def test_knowledge_without_a_heading_differs_from_an_empty_chapter_list(self):
        self.write(PITFALLS, '# Build\n')
        empty = self.search(*self.scope, '--enable-cache', read_only=False)
        self.assertEqual(empty['total'], 0)
        saved = (self.root / DATABASE).read_bytes()
        self.write(PITFALLS, 'No heading\n')
        for read_only in (False, True):
            error = self.search(*self.scope, read_only=read_only, code=4)
            self.assertEqual(error['code'], 'SOURCE_UNAVAILABLE')
            self.assertEqual(error['path'], PITFALLS)
        self.assertEqual((self.root / DATABASE).read_bytes(), saved)

    def test_real_knowledge_heading_has_up_to_three_leading_spaces(self):
        self.write(PITFALLS, EXPERIENCE.replace('## Permission Tests', '   ## Permission Tests'))
        self.assertEqual(self.search(*self.scope, '解释器')['total'], 1)

    def test_parentheses_and_link_titles_in_knowledge_paths(self):
        path = 'mingspec/runbook/Note(2).md'
        self.write(path, EXPERIENCE)
        self.write(BOOK, "# Runbook\n[Note](Note(2).md 'example')\n")
        self.assertEqual([i['path'] for i in self.search(*self.scope, '解释器')['items']], [path])
        for link in ["absent.md 'annotated'", 'absent.md "example"', 'absent.md (note)']:
            self.write(BOOK, '# Runbook\n[Missing](' + link + ')\n')
            self.assertEqual(self.search(*self.scope, code=4)['code'], 'SOURCE_UNAVAILABLE')

    def setUp(self):
        super().setUp()
        self.write(PITFALLS, EXPERIENCE)
        self.write(BOOK, '''# Runbook

    [示例](absent.md)

`[示例](code.md)`
<!-- [示例](comment.md) -->

- Lessons
    - [防错](./PITFALLS.md#permission-tests)
    - [同一份](sub/../PITFALLS.md)

[返回](readme.md#top)
[页内](#top)
[扩展](https://example.invalid/not-local.md)
[相对 URL](//example.invalid/not-local.md)
[项目](../../README.md)
[导航](../readme.md)
[三方](../vendor/readme.md)
[地图](../specs/README.md)
[入口](../../AGENTS.md)
[技能](../../skills/ming-spec/SKILL.md)
[软链接](../../.agents/skills/example.md)
''')
        (self.root / '.agents').symlink_to(self.root.parent)
        self.write(MAIN, '<!--')

    def test_direct_knowledge_only_and_nested_headings(self):
        data = self.search(*self.scope, '解释器')
        self.assertEqual(data['review_paths'], [])
        self.assertEqual(data['items'], [dict(kind='experience', id=None, title='Permission Tests',
                         line=3, path=PITFALLS, anchor='permission-tests')])
        both = self.search(*self.scope)
        self.assertEqual(both['total'], 2)
        self.assertEqual(both['items'][1]['anchor'], 'permission-tests-1')
        self.assertEqual(self.search(*self.scope, '另一个')['items'], both['items'][1:])
        self.write(BOOK, '# Runbook\n')
        self.assertEqual(self.search(*self.scope)['total'], 0)

    def test_knowledge_is_resolved_after_navigation_is_excluded(self):
        for target in ('../../../outside.md', 'gone.md', 'out.md', 'missing-dir/../missing.md'):
            self.write(BOOK, f'# Runbook\n[经验]({target})\n')
            if target == 'out.md':
                other = self.write('notes.md', EXPERIENCE)
                (self.root / 'mingspec/runbook/out.md').symlink_to(other)
            with self.subTest(target=target):
                self.assertEqual(self.search(*self.scope, code=4)['code'], 'SOURCE_UNAVAILABLE')
        self.write(BOOK, '# Runbook\n<!-- unclosed\n')
        self.search(*self.scope, code=4)

    def test_unchanged_links_reuse_only_unchanged_knowledge(self):
        data = self.observed([BOOK, PITFALLS], '--enable-cache', *self.scope)
        self.assertEqual(data, self.search(*self.scope))
        result = self.observed([], *self.scope, '解释器')
        self.assertEqual(result, self.search(*self.scope, '解释器'))
        self.write(PITFALLS, EXPERIENCE.replace('解释器', '运行环境'))
        latest = self.observed([PITFALLS], *self.scope, '解释器')
        self.assertNotEqual(result['snapshot_id'], latest['snapshot_id'])
        self.assertEqual(latest['total'], 0)
        self.assertEqual(latest, self.search(*self.scope, '解释器'))
        (self.root / PITFALLS).unlink()
        self.search(*self.scope, read_only=False, code=4)


class PortableTests(PatchProject):
    def test_project_without_mingspec_reports_mode_or_source_before_writing(self):
        root = self.root.parent / 'empty'
        root.mkdir()
        for scope in ('current', 'patches', 'tasks', 'runbook'):
            with self.subTest(scope=scope):
                args = ('--scope', scope)
                regular = self.search(*args, root=root, read_only=False, code=1)
                self.assertEqual(regular['code'], 'INDEX_NOT_ENABLED')
                strict = self.search(*args, root=root, code=4)
                self.assertEqual(strict['code'], 'SOURCE_UNAVAILABLE')
                activation = self.search(*args, '--enable-cache', root=root, read_only=False, code=4)
                self.assertEqual(activation, strict)
                self.assertEqual(list(root.iterdir()), [])

    def test_missing_sqlite_only_disables_the_two_index_commands(self):
        hook = self.root.parent / 'sitecustomize.py'
        hook.write_text('import sys\nsys.modules["sqlite3"] = None\n', encoding='utf-8')
        env = dict(os.environ, PYTHONPATH=str(hook.parent))
        error = self.search(env=env, code=1)
        self.assertEqual(error['code'], 'INDEX_ERROR')
        self.assertIn('sqlite3', error['message'])
        self.make_patch(spec=SPEC + '<a id="rule-missing"></a>\n### Available\n')
        for mode in ([], ['--read-only']):
            args = ['index', 'context', '--root', str(self.root), '--patch', PATCH,
                    '--task', 'T1', '--json', *mode]
            result = subprocess.run([sys.executable, '-B', str(CLI), *args],
                                    env=env, capture_output=True)
            self.assertEqual((result.returncode, result.stderr), (1, b''))
            self.assertEqual(json.loads(result.stdout)['error']['code'], 'INDEX_ERROR')
            self.assertIn(b'sqlite3', result.stdout)
        target = self.root.parent / 'empty'
        for args in [('--help',), ('--version',), ('index', 'context', '--help'),
                     ('index', 'search', '--help'), ('init', str(target)),
                     ('tasks', '--root', str(self.root), '--patch', PATCH),
                     ('spec-size', '--root', str(self.root), '--spec', PATCH + '/spec.md')]:
            with self.subTest(args=args):
                result = subprocess.run([sys.executable, '-B', str(CLI), *args],
                                        env=env, capture_output=True)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertTrue(result.stdout)
        self.assertTrue((target / 'AGENTS.md').is_file())

    def test_relocated_cli_uses_only_its_own_resources_and_named_root(self):
        moved = self.root.parent / 'moved product'
        scripts = moved / 'scripts'
        scripts.mkdir(parents=True)
        for filename in ('mingspec', 'mingspec_tasks.py', 'mingspec_index.py',
                         'mingspec_index_store.py', 'mingspec_index_markdown.py'):
            shutil.copy2(CLI.parent / filename, scripts)
        self.make_patch()
        self.write(BOOK, '# Experience\n[经验](PITFALLS.md)\n')
        self.write(PITFALLS, EXPERIENCE)
        self.write('mingspec_index.py', "raise RuntimeError('wrong import')\n")
        self.write('.gitignore', '# existing\n')
        cli = scripts / 'mingspec'
        options = dict(cwd=self.root, root='.', cli=cli)
        for i, scope in enumerate(('current', 'patches', 'tasks', 'runbook')):
            data = self.search('--scope', scope, **options)
            self.assertGreater(data['total'], 0)
            args = ['--enable-cache'] if not i else []
            self.assertEqual(self.search('--scope', scope, *args, read_only=False, **options), data)
        self.assertEqual((self.root / '.gitignore').read_text(), '# existing\n')
        self.assertEqual(list(moved.iterdir()), [scripts])
        self.assertFalse((scripts / '__pycache__').exists())
        # The original five files still suffice for search. Add both new
        # modules, keeping the project and its existing database in place.
        for filename in ('mingspec_index_context.py', 'mingspec_index_impact.py'):
            shutil.copy2(CLI.parent / filename, scripts)
        args = [sys.executable, '-B', str(cli), 'index', 'context', '--root', '.',
                '--patch', PATCH, '--task', 'T1', '--impact', '--json']
        context = subprocess.run(args, cwd=self.root, capture_output=True)
        self.assertEqual(context.returncode, 0, context.stderr)
        self.assertEqual(json.loads(context.stdout)['target']['field_lines']['rules'], 8)
        strict = subprocess.run([*args, '--read-only'], cwd=self.root, capture_output=True)
        self.assertEqual(json.loads(context.stdout), json.loads(strict.stdout))
        self.assertFalse((scripts / '__pycache__').exists())
        (scripts / 'mingspec_index_store.py').unlink()
        self.assertEqual(self.search(code=1, **options)['code'], 'INDEX_ERROR')
        help_result = subprocess.run([sys.executable, '-B', str(cli), '--help'],
                                     cwd=self.root, text=True, capture_output=True)
        self.assertEqual(help_result.returncode, 0)
        self.assertIn('index', help_result.stdout)

    def test_json_is_utf8_even_with_an_ascii_shell(self):
        env = dict(os.environ, PYTHONIOENCODING='ascii')
        self.assertEqual(self.search('订单', env=env), self.search('订单'))
        self.assertEqual(self.search(code=1, read_only=False, env=env)['code'], 'INDEX_NOT_ENABLED')
