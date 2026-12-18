"""Exercise context reverse lookups and historical tables in portable projects."""

import json
import subprocess
import sys

if __package__:
    from .test_index_search import CLI, CURRENT, HEADER, MAIN, MODULE, IndexProject
else:
    from test_index_search import CLI, CURRENT, HEADER, MAIN, MODULE, IndexProject


A = MODULE + '/patches/A'
B = MODULE + '/patches/B'
SOURCE = A + '/spec.md'
LISTING = A + '/tasks.md'
FILES = '''| 文件 | AC | 同步结果 |
| --- | --- | --- |
| `one.py` | 01–02 | 完成 |
| `two.md` | 03 | 待同步 |
| `three` | AC-01、AC-03–AC-05 | 保持 |
'''
CLOSURE = '''### Closure

| 模块 | 版本 | 实际规则位置 | AC |
| --- | --- | --- | --- |
| returns | current-v1 | [审核](../../spec.md#rule-refund-audit) | 01–02 |
| former | current-v2 | [审核](../../spec.md#audit-v1)、[退回](../../spec.md#rule-credit) | 03–05 |
'''
SPEC = '''---
status: absorbed
revision: R1
---
# Test Refunds

## 1. Goal and Scope

## 2. Files

''' + FILES + '''
## 3. Behavior and Acceptance

<a id="rule-check"></a>
### Check Credit

### Acceptance

| ID | Condition |
| --- | --- |
| AC-01 | A |
| AC-02 | B |
| AC-03 | C |
| AC-04 | D |
| AC-05 | E |

## Decisions

''' + CLOSURE
CURRENT_RULES = CURRENT + '\n<a id="rule-credit"></a>\n### Credit\n'


def task(tid, *, blockers=(), rules=('spec.md#rule-check',), acs=(), questions=(),
         body='', state='completed'):
    return f'''## {tid} Review
- state: {state}
- blocked_by: {json.dumps(blockers)}
- rules: {json.dumps(rules)}
- acs: {json.dumps(acs)}
- questions: {json.dumps(questions)}

{body}
'''


class ImpactProject(IndexProject):
    def setUp(self):
        super().setUp()
        self.write(MAIN, CURRENT_RULES)
        self.write(SOURCE, SPEC)

    def context(self, *args, patch=A, impact=True, env=None):
        selectors = ['--patch', patch] if patch else ['--spec', MAIN]
        result = subprocess.run(
            [sys.executable, '-B', str(CLI), 'index', 'context', '--root', str(self.root),
             '--read-only', '--json', *selectors, *args, *(['--impact'] if impact else [])],
            capture_output=True, text=True, encoding='utf-8', env=env)
        self.assertEqual(result.returncode, 0, (result.stderr, result.stdout))
        self.assertEqual(result.stderr, '')
        data = json.loads(result.stdout)
        self.assertEqual(data['complete'], not data['gaps'])
        self.assertEqual(impact, data['impact'] is not None)
        if not impact or '--ac' not in args:
            self.assertIsNone(data['scope']['file_table'])
            if impact:
                self.assertEqual(data['impact']['files'], [])
        return data


class ReferenceTests(ImpactProject):
    def test_declarations_mentions_and_history_are_independent(self):
        body = '''查 AC-03、AC-03 后复核。
AC-030 T-AC-03 0AC-03 AC-03a AC-03.X _AC-03 AC-03-x
`AC-03` <!-- AC-03 -->
    AC-03
~~~
AC-03
~~~
### AC-03
'''
        text = HEADER + task('T1', acs=('./spec.md#AC-03',), body=body)
        text += task('T4', blockers=('T1',), body='[下游证据](absent.md)')
        self.write(LISTING, text)
        self.write(B + '/spec.md', SPEC)
        self.write(B + '/tasks.md', HEADER + task('T1', acs=('spec.md#AC-03',), body='AC-03'))
        data = self.context('--ac', 'AC-03')
        self.assertTrue(data['complete'], data['gaps'])
        self.assertEqual(len(data['direct']), 1)
        direct = data['direct'][0]
        self.assertEqual((direct['task']['path'], direct['task']['id'], direct['field'],
                          direct['line'], direct['value']),
                         (LISTING, 'T1', 'acs', 9, './spec.md#AC-03'))
        self.assertEqual([i['id'] for i in data['impact']['downstream']], ['T4'])
        self.assertEqual(data['evidence'], [])
        self.assertNotIn('下游证据', json.dumps(data, ensure_ascii=False))
        mentions = data['impact']['mentions']
        self.assertEqual([(m['task']['patch'], m['task']['id'], m['line']) for m in mentions],
                         [(A, 'T1', 12)])
        self.write(LISTING, text.replace('"./spec.md#AC-03"', ''))
        removed = self.context('--ac', 'AC-03')
        self.assertEqual(removed['direct'], [])
        self.assertEqual(removed['impact']['downstream'], [])
        self.assertEqual(removed['impact']['edges'], [])
        self.assertEqual(removed['impact']['mentions'], mentions)
        self.assertEqual(removed['impact']['files'], data['impact']['files'])
        self.assertEqual(removed['closure'], data['closure'])
        self.write(LISTING, text.replace(body, ''))
        silent = self.context('--ac', 'AC-03')
        self.assertEqual(silent['direct'], data['direct'])
        self.assertEqual(silent['impact']['mentions'], [])

    def test_mentions_use_requested_literal_and_visible_link_label(self):
        body = '''1.1、01、T1 和 10
<a id="1"></a> [引用](#1)
正文1，重复 1。
[1](#1)
'''
        listing = HEADER + task('1') + task('1.1') + task('T1', body=body)
        self.write(LISTING, listing)
        data = self.context('--task', '1')
        self.assertEqual([(m['task']['id'], m['line']) for m in data['impact']['mentions']],
                         [('T1', 30), ('T1', 31)])
        self.assertEqual(data['impact']['downstream'], [])
        self.assertEqual(data['evidence'], [])

    def test_nested_list_mentions_and_links_share_the_visible_task_body(self):
        self.write(A + '/proof.md', '# Proof\n<a id="AC-03"></a>\n')
        body = ('1. 记录\n    - AC-03 [证据 [1]](proof.md#AC-03)\n'
                '    - [原始记录 [2]](proof.md#AC-03)\n'
                '\n普通段落\n\n    AC-03 [代码](absent.md)\n')
        listing = HEADER + task('T1', acs=('spec.md#AC-03',), body=body)
        self.write(LISTING, listing)
        data = self.context('--ac', 'AC-03')
        row = listing.splitlines().index('1. 记录') + 2
        self.assertEqual([m['line'] for m in data['impact']['mentions']], [row])
        self.assertEqual([e['line'] for e in data['evidence']], [row, row + 1])
        self.assertTrue(data['complete'], data['gaps'])

    def test_explicit_rule_alias_is_distinct_from_generated_heading_and_question(self):
        self.write(SOURCE, SPEC.replace('### Check Credit', '<a id="prior"></a>\n### Check Credit'))
        self.write(LISTING, HEADER
                   + task('T1', rules=('spec.md#prior',))
                   + task('T2', rules=('spec.md#check-credit',))
                   + task('T3', rules=(), questions=(('spec.md#prior', 'spec.md#rule-check'),)))
        for ident, expected in [('rule-check', 'T1'), ('prior', 'T1'), ('check-credit', 'T2')]:
            with self.subTest(ident=ident):
                data = self.context('--rule', ident)
                self.assertEqual([r['task']['id'] for r in data['direct']], [expected])
                self.assertTrue(data['complete'], data['gaps'])

    def test_shared_source_keeps_each_patch_and_each_declaration(self):
        self.write(LISTING, HEADER + task('T1', acs=('spec.md#AC-03',), body='AC-03'))
        self.write(B + '/tasks.md', HEADER.replace('format:', 'legacy_spec: ../A/spec.md\nformat:')
                   + task('T1', acs=('../A/spec.md#AC-03', '../A/./spec.md#AC-03'),
                          rules=(), body='AC-03'))
        data = self.context('--ac', 'AC-03', patch=B)
        self.assertEqual([(d['task']['patch'], d['value']) for d in data['direct']],
                         [(A, 'spec.md#AC-03'), (B, '../A/spec.md#AC-03'),
                          (B, '../A/./spec.md#AC-03')])
        self.assertEqual([m['task']['patch'] for m in data['impact']['mentions']], [B])
        self.assertEqual([r['path'] for r in data['closure']], [SOURCE])
        self.assertEqual(len([m for m in data['materials'] if m['kind'] == 'task']), 2)

    def test_current_alias_does_not_merge_title_or_unregistered_file(self):
        self.write(A + '/other.md', CURRENT_RULES)
        self.write(LISTING, HEADER
                   + task('T1', rules=('../../spec.md#refund-audit',))
                   + task('T2', rules=('../../spec.md#audit-v1',), body='rule-refund-audit')
                   + task('T3', rules=('other.md#rule-refund-audit',)))
        for ident in ['rule-refund-audit', 'audit-v1']:
            with self.subTest(ident=ident):
                data = self.context('--rule', ident, patch=None)
                self.assertEqual([(r['task']['id'], r['value']) for r in data['direct']],
                                 [('T2', '../../spec.md#audit-v1')])
                self.assertEqual(data['impact']['mentions'], [])
                self.assertEqual(data['closure'], [])

    def test_unregistered_ac_is_not_a_target_for_reverse_or_closure_lookup(self):
        self.write(A + '/extra.md', SPEC.replace('rule-credit', 'rule-bad'))
        self.write(LISTING, HEADER + task('T1', acs=('extra.md#AC-03',)))
        selected = self.context('--task', 'T1')
        self.assertTrue(selected['complete'], selected['gaps'])
        self.assertEqual(selected['closure'], [])
        data = self.context('--ac', 'AC-03')
        self.assertEqual(data['direct'], [])
        self.assertTrue(data['complete'], data['gaps'])


class DownstreamTests(ImpactProject):
    def test_cross_patch_direction_and_shortest_distance(self):
        self.write(LISTING, HEADER + task('T1', blockers=('T0',)) + task('T0')
                   + task('T10', blockers=('T0',)))
        self.write(B + '/spec.md', SPEC.replace('absorbed', 'ready'))
        self.write(B + '/tasks.md', HEADER
                   + task('T1', blockers=('../A/tasks.md#T1',))
                   + task('T2', blockers=('T1',), state='pending'))
        data = self.context('--task', 'T1')
        self.assertTrue(data['complete'], data['gaps'])
        self.assertEqual(data['direct'], [])
        self.assertEqual([(d['patch'], d['id'], d['distance'], d['status'], d['state'])
                          for d in data['impact']['downstream']],
                         [(B, 'T1', 1, 'ready', 'completed'), (B, 'T2', 2, 'ready', 'pending')])
        self.assertEqual([(e['from']['patch'], e['to']['patch'], e['line'], e['value'])
                          for e in data['impact']['edges']],
                         [(A, B, 7, '../A/tasks.md#T1'), (B, B, 15, 'T1')])
        self.assertEqual(self.context('--task', 'T2', patch=B)['impact']['edges'], [])

    def test_diamond_and_overlapping_roots_are_not_cycles(self):
        first = ('spec.md#AC-03',)
        self.write(LISTING, HEADER + task('T1', acs=first)
                   + task('T2', blockers=('T1',)) + task('T3', blockers=('T1',))
                   + task('T4', blockers=('T2', 'T3'), acs=first)
                   + task('T5', blockers=('T4', 'T3')))
        for selector, expected in [
                (('--task', 'T1'), [('T2', 1), ('T3', 1), ('T4', 2), ('T5', 2)]),
                (('--ac', 'AC-03'), [('T2', 1), ('T3', 1), ('T5', 1)])]:
            with self.subTest(selector=selector):
                data = self.context(*selector)
                self.assertTrue(data['complete'], data['gaps'])
                impact = data['impact']
                self.assertEqual([(d['id'], d['distance']) for d in impact['downstream']], expected)
                self.assertCountEqual([(e['from']['id'], e['to']['id']) for e in impact['edges']],
                                      [('T1', 'T2'), ('T1', 'T3'), ('T2', 'T4'), ('T3', 'T4'),
                                       ('T4', 'T5'), ('T3', 'T5')])

    def test_removed_edge_cycle_self_and_unresolved_downstream(self):
        first = HEADER + task('T1', acs=('spec.md#AC-03',)) + task('T2', acs=('spec.md#AC-04',))
        last = task('T4', blockers=('T1', 'T2'), body='[下游证据](absent.md)')
        edge = ('T1', 'T4')
        for before, after, edges, gap_line in [
            ('["T1", "T2"]', '["T2"]', [], None),
            ('blocked_by: []', 'blocked_by: ["T4"]', [edge, ('T4', 'T1')], 7),
            ('["T1", "T2"]', '["T1", "T2", "T4"]', [edge, ('T4', 'T4')], 23),
            ('["T1", "T2"]', '["T1", "T999"]', [edge], 23),
            ('["T1", "T2"]', '["T1", "../unknown/tasks.md#T1"]', [edge], 23),
            ('#rule-check', '#rule-bad', [edge], 24),
            ('acs: []', 'acs: ["spec.md#AC-00"]', [edge], 25),
            ('questions: []', 'questions: [["spec.md#rule-check","spec.md#bad"]]', [edge], 26),
        ]:
            with self.subTest(after=after):
                text = (first.replace(before, after, 1) + last if gap_line == 7
                        else first + last.replace(before, after))
                self.write(LISTING, text)
                data = self.context('--ac', 'AC-03')
                impact = data['impact']
                self.assertCountEqual([(e['from']['id'], e['to']['id']) for e in impact['edges']],
                                      edges)
                self.assertEqual([d['id'] for d in impact['downstream']], ['T4'] if edges else [])
                self.assertNotIn('下游证据', json.dumps(data, ensure_ascii=False))
                self.assertEqual([(g['path'], g['line']) for g in data['gaps']],
                                 [(LISTING, gap_line)] if gap_line else [])
                if gap_line is None:
                    other = self.context('--ac', 'AC-04')
                    self.assertEqual([d['id'] for d in other['impact']['downstream']], ['T4'])
                elif gap_line == 24:
                    self.assertTrue(self.context('--ac', 'AC-03', impact=False)['complete'])

    def test_retired_dependency_reports_conflict_without_erasing_endpoints(self):
        self.write(LISTING, HEADER + task('T1') + task('T2', state='retired', blockers=('T1',))
                   + task('T3', blockers=('T2',), state='pending'))
        data = self.context('--task', 'T1')
        self.assertEqual([(d['id'], d['state']) for d in data['impact']['downstream']],
                         [('T2', 'retired'), ('T3', 'pending')])
        self.assertEqual([g['line'] for g in data['gaps']], [23])


class FileTableTests(ImpactProject):
    def expression_table(self, ids, cells, *, original=False, mixed=False):
        header = '文件 | AC / 核对依据' if mixed else '文件 | AC' if original else '仓内位置 | 范围 | 对应验收'
        table = '| ' + header + ' |\n|' + ' --- |' * (header.count('|') + 1) + '\n'
        note = '' if original or mixed else ' 范例 |'
        table += ''.join(f'| row-{i} |{note} {cell} |\n' for i, cell in enumerate(cells))
        text = SPEC.partition('| ID |')[0].replace(FILES, table) + '| ID | 条件 |\n| --- | --- |\n'
        self.write(SOURCE, text + ''.join(f'| {ident} | 验证 |\n' for ident in ids))

    def test_letter_series_and_ranges_use_every_member_without_changing_the_cell(self):
        ids = [f'AC-L{i}' for i in range(1, 14)] + [f'AC-C{i:02}' for i in range(1, 9)]
        cells = ['AC-L1～L12', 'AC-L1～L4、L9～L12', 'AC-C01～03、07',
                 'AC-L9–11', 'AC-L4、L10、AC-L12', 'AC-L1～L4']
        for original in (True, False):
            self.expression_table(ids, cells, original=original)
            for ident, indexes in [('AC-L1', [0, 1, 5]), ('AC-L4', [0, 1, 4, 5]),
                                   ('AC-L8', [0]), ('AC-L10', [0, 1, 3, 4]),
                                   ('AC-L12', [0, 1, 4]), ('AC-L13', []),
                                   ('AC-C02', [2]), ('AC-C04', []), ('AC-C07', [2])]:
                with self.subTest(ident=ident, original=original):
                    data = self.context('--ac', ident)
                    self.assertTrue(data['complete'], data['gaps'])
                    self.assertEqual([(r['line'], r['ac_cell'], r['acs'], r['association'])
                                      for r in data['impact']['files']],
                                     [(13 + i, cells[i], [ident], 'grouped') for i in indexes])

    def test_numeric_ranges_mix_delimiters_and_cross_unpadded_widths(self):
        ids = [f'AC-{i:02}' for i in range(1, 10)] + ['AC-7', 'AC-8', 'AC-9', 'AC-10']
        self.expression_table(ids, ['AC-01 至 05、08', 'AC-01～03、AC-05 至 07',
                                    '01至08', 'AC-7 至 AC-10', 'AC-05'])
        for ident, expected in [('AC-01', [13, 14, 15]), ('AC-04', [13, 15]),
                                ('AC-05', [13, 14, 15, 17]), ('AC-07', [14, 15]),
                                ('AC-08', [13, 15]), ('AC-09', []),
                                ('AC-7', [16]), ('AC-9', [16]), ('AC-10', [16])]:
            with self.subTest(ident=ident):
                data = self.context('--ac', ident)
                self.assertTrue(data['complete'], data['gaps'])
                self.assertEqual([r['line'] for r in data['impact']['files']], expected)

    def test_shorthand_cannot_redirect_an_existing_or_ambiguous_association(self):
        ids = ['AC-C01', 'AC-C02', 'AC-02', 'AC-L1', 'AC-L2', 'L2', 'P01', 'P04', 'AC-04']
        cells = ['AC-C01、02', 'AC-L1、L2', 'P01、04', 'P01、AC-04']
        for original in (True, False):
            self.expression_table(ids, cells, original=original)
            for ident in ids:
                with self.subTest(original=original, ident=ident):
                    data = self.context('--ac', ident)
                    expected = [16] if ident in ('P01', 'AC-04') else []
                    if original:
                        for i, pair in enumerate([('AC-C01', 'AC-02'), ('AC-L1', 'L2'),
                                                  ('P01', 'AC-04')]):
                            if ident in pair:
                                expected.insert(0, 13 + i)
                    self.assertEqual([r['line'] for r in data['impact']['files']], expected)
                    self.assertEqual([g['line'] for g in data['gaps']],
                                     [] if original else [13, 14, 15])

    def test_bad_series_members_and_extreme_ranges_are_never_partially_accepted(self):
        ids = ['AC-L1', 'AC-L2', 'AC-L4', 'AC-L5', 'AC-L5', 'AC-L6', 'AC-M1',
               'AC-01', 'AC-03', 'AC-08', 'AC-9', 'AC-1', 'AC-3']
        bad = ['L2', 'AC-L1、L3', 'AC-L1～L4', 'AC-L1、AC-M1、L2',
               'AC-L1、3', 'AC-L1、L5', 'AC-L4～L6', 'AC-L1～M1',
               'AC-L1～L1', 'AC-L2 至 L1', 'AC-L1至L2～L4', '01 至 03',
               '1 至 03', 'AC-08–9', 'AC-L1、', '、AC-L1', 'ac-l4', 'AC-０１',
               'AC-L1～L' + '9' * 6000, 'AC-1至9999999999999999999999',
               '全部', '核对', '收尾核对', 'AC-L1~L2', 'AC-L1/L2', '[AC-L1](a.md)',
               'AC-L1、Q1', 'AC-01、rule-test', 'D01、AC-01', '—', 'AC-L1 的核对依据']
        self.expression_table(ids, ['AC-L1'] + bad)
        for ident in ('AC-L1', 'AC-01', 'AC-3', 'AC-L2'):
            data = self.context('--ac', ident)
            self.assertEqual([r['line'] for r in data['impact']['files']],
                             [13] if ident == 'AC-L1' else [])
            self.assertEqual([(g['code'], g['line']) for g in data['gaps']],
                             [('file_table', 14 + i) for i in range(len(bad))])

    def test_full_ids_are_not_excluded_by_name_and_surplus_columns_are_rejected(self):
        ids = ['AC-01', 'Q1', 'D01', 'rule-test', 'ac-l4', 'P01', 'P02', 'P03']
        cells = ['Q1、AC-01', 'D01、AC-01', 'AC-01、rule-test', 'ac-l4', 'P01–P03']
        for original in (True, False):
            self.expression_table(ids, cells, original=original)
            for ident, lines in [('AC-01', [13, 14, 15]), ('Q1', [13]), ('D01', [14]),
                                 ('rule-test', [15]), ('ac-l4', [16]), ('P02', [17])]:
                result = self.context('--ac', ident)
                self.assertTrue(result['complete'], result['gaps'])
                self.assertEqual([r['line'] for r in result['impact']['files']], lines)
        table = '''| 文件 | 变更 | 验收 |
| --- | --- | --- |
| a | 改 | 03 |
| b | 改 | 03 | 多余 |
| c | 03 |
|   | 改 | 03 |
'''
        self.write(SOURCE, SPEC.replace(FILES, table))
        data = self.context('--ac', 'AC-03')
        self.assertEqual([r['line'] for r in data['impact']['files']], [13])
        self.assertEqual([g['line'] for g in data['gaps']], [14, 15, 16])

    def test_comparison_suffix_requires_a_single_full_id_in_the_original_mixed_column(self):
        good = 'AC-01（对照）'
        bad = ['01（对照）', 'AC-01 （对照）', 'AC-01（说明）', 'AC-01、AC-02（对照）',
               'AC-01至02（对照）', good + '（对照）', good + '的核对依据',
               'AC-01的核对依据（对照）', 'P01（对照）']
        for options in ({'mixed': True}, {'original': True}, {}):
            self.expression_table(['AC-01', 'AC-02', 'P01'], [good] + bad, **options)
            for ident in ('AC-01', 'AC-02'):
                data = self.context('--ac', ident)
                self.assertEqual([(r['ac_cell'], r['association']) for r in data['impact']['files']],
                                 [(good, 'single')] if options.get('mixed') and ident == 'AC-01' else [])
                self.assertEqual([g['line'] for g in data['gaps']],
                                 list(range(14 if options.get('mixed') else 13, 14 + len(bad))))

    def test_alternate_columns_are_selected_by_the_whole_header(self):
        # Only the intended column contains the target. Do not infer sync from
        # similarly named columns, or treat an arbitrary description as an ID.
        headers = [
            *[f'文件 | 描述 | {name}' for name in
              ('验收', '对应验收', '判据', '关联判据', '规则或验收', '保留项或验收')],
            '文件 | 操作及保持项 | 验收 | 状态',
            '文件 | 修改范围与保持项 | 依据 | 同步',
            '文件 | 基线 | 操作 | 范围 | 规则 / AC',
            *[f'{first} | 此次变更 | 验收' for first in
              ('文件及依据', '文件及定位', '文件与基线', '文件和范围', '文件或已有入口',
               '仓库相对路径或模块', '模块与文件范围', '涉及位置', '影响位置', '位置及操作')],
            '文件和原有职责 | 变化 | 对应检查',
            '仓内位置 | 备注 | 覆盖', '仓内位置 | 操作 | 对应验收',
            *[f'位置 | {name} | 验收' for name in
              ('本次职责与边界', '本次操作及职责', '影响和边界')],
            '位置 | 改动及保留项 | 检查', '位置 | 变更与保持项 | AC | 状态',
            '路径 | 动作与保留项 | 验收 | 状态',
            '项目根相对路径 | 基线与操作 | 目标与保持项 | 场景 | 同步',
            '项目根相对路径 | 操作与边界 | 核对 | 状态',
            '老版代码 | 保留什么 | 待改或重写 | 对应验收',
        ]
        tables = []
        expected = []
        for n, header in enumerate(headers):
            width = header.count('|') + 1
            values = [f'模块 {n}、文档'] + ['AC-02'] * (width - 1)
            values[-2 if header.endswith((' | 同步', ' | 状态')) else -1] = 'AC-03'
            raw = '| ' + ' | '.join(values) + ' |'
            tables.append(f'| {header} |\n|' + ' --- |' * width + '\n' + raw + '\n')
            expected.append(dict(path=SOURCE, table_line=11 + n * 4, line=13 + n * 4,
                                 file=values[0], ac_cell='AC-03', acs=['AC-03'], sync=None,
                                 raw=raw, association='single'))
        self.write(SOURCE, SPEC.replace(FILES, '\n'.join(tables)))
        data = self.context('--ac', 'AC-03')
        self.assertEqual(data['scope']['file_table'], 'recognized')
        self.assertEqual(data['impact']['files'], expected)
        self.assertEqual(self.context('--ac', 'AC-02')['impact']['files'], [])

    def test_unrecognized_tables_keep_one_gap_and_cannot_override_original_columns(self):
        bad = [
            '位置 | 原字节 | 改成 | 作用', '模块、旧场景 | 本次改动与保留项 | 验收',
            '文件 | 基线与操作 | 范围和核对依据 | 同步结果', '文件 | 同步范围与旧场景去向',
            '主规格 / 规则锚点 | 操作 | 验收', '范围 | 操作 | 验收',
            '位置 | 影响和边界（三选一） | 验收', '文件 | 操作及保持项 | 验收 | 同步',
            '路径 | 验收 | 动作与保留项 | 状态', '文件 | 基线 | 范围 | 操作 | 规则 / AC',
            '文件 | 描述 | 验收 | 多余', '文件 | 描述 | ac', '位置 | AC | AC',
            '文件 | 验收 | AC | AC / 核对依据', '仓内位置 | AC / 核对依据 | 覆盖',
            *[f'文件 | {desc} | 验收' for desc in
              ('', '文件及读取基线', '文件和范围', '场景', '验收', '状态', '同步', '同步结果')],
        ]
        tables = []
        for header in bad:
            width = header.count('|') + 1
            tables.append(f'| {header} |\n|' + ' --- |' * width + '\n| a |' +
                          ' AC-03 |' * (width - 1) + '\n')
        tables.append('| 文件 | 变更 | 验收 |\n| --- | --- |\n| a | 改 | 03 |\n')
        valid = '''| 文件 | 验收 | AC |
| --- | --- | --- |
| first | 02 | 03 |
| bad | 03 | 未定 |

| 仓内位置 | 计划 | 对应验收 |
| --- | --- | --- |
| second | 操作 | 03 |
'''
        self.write(SOURCE, SPEC.replace(FILES, '\n'.join(tables + [valid])))
        data = self.context('--ac', 'AC-03')
        self.assertEqual([r['file'] for r in data['impact']['files']], ['first', 'second'])
        self.assertEqual(data['scope']['file_table'], 'needs_review')
        self.assertIn(SOURCE, data['review_paths'])
        self.assertEqual([(g['path'], g['code'], g['line']) for g in data['gaps']],
                         [(SOURCE, 'file_table', 11 + n * 4) for n in range(len(tables))] +
                         [(SOURCE, 'file_table', 14 + len(tables) * 4)])
        self.assertEqual(self.context('--ac', 'AC-02')['impact']['files'], [])

    def test_alternate_header_in_legacy_source_uses_only_visible_rows_in_the_section(self):
        cells = ['AC-01', '01～05', 'AC-03、AC-04', 'AC-01～AC-05', 'AC-03',
                 'AC-02～AC-05', 'AC-02～AC-05', 'AC-02、AC-03', '01～05']
        table = ('| 文件 | 目标 | 判据 |\n| --- | --- | --- |\n' +
                 ''.join(f'| {i}.md | 修改 | {v} |\n' for i, v in enumerate(cells)))
        hidden = '~~~\n' + table + '~~~\n<!--\n' + table + '-->\n' + ''.join(
            '    ' + row + '\n' for row in table.splitlines())
        source = SPEC.replace(FILES, hidden + '\n### Nested\n\n' + table) + '\n' + table
        target = A + '/proposal.md'
        (self.root / SOURCE).rename(self.root / target)
        self.write(target, source)
        self.write(LISTING, HEADER.replace('format:', 'legacy_spec: proposal.md\nformat:') +
                   task('T1', acs=('proposal.md#AC-03',)))
        data = self.context('--ac', 'AC-03')
        start = source.splitlines().index('### Nested') + 3
        self.assertEqual(data['scope']['file_table'], 'recognized')
        self.assertEqual([(r['path'], r['table_line'], r['line'], r['association'])
                          for r in data['impact']['files']],
                         [(target, start, start + 2 + i, 'single' if i == 4 else 'grouped')
                          for i in range(1, 9)])
        self.context('--task', 'T1')
        self.context('--rule', 'rule-check')
        self.context('--ac', 'AC-03', impact=False)

    def test_file_row_does_not_define_an_acceptance_id(self):
        table = '| 文件 | 动作 | 验收 |\n| --- | --- | --- |\n| a | 更新 | AC-03 |\n'
        spec = SPEC.replace(FILES, table)
        self.write(SOURCE, spec.replace('| ID |', '| 编号 |'))
        result = subprocess.run(
            [sys.executable, '-B', str(CLI), 'index', 'context', '--root', str(self.root),
             '--read-only', '--json', '--patch', A, '--ac', 'AC-03', '--impact'],
            capture_output=True, text=True, encoding='utf-8')
        self.assertEqual(result.returncode, 4)
        self.assertEqual(json.loads(result.stdout)['error']['code'], 'SOURCE_UNAVAILABLE')
        self.write(SOURCE, spec)
        self.assertEqual([r['file'] for r in self.context('--ac', 'AC-03')['impact']['files']],
                         ['a'])

    def test_mixed_basis_column_keeps_exact_associations_and_explicit_non_links(self):
        table = '''| 文件 / 规则或章节 | AC / 核对依据 | 同步结果 |
| --- | --- | --- |
| 目录 | AC-01～AC-02、AC-04 | 已做 |
| 资料 | AC-01、AC-03 的核对依据 | 只读 |
| 补充 | 03的核对依据 | 复核 |
| 导航 | — | 已同步 |
'''
        self.write(SOURCE, SPEC.replace(FILES, table))
        for ident, expected in [
                ('AC-01', [(13, 'grouped'), (14, 'grouped')]),
                ('AC-03', [(14, 'grouped'), (15, 'single')]),
                ('AC-05', [])]:
            with self.subTest(ident=ident):
                data = self.context('--ac', ident)
                self.assertTrue(data['complete'], data['gaps'])
                self.assertEqual(data['scope']['file_table'], 'recognized')
                self.assertEqual([(r['line'], r['association']) for r in data['impact']['files']],
                                 expected)
                for record in data['impact']['files']:
                    raw = table.splitlines()[record['line'] - 11]
                    self.assertEqual(record['raw'], raw)
                    self.assertEqual([record['file'], record['ac_cell'], record['sync']],
                                     raw.strip('| ').split(' | '))

    def test_fullwidth_ranges_match_every_member_and_preserve_the_cell(self):
        cell = 'AC-01 ～ 03、AC-05'
        table = f'''| 文件 | AC | 同步结果 |
| --- | --- | --- |
| one | {cell} | 保持 |
'''
        self.write(SOURCE, SPEC.replace(FILES, table))
        for ident in ['AC-01', 'AC-02', 'AC-03', 'AC-04', 'AC-05']:
            with self.subTest(ident=ident):
                data = self.context('--ac', ident)
                self.assertTrue(data['complete'], data['gaps'])
                self.assertEqual(data['scope']['file_table'], 'recognized')
                rows = data['impact']['files']
                self.assertEqual([(r['file'], r['association'], r['ac_cell'], r['line'],
                                   r['acs'], r['sync'], r['raw']) for r in rows],
                                 [] if ident == 'AC-04' else [
                                     ('one', 'grouped', cell, 13, [ident], '保持', table.splitlines()[2])])

    def test_trailing_directory_separator_preserves_following_file_associations(self):
        self.write(SOURCE, SPEC.replace('`one.py`', r'`src\`'))
        data = self.context('--ac', 'AC-03')
        self.assertTrue(data['complete'], data['gaps'])
        self.assertEqual([f['file'] for f in data['impact']['files']], ['`two.md`', '`three`'])

    def test_second_visible_h2_includes_subsections_and_stops_at_peer_or_parent(self):
        for replacement in ['## Any Title', '## 2. Renamed', '## Files\n### Subsection',
                            ' ## Fake\n  ## Fake\n   ## Fake\n## Files',
                            '~~~\n## Fake\n' + FILES + '~~~\n## Files',
                            '<!--\n## Fake\n' + FILES + '-->\n## Files']:
            with self.subTest(replacement=replacement):
                spec = SPEC.replace('## 2. Files', replacement)
                self.write(SOURCE, spec)
                data = self.context('--ac', 'AC-03')
                self.assertTrue(data['complete'], data['gaps'])
                self.assertEqual(data['scope']['file_table'], 'recognized')
                rows = data['impact']['files']
                table = spec[:spec.rindex(FILES)].count('\n') + 1
                self.assertEqual([(r['path'], r['table_line'], r['line'], r['association'],
                                   r['file'], r['ac_cell'], r['sync']) for r in rows], [
                    (SOURCE, table, table + 3, 'single', '`two.md`', '03', '待同步'),
                    (SOURCE, table, table + 4, 'grouped', '`three`', 'AC-01、AC-03–AC-05', '保持')])
        for end in ['## Other', '# Next']:
            self.write(SOURCE, SPEC.replace(FILES, end + '\n' + FILES))
            self.assertEqual(self.context('--ac', 'AC-03')['scope']['file_table'], 'absent')

    def test_absent_and_recognized_without_hit_are_distinct(self):
        for spec, state in [
                (SPEC.replace('## 2. Files', '').replace('## 3.', '# 3.').replace('## Decisions', ''),
                 'absent'),
                (SPEC.replace(FILES, ''), 'absent'),
                (SPEC.replace(FILES, '<!--\n' + FILES + '-->'), 'absent'),
                (SPEC.replace(FILES, '~~~\n' + FILES + '~~~'), 'absent'),
                (SPEC.replace(FILES, '\n'.join(FILES.splitlines()[:3])), 'recognized')]:
            with self.subTest(state=state):
                self.write(SOURCE, spec)
                data = self.context('--ac', 'AC-03')
                self.assertEqual(data['scope']['file_table'], state)
                self.assertEqual(data['impact']['files'], [])
                self.assertTrue(data['complete'], data['gaps'])

    def test_all_supported_headers_and_template_mixed_column(self):
        for header in ['文件', '文件及读取基线', '文件 / 规则或章节']:
            self.write(SOURCE, SPEC.replace('| 文件 |', f'| {header} |'))
            self.assertEqual(self.context('--ac', 'AC-03')['scope']['file_table'], 'recognized')
        table = '''| 文件 / 规则或章节 | AC / 核对依据 |
| --- | --- |
| two | IC-01, IC-03 |
| one | IC-03 |
'''
        self.write(SOURCE, SPEC.replace(FILES, table).replace(CLOSURE, '').replace('AC-', 'IC-'))
        for ident, expected in [('IC-03', ['one']), ('IC-01', [])]:
            with self.subTest(ident=ident):
                data = self.context('--ac', ident)
                self.assertEqual(data['scope']['file_table'], 'needs_review')
                self.assertEqual([r['file'] for r in data['impact']['files']], expected)
                self.assertEqual([g['line'] for g in data['gaps']], [13])

    def test_invalid_headers_do_not_hide_other_tables(self):
        for header in ['制品 | AC', '文件 | 条件', '文件 | AC | AC / 核对依据',
                       '文件 | AC | AC', '文件 | AC / 核对依据 | AC / 核对依据']:
            with self.subTest(header=header):
                table = '| ' + header + ' |\n|' + ' --- |' * (header.count('|') + 1) + '\n'
                self.write(SOURCE, SPEC.replace(FILES, table + '\n' + FILES))
                data = self.context('--ac', 'AC-03')
                self.assertEqual(data['scope']['file_table'], 'needs_review')
                self.assertEqual(len(data['impact']['files']), 2)
                self.assertEqual([(g['line'], g['path']) for g in data['gaps']], [(11, SOURCE)])
                self.assertIn(SOURCE, data['review_paths'])

    def test_no_partial_guesses_for_bad_width_missing_members_or_invalid_id(self):
        table = '''| 文件 | AC |
| --- | --- |
| good | 03 |
| missing | 03–05 |
| unknown | 30 |
| reversed | 03–01 |
| unequal | 03–5 |
| mixed | AC-03–IC-05 |
| note | 03（说明） |
| extra | 03 | more |
| invalid | 03、30 |
| huge | 03–9999999999999999999999999999 |
| empty | |
'''
        spec = SPEC.replace(FILES, table).replace(CLOSURE, '').replace('AC-04', 'IC-05')
        self.write(SOURCE, spec)
        data = self.context('--ac', 'AC-03')
        self.assertEqual(data['scope']['file_table'], 'needs_review')
        self.assertEqual([r['file'] for r in data['impact']['files']], ['good'])
        self.assertEqual([g['line'] for g in data['gaps']], list(range(14, 24)))

    def test_invalid_basis_or_range_cannot_hide_a_gap_or_claim_an_ac(self):
        bad = ['03～05', 'AC-03～IC-05', '03～5', '03～01', '03～03', '03～05–06',
               '03、30 的核对依据', '03,05 的核对依据', '03 说明', '03 的核对依据之一',
               '03的核对依据的核对依据', '的核对依据', '—、03', '— 的核对依据', '']
        table = '| 文件 | AC / 核对依据 |\n| --- | --- |\n| good | 03 |\n'
        table += ''.join(f'| bad | {cell} |\n' for cell in bad)
        spec = SPEC.replace(FILES, table).replace(CLOSURE, '').replace('AC-04', 'IC-04')
        self.write(SOURCE, spec)
        data = self.context('--ac', 'AC-03')
        self.assertEqual(data['scope']['file_table'], 'needs_review')
        self.assertEqual([r['file'] for r in data['impact']['files']], ['good'])
        self.assertEqual([(g['code'], g['line']) for g in data['gaps']],
                         [('file_table', n) for n in range(14, 14 + len(bad))])

    def test_mixed_column_exceptions_do_not_change_plain_ac_or_closure(self):
        table = '''| 文件 | AC |
| --- | --- |
| docs | 03 的核对依据 |
| map | — |
'''
        closure = CLOSURE.splitlines()[:4]
        for cell in ['01～03', '03 的核对依据', '—']:
            closure.append(f'| returns | current-v1 | [审核](../../spec.md#audit-v1) | {cell} |')
        spec = SPEC.replace(FILES, table).replace(CLOSURE, '\n'.join(closure) + '\n')
        self.write(SOURCE, spec)
        data = self.context('--ac', 'AC-03')
        self.assertEqual(data['impact']['files'], [])
        self.assertEqual(data['closure'], [])
        self.assertEqual(data['scope']['file_table'], 'needs_review')
        last = len(spec.splitlines())
        self.assertEqual([(g['code'], g['line']) for g in data['gaps']],
                         [('file_table', 13), ('file_table', 14)] +
                         [('closure_table', n) for n in range(last - 2, last + 1)])

    def test_associated_files_are_not_opened(self):
        target = self.write(A + '/two.md', 'irrelevant')
        self.write('two.md', 'irrelevant')
        alt = '| 仓内位置 | 说明 | 覆盖 |\n| --- | --- | --- |\n| [目标](two.md) | 改 | 01 至 03 |\n'
        self.write(SOURCE, SPEC.replace(FILES, FILES + '\n' + alt))
        self.write(LISTING, HEADER + task('T1', acs=['spec.md#AC-03']))
        env = self.instrument('''
def observe(event, args):
    if event == 'open' and str(args[0]).endswith('two.md'):
        raise SystemExit("file table must not trigger I/O")
sys.addaudithook(observe)
''', observer=False)
        data = self.context('--ac', 'AC-03', env=env)
        self.assertTrue(data['complete'])
        self.assertEqual(data['impact']['files'][-1]['file'], '[目标](two.md)')
        self.context('--ac', 'AC-03', env=env, impact=False)
        self.context('--task', 'T1', env=env)
        self.context('--rule', 'rule-check', env=env)
        target.write_text('changed', encoding='utf-8')
        self.assertEqual(data, self.context('--ac', 'AC-03', env=env))


class ClosureTests(ImpactProject):
    def test_expanded_file_syntax_does_not_change_historical_records(self):
        cells = ['AC-01至03', '01～03', 'AC-L1、L2', 'AC-L1～L2', 'AC-01（对照）', 'AC-9–AC-10']
        files = '| 文件 | AC / 核对依据 |\n| --- | --- |\n'
        files += ''.join(f'| a | {cell} |\n' for cell in cells)
        closure = CLOSURE.partition('| returns')[0]
        for cell in cells + ['01–03']:
            closure += f'| returns | current-v1 | [规则](../../spec.md#rule-credit) | {cell} |\n'
        spec = SPEC.replace(FILES, files).replace(CLOSURE, closure)
        spec = spec.replace('| AC-05 | E |', '| AC-05 | E |\n| AC-L1 | F |\n| AC-L2 | G |\n'
                                             '| AC-9 | H |\n| AC-10 | I |')
        self.write(SOURCE, spec)
        data = self.context('--ac', 'AC-01')
        self.assertEqual(data['scope']['file_table'], 'recognized')
        self.assertEqual([r['ac_cell'] for r in data['impact']['files']], [cells[i] for i in (0, 1, 4)])
        self.assertEqual([r['ac_cell'] for r in data['closure']], ['01–03'])
        last = len(spec.splitlines())
        self.assertEqual([(g['code'], g['line']) for g in data['gaps']],
                         [('closure_table', n) for n in range(last - len(cells), last)])

    def test_current_address_collisions_block_direct_tasks_and_historical_targets(self):
        self.write(LISTING, HEADER + task('T1', rules=('../../spec.md#audit-v1',),
                                          acs=('spec.md#AC-03',)) + task('T2', blockers=('T1',)))
        for prefix, indent in [('class="old" ', 0), ('', 1), ('', 2), ('', 3)]:
            with self.subTest(prefix=prefix, indent=indent):
                main = CURRENT_RULES.replace('id="audit-v1"', prefix + 'id="audit-v1"')
                self.write(MAIN, main + '\n' + ' ' * indent + '### Audit v1\n')
                self.assertEqual(self.search('--id', 'audit-v1')['total'], 1)
                bad = subprocess.run([sys.executable, '-B', str(CLI), 'index', 'context',
                                      '--root', str(self.root), '--spec', MAIN, '--rule', 'audit-v1',
                                      '--read-only', '--json'], capture_output=True)
                self.assertEqual(bad.returncode, 4)
                self.assertEqual(json.loads(bad.stdout)['error']['path'], MAIN)
                rev = self.context('--rule', 'rule-refund-audit', patch=None)
                self.assertEqual(rev['direct'], [])
                self.assertEqual(rev['impact']['downstream'], [])
                self.assertEqual([g['code'] for g in rev['gaps']], ['invalid_reference'])
                fwd = self.context('--task', 'T1')
                self.assertIsNone(fwd['references'][0]['target'])
                self.assertEqual(fwd['closure'], self.context('--ac', 'AC-03')['closure'])
                row, = fwd['closure']
                self.assertIsNone(row['rules'][0]['current'])
                self.assertEqual(row['rules'][1]['current']['id'], 'rule-credit')
                self.assertCountEqual([g['code'] for g in fwd['gaps']],
                                      ['invalid_reference', 'closure_rule'])

    def test_balanced_link_labels_keep_both_closure_rules_and_report_a_bad_one(self):
        self.write(LISTING, HEADER + task('T1', acs=('spec.md#AC-03',)))
        spec = SPEC.replace('[审核](../../spec.md#audit-v1)', '[原始规则 [1]](../../spec.md#audit-v1)')
        for indent, missing in [(0, False), (2, False), (0, True)]:
            with self.subTest(indent=indent, missing=missing):
                source = spec.replace('### Closure', ' ' * indent + '### Closure')
                self.write(SOURCE, source.replace('#audit-v1', '#missing') if missing else source)
                for selector in (('--ac', 'AC-03'), ('--task', 'T1')):
                    data = self.context(*selector)
                    self.assertEqual(len(data['closure']), 1)
                    row, = data['closure']
                    self.assertEqual([r['label'] for r in row['rules']], ['原始规则 [1]', '退回'])
                    self.assertEqual([(r['current'] or {}).get('id') for r in row['rules']],
                                     [None if missing else 'rule-refund-audit', 'rule-credit'])
                    self.assertEqual([g['code'] for g in data['gaps']],
                                     ['closure_rule'] if missing else [])

    def test_current_alias_colliding_with_heading_keeps_only_the_other_rule(self):
        self.write(MAIN, CURRENT_RULES + '\n### Audit v1\n')
        self.write(LISTING, HEADER + task('T1', acs=('spec.md#AC-03',)))
        for selector in (('--task', 'T1'), ('--ac', 'AC-03')):
            data = self.context(*selector)
            row, = data['closure']
            alias, other = row['rules']
            self.assertEqual(alias['link'], '../../spec.md#audit-v1')
            self.assertIsNone(alias['current'])
            self.assertEqual(other['current']['id'], 'rule-credit')
            self.assertEqual([(g['path'], g['line']) for g in data['gaps']], [(SOURCE, row['line'])])

    def test_task_deduplicates_rows_and_keeps_all_ac_and_rule_links(self):
        self.write(LISTING, HEADER + task('T1', acs=('spec.md#AC-01', 'spec.md#AC-02',
                                                     'spec.md#AC-03')))
        task_data = self.context('--task', 'T1')
        self.assertTrue(task_data['complete'], task_data['gaps'])
        rows = task_data['closure']
        self.assertEqual([(r['module'], r['version'], r['acs']) for r in rows],
                         [('returns', 'current-v1', ['AC-01', 'AC-02']),
                          ('former', 'current-v2', ['AC-03'])])
        self.assertEqual([r['association'] for r in rows], ['grouped', 'grouped'])
        self.assertTrue(rows[0]['rules'][0]['version_changed'])
        self.assertIn(MAIN, task_data['review_paths'])
        self.assertEqual([(r['link'], r['current']['id'], r['current']['version'],
                           r['version_changed']) for r in rows[1]['rules']], [
            ('../../spec.md#audit-v1', 'rule-refund-audit', 'current-v2', False),
            ('../../spec.md#rule-credit', 'rule-credit', 'current-v2', False)])
        ac = self.context('--ac', 'AC-03', impact=False)
        self.assertEqual(ac['closure'], [rows[1]])
        self.write(MAIN, CURRENT_RULES.replace('current-v2', 'current-v3'))
        changed = self.context('--ac', 'AC-03', impact=False)
        self.assertTrue(changed['complete'])
        self.assertIn(MAIN, changed['review_paths'])
        self.assertNotEqual(ac['snapshot_id'], changed['snapshot_id'])
        self.assertTrue(all(r['version_changed'] for r in changed['closure'][0]['rules']))

    def test_missing_rule_keeps_record_and_other_targets(self):
        self.write(SOURCE, SPEC.replace('#rule-credit', '#moved'))
        data = self.context('--ac', 'AC-03')
        row, = data['closure']
        self.assertEqual(row['module'], 'former')
        self.assertEqual(row['rules'][0]['current']['path'], MAIN)
        self.assertEqual(row['rules'][1]['link'], '../../spec.md#moved')
        self.assertIsNone(row['rules'][1]['current'])
        self.assertEqual([(g['line'], g['path']) for g in data['gaps']], [(row['line'], SOURCE)])
        self.assertEqual(data['scope']['file_table'], 'recognized')

    def test_shared_ids_in_two_registered_patches_keep_separate_history(self):
        self.write(B + '/spec.md', SPEC.replace('former', 'another'))
        self.write(LISTING, HEADER + task('T1', acs=('spec.md#AC-03', '../B/spec.md#AC-03')))
        data = self.context('--task', 'T1')
        self.assertEqual([(r['path'], r['module']) for r in data['closure']],
                         [(SOURCE, 'former'), (B + '/spec.md', 'another')])

    def test_missing_closure_is_optional_but_unsupported_table_needs_review(self):
        for closure, complete in [('', True), ('### Closure\n原文说明', True),
                                  (CLOSURE.replace('实际规则位置', '位置'), False)]:
            with self.subTest(closure=closure):
                self.write(SOURCE, SPEC.replace(CLOSURE, closure))
                data = self.context('--ac', 'AC-03')
                self.assertEqual(data['closure'], [])
                self.assertEqual(data['complete'], complete)
