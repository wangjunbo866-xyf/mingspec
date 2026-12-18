"""Public context queries against portable, disposable project trees."""

import hashlib
import json
import os
import subprocess
import sys
import unittest

if __package__:
    from .test_index_search import CLI, CURRENT, HEADER, MAIN, MODULE, PATCH, SPEC, IndexProject
    from .test_tasks import snapshot, task
else:
    from test_index_search import CLI, CURRENT, HEADER, MAIN, MODULE, PATCH, SPEC, IndexProject
    from test_tasks import snapshot, task


OTHER = MODULE + '/patches/other'
SOURCE = PATCH + '/spec.md'
TASKS = PATCH + '/tasks.md'
GUIDE = HEADER + '\n共同条件。\n'
DOCUMENT = SPEC + '''
## 1. Goal and Scope

本次范围。
### Nested
条件。

## 2. Baseline

## 3. Behavior and Acceptance

<a id="rule-one"></a>
<a name="previous"></a>
### Check Rule

规则一。
#### Exception
例外。
<a id="rule-two"></a>
#### Next Rule
规则二。

### Acceptance

| ID | Result | Method |
| --- | --- | --- |
| AC-1 | 验收 | 查看历史 |
| <a name="row-two"></a> AC-2 | 复核 | 重跑 |

## 4. Design and Test Decisions
取舍。

## 5. Open Questions and Decision Sources
<a id="q1"></a>
判断文字。

下一段。
'''


def number(text, token):
    return text.splitlines().index(token) + 1


class ContextProject(IndexProject):
    def setUp(self):
        super().setUp()
        self.write(SOURCE, DOCUMENT)
        self.write(TASKS, GUIDE + task())

    def run_cli(self, *args, code=0, **kwargs):
        result = subprocess.run([sys.executable, '-B', str(CLI), 'index', 'context', *args],
                                capture_output=True, text=True, encoding='utf-8', **kwargs)
        self.assertEqual(result.returncode, code, (result.stdout[:400], result.stderr))
        return result

    def query(self, *args, patch=PATCH, code=0, **kwargs):
        selector = ('--patch', patch) if patch else ()
        result = self.run_cli('--root', str(self.root), *selector, *args, '--read-only', '--json',
                              code=code, **kwargs)
        self.assertEqual(result.stderr, '')
        data = json.loads(result.stdout)
        if code:
            self.assertEqual(set(data), {'error'})
            self.assertEqual(data['error']['code'], {3: 'SNAPSHOT_CHANGED', 4: 'SOURCE_UNAVAILABLE'}[code])
            return data['error']
        self.assertEqual(set(data), {'snapshot_id', 'fresh', 'complete', 'scope', 'target',
                                     'materials', 'guide', 'references', 'blockers', 'direct',
                                     'evidence', 'closure', 'impact', 'gaps', 'review_paths'})
        self.assertIs(data['fresh'], True)
        self.assertEqual(data['complete'], not data['gaps'])
        self.assertEqual(data['review_paths'], sorted(set(data['review_paths'])))
        return data

    def handoff(self, **kwargs):
        return self.query('--task', 'T1', **kwargs)


class TargetTests(ContextProject):
    def test_windows_directory_at_end_of_code_keeps_later_acceptance_rows(self):
        rows = r'''| AC-18 | 目录 `build\output\` 和 `check` | 预检 |
| AC-19 | 写入 | 复核 |
| AC-20 | 重试 | 复核 |
| AC-21 | 运行 `check` | 对照 |
| AC-22 | 退出 | 复核 |
| AC-23 | 再看 `output` | 记录 |'''
        spec = DOCUMENT.replace('| AC-1 | 验收 | 查看历史 |', rows)
        self.write(SOURCE, spec)
        ids = ['AC-19', 'AC-20', 'AC-21', 'AC-22', 'AC-23']
        self.write(TASKS, GUIDE + task(acs=['spec.md#' + name for name in ids]))
        for name, row in zip(ids, rows.splitlines()[1:]):
            with self.subTest(ac=name):
                data = self.query('--ac', name)
                self.assertTrue(data['complete'], data['gaps'])
                self.assertEqual(data['target']['line'], number(spec, row))
                self.assertEqual(data['materials'][0]['excerpt'], row)
                self.assertEqual([ref['task']['id'] for ref in data['direct']], ['T1'])

    def test_usage_errors_precede_any_root_or_cache_access(self):
        bad = str(self.root / 'missing')
        selector = ('--patch', PATCH, '--task', 'T1')
        for args in [(), ('--task', 'T1'), ('--patch', PATCH), ('--patch', '', '--task', 'T1'),
                     ('--spec', MAIN, '--task', 'T1'), ('--spec', MAIN, '--ac', 'AC-1'),
                     ('--spec', 'C:\\file.md', '--rule', 'rule-one'),
                     ('--patch', '/absolute', '--task', 'T1'), ('--patch', PATCH, '--ac', ' '),
                     (*selector, '--rule', 'rule-one'), (*selector, '--spec', MAIN),
                     (*selector, '--task=T1'), (*selector, '--patch', PATCH), (*selector, '--json'),
                     (*selector, '--root', bad), (*selector, '--impact', '--impact'),
                     (*selector, '--snapshot', ''), (*selector, '--enable-cache'),
                     (*selector, '--scope', 'tasks'), (*selector, '--cache-dir', 'data'),
                     (*selector, '--read-only', '--read-only'), (*selector, 'T1')]:
            with self.subTest(args=args):
                result = self.run_cli('--root', bad, '--json', *args, code=2)
                self.assertEqual(result.stdout, '')
                self.assertIn('usage:', result.stderr)

    def test_exact_id_ownership_shared_legacy_and_independent_change(self):
        ids = ['01', '1', '1.1', 'T1', 'T10']
        (self.root / SOURCE).unlink()
        shared = MODULE + '/patches/common.md'
        self.write(shared, DOCUMENT)
        legacy = HEADER.replace('---\n#', 'legacy_spec: ../common.md\n---\n#')
        for patch in (PATCH, OTHER):
            self.write(patch + '/tasks.md',
                       legacy + ''.join(task(tid, rules=['../common.md#rule-one'], acs=[])
                                        + patch + '\n' for tid in ids))
        for patch in (PATCH, OTHER):
            for tid in ids:
                data = self.query('--task', tid, patch=patch)
                target = data['target']
                self.assertEqual((target['id'], target['patch'], target['spec'], target['legacy']),
                                 (tid, patch, shared, True))
                self.assertIn(patch, data['materials'][0]['excerpt'])
                self.assertEqual(data['references'][0]['target']['patch'], patch)
        for tid in ('t1', '10', '1.0', 'T'):
            self.query('--task', tid, code=4)
        history = MODULE + '/patches/history'
        self.write(history + '/change.md', DOCUMENT.split('---\n')[-1])
        target = self.query('--ac', 'AC-1', patch=history)['target']
        self.assertEqual(target['path'], history + '/change.md')
        self.assertIsNone(target['status'])
        self.assertIsNone(target['revision'])
        self.query('--task', 'T1', patch=history, code=4)
        self.query('--task', 'T1', patch='../other', code=4)
        self.query('--task', 'T1', patch=MODULE, code=4)

    @unittest.skipUnless(os.name == 'posix', 'Requires file symlinks')
    def test_same_file_through_local_link_and_legacy_source_keeps_both_owners(self):
        shared = MODULE + '/shared.md'
        (self.root / SOURCE).rename(self.root / shared)
        (self.root / SOURCE).symlink_to('../../shared.md')
        header = HEADER.replace('format:', 'legacy_spec: ../first/spec.md\nformat:')
        self.write(OTHER + '/tasks.md', header + task(rules=['../first/spec.md#previous'],
                                                     acs=['../first/spec.md#AC-1']))
        for patch, spec in ((PATCH, SOURCE), (OTHER, shared)):
            data = self.query('--task', 'T1', patch=patch)
            self.assertEqual(data['target']['spec'], spec)
            self.assertEqual([(r['target']['patch'], r['target']['path']) for r in data['references']],
                             [(patch, spec), (patch, spec)])
            for selector in (('--ac', 'AC-1'), ('--rule', 'rule-one')):
                selected = self.query(*selector, patch=patch)
                self.assertEqual(selected['target']['patch'], patch)
                self.assertEqual([ref['task']['patch'] for ref in selected['direct']], [PATCH, OTHER])

    def test_task_fields_positions_materials_and_optional_guidance(self):
        data = self.handoff()
        self.assertTrue(data['complete'])
        target = data['target']
        self.assertEqual((target['id'], target['status'], target['revision'], target['module_id']),
                         ('T1', 'ready', 'R2', 'orders.refund'))
        self.assertEqual(target['fields']['rules'], ['spec.md#rule-one'])
        self.assertEqual(target['field_lines'],
                         dict(state=9, blocked_by=10, rules=11, acs=12, questions=13))
        self.assertEqual([m['kind'] for m in data['materials']], ['task', 'rule', 'ac'])
        self.assertEqual([r['line'] for r in data['references']], [11, 12])
        self.assertIn('例外。', data['materials'][1]['excerpt'])
        self.assertNotIn('rule-two', data['materials'][1]['excerpt'])
        ac = data['materials'][2]
        self.assertIsNone(ac['anchor'])
        self.assertEqual(ac['header'], '| ID | Result | Method |')
        self.assertEqual(ac['excerpt'], '| AC-1 | 验收 | 查看历史 |')
        self.assertEqual(data['direct'], [])
        self.assertIsNone(data['impact'])
        self.assertEqual([(g['line'], g['end_line']) for g in data['guide']],
                         [(8, 12), (36, 37), (39, 43), (4, 6)])
        bare = DOCUMENT.replace('1. Goal', 'Goal').replace('4. Design', 'Design').replace('5. Open', 'Open')
        self.write(SOURCE, bare)
        self.assertEqual(len(self.handoff()['guide']), 4)
        self.write(SOURCE, bare.replace('## Design', '## Different Design')
                   + '\n## Goal and Scope\n')
        self.write(TASKS, GUIDE + '# Duplicate\n' + task())
        data = self.handoff()
        self.assertTrue(data['complete'])
        self.assertEqual([g['title'] for g in data['guide']], ['Open Questions and Decision Sources'])
        self.assertEqual(data['review_paths'], [SOURCE, TASKS])

    def test_legacy_table_status_real_anchor_and_false_definitions(self):
        fake = '\n<!--\n' + DOCUMENT + '\n-->\n~~~\n' + DOCUMENT + '\n~~~\n'
        old = DOCUMENT.replace('### Acceptance', '### Checks').replace('| ID |', '| ID / 状态 |')
        old = old.replace('AC-1 |', 'AC-1 / 未核 |').replace('AC-2 |', 'AC-2 / 旧 |')
        self.write(SOURCE, old + fake)
        data = self.query('--ac', 'AC-2')
        self.assertEqual(data['target']['anchor'], 'row-two')
        self.assertIn('AC-2 / 旧', data['materials'][0]['excerpt'])
        self.assertIn('ID / 状态', data['target']['header'])
        self.assertEqual(data['direct'], [])
        self.assertIsNone(self.query('--ac', 'AC-1')['target']['anchor'])
        self.write(SOURCE, DOCUMENT.replace('AC-2', 'AC-1'))
        self.query('--ac', 'AC-1', code=4)
        self.assertEqual(self.handoff()['gaps'][0]['reason'], 'ambiguous')
        self.write(SOURCE, DOCUMENT + '\n<a id="rule-one"></a>\n')
        self.query('--rule', 'rule-one', code=4)
        self.assertFalse(self.handoff()['complete'])

    def test_title_explicit_alias_and_unbound_legacy_fragment_are_distinct(self):
        data = self.query('--rule', 'previous')
        self.assertEqual(data['target']['id'], 'rule-one')
        self.assertEqual(data['direct'][0]['value'], 'spec.md#rule-one')
        self.assertEqual([m['kind'] for m in data['materials']], ['rule', 'task'])
        self.query('--rule', 'check-rule', code=4)
        self.write(TASKS, GUIDE + task(rules=['spec.md#check-rule', 'spec.md#q1']))
        self.assertEqual(self.query('--rule', 'rule-one')['direct'], [])
        title = self.query('--rule', 'check-rule')
        self.assertTrue(title['target']['fragment'])
        self.assertEqual(title['direct'][0]['value'], 'spec.md#check-rule')
        fragment = self.query('--rule', 'q1')['materials'][0]
        self.assertIn('判断文字', fragment['excerpt'])
        self.assertNotIn('下一段', fragment['excerpt'])

    def test_current_alias_uses_search_range_and_related_review_only(self):
        extra = '\n#### Exception\n例外。\n<a id="rule-stop"></a>\n### Stop\n下一条。\n### Loose\n'
        self.write(MAIN, CURRENT + extra)
        base = self.query('--spec', MAIN, '--rule', 'audit-v1', patch=None)
        self.assertEqual(base['target']['version'], 'current-v2')
        self.assertEqual(base['target']['id'], 'rule-refund-audit')
        self.assertEqual(base['review_paths'], [MAIN])
        self.assertIn('例外。', base['materials'][0]['excerpt'])
        self.assertNotIn('rule-stop', base['materials'][0]['excerpt'])
        self.assertEqual(base['guide'], [])
        self.assertEqual(self.handoff()['review_paths'], [])
        self.query('--spec', MAIN, '--rule', 'refund-audit', patch=None, code=4)
        self.write(MAIN, CURRENT + '\n### Audit v1\n')
        self.assertEqual(self.search('--id', 'audit-v1')['total'], 1)
        self.query('--spec', MAIN, '--rule', 'audit-v1', patch=None, code=4)

    def test_bad_row_in_the_requested_acceptance_table_has_an_address(self):
        bad = '| AC-1 | missing last column |'
        text = DOCUMENT.replace('| AC-1 | 验收 | 查看历史 |', '| AC-1 | 验收 | 查看历史 |\n' + bad)
        self.write(SOURCE, text)
        for result in (self.handoff(), self.query('--ac', 'AC-1')):
            self.assertEqual([(g['path'], g['line']) for g in result['gaps']],
                             [(SOURCE, number(text, bad))])
            self.assertIn(SOURCE, result['review_paths'])
        self.write(OTHER + '/spec.md', text)
        self.write(SOURCE, DOCUMENT)
        self.assertTrue(self.handoff()['complete'])

    def test_only_malformed_ac_rows_keep_the_first_known_location_on_failure(self):
        valid = '| AC-1 | 验收 | 查看历史 |'
        line = number(DOCUMENT, valid)
        for rows in ('| AC-1 |', '| AC-1 |\n| AC-1 |',
                     '| <a id="entry"></a> AC-1 | missing |'):
            with self.subTest(rows=rows):
                self.write(SOURCE, DOCUMENT.replace(valid, rows))
                error = self.query('--ac', 'AC-1', code=4)
                self.assertEqual(error['path'], SOURCE)
                self.assertIn(f'第 {line} 行', error['message'])
                self.assertNotIn('第 ', self.query('--ac', 'AC-9', code=4)['message'])
                gaps = [g for g in self.handoff()['gaps'] if g['code'] == 'invalid_acceptance']
                self.assertEqual([g['line'] for g in gaps], [line + n for n in range(len(rows.splitlines()))])

    def test_generated_address_cannot_be_claimed_by_a_different_rule_block(self):
        self.write(TASKS, GUIDE + task(rules=['spec.md#check-rule'], acs=[])
                   + task('T4', blockers=['T1'], rules=['spec.md#rule-two'], acs=[]))
        for alias in ('<a class="old" id="check-rule"></a>',
                      '<a name="check-rule" class="old"></a>'):
            with self.subTest(alias=alias):
                self.write(SOURCE, DOCUMENT + '\n<a id="rule-shadow"></a>\n' + alias + '\n### Shadow\n')
                self.query('--rule', 'check-rule', code=4)
                fwd = self.handoff()
                self.assertIsNone(fwd['references'][0]['target'])
                self.assertEqual(fwd['gaps'][0]['reason'], 'ambiguous')
                rev = self.query('--rule', 'rule-shadow', '--impact')
                self.assertEqual(rev['direct'], [])
                self.assertEqual(rev['impact']['downstream'], [])
                self.assertEqual(rev['impact']['edges'], [])
                self.assertEqual([(g['code'], g['line']) for g in rev['gaps']],
                                 [('invalid_reference', 11)])

    def test_ambiguous_alias_does_not_create_a_direct_reference_or_hide_the_gap(self):
        self.write(SOURCE, DOCUMENT + '\n<a id="previous"></a>\n重复别名。\n')
        self.write(TASKS, GUIDE + task(rules=['spec.md#previous'], acs=[]))
        self.query('--rule', 'previous', code=4)
        data = self.query('--rule', 'rule-one', '--impact')
        self.assertEqual(data['direct'], [])
        self.assertEqual(data['impact']['downstream'], [])
        self.assertEqual([(g['field'], g['line'], g['value']) for g in data['gaps']],
                         [('rules', 11, 'spec.md#previous')])
        self.assertEqual(self.handoff()['gaps'][0]['reason'], 'ambiguous')

    def test_two_distinct_headings_with_the_same_primary_id_keep_unique_aliases(self):
        self.write(SOURCE, DOCUMENT.replace('<a id="rule-two"></a>',
                                            '<a id="rule-one"></a>\n<a id="prior-two"></a>'))
        self.write(TASKS, GUIDE + task(rules=['spec.md#previous', 'spec.md#prior-two'], acs=[]))
        self.query('--rule', 'rule-one', code=4)
        data = self.handoff()
        self.assertTrue(data['complete'])
        self.assertEqual([(m['anchor'], m['line']) for m in data['materials'][1:]],
                         [('previous', 20), ('prior-two', 27)])
        for name in ('previous', 'prior-two'):
            direct = self.query('--rule', name)['direct']
            self.assertEqual([r['value'] for r in direct], ['spec.md#' + name])

    def test_old_heading_target_stops_before_the_next_rule_anchor(self):
        self.write(TASKS, GUIDE + task(rules=['spec.md#exception'], acs=[]))
        selected = self.query('--rule', 'exception')
        self.assertTrue(selected['target']['fragment'])
        self.assertEqual(selected['materials'][0]['excerpt'], '#### Exception\n例外。')
        self.assertEqual(selected['direct'][0]['value'], 'spec.md#exception')

    def test_loose_question_is_not_a_rule_even_when_its_name_starts_with_rule(self):
        self.write(SOURCE, DOCUMENT.replace('id="q1"', 'id="rule-question"'))
        value = 'spec.md#rule-question'
        self.write(TASKS, GUIDE + task(rules=[], acs=[], questions=[[value, value]]))
        self.query('--rule', 'rule-question', code=4)
        self.assertTrue(self.handoff()['complete'])
        self.write(TASKS, GUIDE + task(rules=[value], questions=[[value, value]]))
        selected = self.query('--rule', 'rule-question')
        self.assertTrue(selected['target']['fragment'])
        self.assertEqual([r['field'] for r in selected['direct']], ['rules'])

    @unittest.skipUnless(os.name == 'posix', 'Requires symbolic links')
    def test_unreadable_declarations_never_start_a_reverse_traversal(self):
        (self.root / PATCH / 'ref.txt').symlink_to('spec.md')
        self.write(TASKS, GUIDE + task(rules=['ref.txt#rule-one'], acs=['ref.txt#AC-1'])
                   + task('T2', blockers=['T1'], rules=['spec.md#rule-two'], acs=[]))
        self.assertEqual([g['reason'] for g in self.handoff()['gaps']], ['unreadable'] * 2)
        for flag, name, field in [('--rule', 'rule-one', 'rules'), ('--ac', 'AC-1', 'acs')]:
            data = self.query(flag, name, '--impact')
            self.assertEqual(data['direct'], [])
            self.assertEqual(data['impact']['downstream'], [])
            self.assertEqual([g['field'] for g in data['gaps']], [field])

    def test_unrecognized_explicit_alias_in_rules_is_a_gap_in_both_directions(self):
        self.write(SOURCE, DOCUMENT.replace('name="previous"', 'class="old" id="previous"'))
        self.write(TASKS, GUIDE + task(rules=['spec.md#previous'], acs=[]))
        self.assertEqual(self.handoff()['gaps'][0]['reason'], 'missing')
        self.query('--rule', 'previous', code=4)
        data = self.query('--rule', 'rule-one')
        self.assertEqual(data['direct'], [])
        self.assertEqual([g['value'] for g in data['gaps']], ['spec.md#previous'])


class HandoffTests(ContextProject):
    def test_same_source_range_is_charged_once_across_rule_and_question_roles(self):
        self.write(PATCH + '/other.md', DOCUMENT)
        rules = ['spec.md#rule-one', 'other.md#rule-one']
        pair = ['spec.md#rule-one', 'spec.md#previous']
        self.write(TASKS, GUIDE + task(rules=rules, acs=[], questions=[pair]))
        data = self.handoff()
        self.assertTrue(data['complete'], data['gaps'])
        self.assertEqual([(r['value'], r.get('role')) for r in data['references']],
                         [(r, None) for r in rules] + list(zip(pair, ('question', 'criterion'))))
        self.assertEqual([(m['path'], m['line'], m['end_line']) for m in data['materials'][1:]],
                         [(PATCH + '/other.md', 20, 24), (SOURCE, 20, 24)])
        self.assertEqual(data['materials'][-1]['kind'], 'rule')

    def test_pair_has_two_roles_one_material_and_two_distinct_failure_modes(self):
        pair = ['spec.md#q1', 'spec.md#q1']
        for value in (pair, [pair[0], 'spec.md#missing-criterion'], pair[:1]):
            self.write(TASKS, GUIDE + task(rules=[], acs=[], questions=[value]))
            line = number((self.root / TASKS).read_text(), '- questions: ' + json.dumps([value]))
            if len(value) < 2:
                err = self.handoff(code=4)
                self.assertEqual(err['path'], TASKS)
                self.assertIn(f'第 {line} 行', err['message'])
                continue
            data = self.handoff()
            self.assertEqual(data['target']['fields']['questions'], [value])
            first, last = data['references']
            self.assertEqual((first['role'], last['role']), ('question', 'criterion'))
            self.assertEqual((first['pair'], last['pair']), (value, value))
            self.assertEqual([m['id'] for m in data['materials']], ['T1', 'q1'])
            self.assertEqual(first['target']['line'], 40)
            if value == pair:
                self.assertEqual(first['target'], last['target'])
                self.assertTrue(data['complete'])
                self.query('--rule', 'q1', code=4)
            else:
                self.assertIsNone(last['target'])
                self.assertEqual([(g['role'], g['value'], g['line']) for g in data['gaps']],
                                 [('criterion', value[1], line)])

    def test_prerequisite_is_only_a_location_and_state_for_the_named_list(self):
        self.write(OTHER + '/spec.md', DOCUMENT)
        self.write(OTHER + '/tasks.md', HEADER + task(state='in_progress') + '前置内容 [bad](no.md)')
        value = '../other/tasks.md#T1'
        text = GUIDE + task(blockers=[value]) + '固定样本可先准备。\n'
        self.write(TASKS, text)
        data = self.handoff()
        origin, = data['blockers']
        self.assertEqual((origin['path'], origin['line'], origin['value']), (TASKS, 10, value))
        self.assertEqual((origin['target']['path'], origin['target']['id'], origin['target']['state']),
                         (OTHER + '/tasks.md', 'T1', 'in_progress'))
        self.assertIn('固定样本', data['materials'][0]['excerpt'])
        self.assertNotIn('前置内容', json.dumps(data, ensure_ascii=False))
        self.assertEqual(data['evidence'], [])
        self.assertTrue(data['complete'])
        self.write(TASKS, text.replace('pending', 'completed'))
        self.assertEqual(self.handoff()['gaps'][0]['code'], 'state_conflict')
        self.write(OTHER + '/tasks.md', HEADER + task(state='retired'))
        self.assertEqual(self.handoff()['gaps'][0]['code'], 'retired_blocker')
        self.write(TASKS, text.replace(json.dumps([value]), '[]') + '依赖 T1')
        self.assertEqual(self.handoff()['blockers'], [])

    def test_unregistered_missing_and_outside_blockers_do_not_create_edges(self):
        self.write('outside/tasks.md', HEADER + task())
        refs = ['T9', '../../../../../../outside/tasks.md#T1', '../../../../../../../tasks.md#T1']
        self.write(TASKS, GUIDE + task(blockers=refs))
        data = self.query('--task', 'T1', '--impact')
        self.assertEqual([g['value'] for g in data['gaps']], refs)
        self.assertEqual([b['target'] for b in data['blockers']], [None] * 3)
        self.assertEqual(data['impact']['edges'], [])

    @unittest.skipUnless(os.name == 'posix', 'Requires directory symlinks')
    def test_parent_after_symlink_uses_real_definition_and_prerequisite_in_both_directions(self):
        self.write(OTHER + '/spec.md', DOCUMENT.replace('规则一。', '实际指向。'))
        self.write(OTHER + '/tasks.md', HEADER + task())
        (self.root / OTHER / 'child').mkdir()
        (self.root / PATCH / 'redirect').symlink_to('../other/child', target_is_directory=True)
        self.write(TASKS, GUIDE + task(rules=['redirect/../spec.md#rule-one'], acs=[],
                                      blockers=['redirect/../tasks.md#T1'])
                   + '[对照](redirect/../spec.md#rule-one)\n')
        data = self.handoff()
        self.assertEqual(data['blockers'][0]['target']['patch'], OTHER)
        self.assertEqual(data['evidence'][0]['target']['path'], OTHER + '/spec.md')
        self.assertIn('实际指向。', data['materials'][1]['excerpt'])
        self.assertEqual(self.query('--rule', 'rule-one')['direct'], [])
        found = self.query('--rule', 'rule-one', patch=OTHER)
        self.assertCountEqual([row['task']['patch'] for row in found['direct']], [PATCH, OTHER])
        graph = self.query('--task', 'T1', '--impact', patch=OTHER)['impact']
        self.assertEqual([(x['patch'], x['id']) for x in graph['downstream']], [(PATCH, 'T1')])

    def test_one_hop_definitions_and_pairs_are_not_new_targets(self):
        path = PATCH + '/notes/design.md'
        raw = DOCUMENT + '[second](secret.md)\n'
        self.write(path, raw)
        self.write(PATCH + '/notes/secret.md', '# Secret\nNot part of this task.')
        value = 'notes/design.md#'
        self.write(TASKS, GUIDE + task(rules=[value + 'rule-one'], acs=[value + 'AC-1'],
                                      questions=[[value + 'q1', value + 'q1']]))
        data = self.query('--task', 'T1', '--impact')
        self.assertTrue(data['complete'])
        refs = data['references']
        self.assertEqual(len(refs), 4)
        for ref in refs:
            self.assertFalse(ref['registered'])
            self.assertEqual(ref['sha256'], hashlib.sha256(raw.encode()).hexdigest())
            self.assertEqual(ref['target']['path'], path)
        self.assertEqual(data['closure'], [])
        self.assertEqual(self.query('--rule', 'rule-one')['direct'], [])
        self.query('--spec', path, '--rule', 'rule-one', patch=None, code=4)
        self.assertNotIn('Not part of this task.', json.dumps(data))
        self.write(path, raw + '<a id="q1"></a>\n')
        data = self.handoff()
        self.assertEqual([x['reason'] for x in data['gaps']], ['ambiguous', 'ambiguous'])
        (self.root / path).unlink()
        self.assertEqual(len(self.handoff()['gaps']), 4)

    def test_non_markdown_definition_and_escaped_definition_are_gaps(self):
        self.write(PATCH + '/notes.txt', DOCUMENT)
        self.write(TASKS, GUIDE + task(rules=['notes.txt#rule-one',
                                            '../../../../../../detour.md#rule-one',
                                            '../../../../../../../detour.md#rule-one']))
        data = self.handoff()
        self.assertEqual([g['reason'] for g in data['gaps']], ['unreadable', 'missing', 'outside_root'])
        self.assertEqual(len(data['references']), 4)

    def test_direct_task_is_read_but_its_other_definitions_are_not_expanded(self):
        self.write(TASKS, GUIDE + task(questions=[['spec.md#q1', 'spec.md#missing']])
                   + '前置可准备 [原文](spec.md#q1)\n' + task('T2', acs=[]) + '[无关](bad.md)')
        data = self.query('--ac', 'AC-1')
        self.assertEqual([m['id'] for m in data['materials']], ['AC-1', 'T1'])
        self.assertEqual([(g['role'], g['value']) for g in data['gaps']],
                         [('criterion', 'spec.md#missing')])
        self.assertEqual([r['status'] for r in data['evidence']], ['verified'])
        self.assertEqual(data['materials'][1]['field_lines']['questions'], 13)
        self.assertNotIn('例外。', json.dumps(data, ensure_ascii=False))


class EvidenceTests(ContextProject):
    def test_link_after_directory_is_visible_but_code_and_escaped_links_are_not(self):
        self.write(PATCH + '/proof.md', '# Result\n')
        body = r'转义 \` 路径 `logs\` [核对](proof.md) `[示例](missing.md)` \[字面](missing.md)'
        self.write(TASKS, GUIDE + task() + body + '\n')
        data = self.handoff()
        self.assertTrue(data['complete'], data['gaps'])
        self.assertEqual([(e['value'], e['status']) for e in data['evidence']],
                         [('proof.md', 'verified')])

    def test_evidence_uses_visible_html_ids_and_atx_headings_including_ambiguity(self):
        for body, expected, line in [
                ('<a class="old" id="point"></a>', 'verified', 3),
                ("<a class='old' name='point'></a>", 'verified', 3),
                (' ## Point', 'verified', 3), ('  ## Point', 'verified', 3),
                ('   ## Point', 'verified', 3), ('    ## Point', 'missing', None),
                ('<a class="old" id="point"></a>\n## Point', 'ambiguous', None),
                ('<a id="point"></a>\n  ## Point', 'ambiguous', None),
                ('## Point\n<!-- <a id="point"></a> -->', 'verified', 3)]:
            with self.subTest(body=body):
                self.write(PATCH + '/note.md', '# Doc\n\n' + body + '\nText\n')
                self.write(TASKS, GUIDE + task() + '[证据](note.md#point)\n')
                data = self.handoff()
                item, = data['evidence']
                self.assertEqual(item['status'], 'verified' if line else 'invalid_anchor')
                self.assertEqual(item.get('reason', item['status']), expected)
                self.assertEqual((item['target'] or {}).get('line'), line)
                self.assertEqual(data['complete'], bool(line))
        self.write(PATCH + '/note.md', 'Intro\n\n  ## Point\n')
        self.write(TASKS, GUIDE + task() + '[证据](note.md)\n')
        self.assertEqual(self.handoff()['evidence'][0]['target']['line'], 3)

    def test_visible_nested_links_keep_original_labels_and_skip_code_and_images(self):
        self.write(PATCH + '/proof.md', '# Run\n')
        body = ('\n    [独立代码](missing.md)\n\n'
                '1. 记录\n    - 见[原始记录 [1]](proof.md#run) 和 [外层 [内层 [2]]](proof.md "标题")\n'
                '      ~~~\n      [列表内代码](missing.md)\n      ~~~\n'
                '普通段落 [重复 [1]](proof.md#run) ![图 [2]](missing.md)\n'
                '\\[转义 [3]](missing.md) `[代码 [4]](missing.md)`\n')
        self.write(TASKS, GUIDE + task() + body)
        data = self.handoff()
        self.assertEqual([(e['line'], e['text'], e['value']) for e in data['evidence']],
                         [(18, '原始记录 [1]', 'proof.md#run'), (18, '外层 [内层 [2]]', 'proof.md'),
                          (22, '重复 [1]', 'proof.md#run')])
        self.assertTrue(data['complete'], data['gaps'])

    def test_inline_links_can_span_a_paragraph_but_not_a_blank_line(self):
        self.write(PATCH + '/run(v(2)).md', '# Run\n')
        body = ('[审查\n记录 [1]](run(v(2)).md#run)\n'
                '[结果](run(v(2)).md\n "说明")\n'
                '[跨段落](missing.md\n\n "说明")\n'
                '[无效](broken(example.md)\n')
        self.write(TASKS, GUIDE + task() + body)
        data = self.handoff()
        self.assertEqual([(e['line'], e['text'], e['value']) for e in data['evidence']],
                         [(14, '审查\n记录 [1]', 'run(v(2)).md#run'), (16, '结果', 'run(v(2)).md')])
        self.assertTrue(data['complete'], data['gaps'])

    def test_links_after_truncation_are_all_verified_once_per_origin_without_recursion(self):
        raw = 'start\n# Detail\n\n## 测试\n[no recursion](missing.md)\n'
        note = self.write(PATCH + '/other file.md', raw)
        body = ('🚦' * 1250 + '\n[记录](other%20file.md#%E6%B5%8B%E8%AF%95) '
                '[`代码`](<other file.md> "title") [同页](#t1-deliver-result)\n'
                '[重复](other%20file.md#测试) [脚本](ignored.py)\n'
                '`[示例](example.md)` <!--[注释](comment.md)-->\n'
                '    [缩进](indented.md)\n'
                '~~~\n[fenced](lost.md)\n~~~\n'
                '![图](image.md) \\[转义](escaped.md)')
        self.write(TASKS, GUIDE + task() + body)
        data = self.handoff()
        self.assertTrue(data['complete'], data['gaps'])
        self.assertEqual(len(data['materials'][0]['excerpt']), 1200)
        links = data['evidence']
        self.assertEqual([i['line'] for i in links], [15, 15, 15, 16, 16])
        self.assertEqual([i['text'] for i in links], ['记录', '`代码`', '同页', '重复', '脚本'])
        self.assertEqual([i['status'] for i in links], ['verified'] * 4 + ['skipped_non_markdown'])
        self.assertEqual([i['target']['line'] for i in links[:4]], [4, 2, 8, 4])
        self.assertEqual(links[0]['sha256'], hashlib.sha256(note.read_bytes()).hexdigest())
        self.assertIsNone(links[-1]['sha256'])
        self.assertIsNone(links[-1]['target'])
        before = data['snapshot_id']
        self.write(PATCH + '/missing.md', 'No additional hop')
        self.assertEqual(self.handoff()['snapshot_id'], before)

    def test_missing_unreadable_ambiguous_and_external_are_not_skipped(self):
        self.write(PATCH + '/empty.md', '')
        self.write(PATCH + '/note.md', '# Title\n<a id="title"></a>\n')
        self.write(PATCH + '/bad.md', '').write_bytes(bytes([255]))
        (self.root / PATCH / 'dir.md').mkdir()
        inputs = [
            ('empty.md', 'verified'), ('missing.md', 'missing'), ('bad.md', 'unreadable'),
            ('dir.md', 'unreadable'), ('note.md#title', 'invalid_anchor'),
            ('note.md#other', 'invalid_anchor'), ('https://example.org/page', 'external'),
            ('//example.org/doc.md', 'external'), ('/outside.md', 'outside_root'),
            ('C:/outside.md', 'outside_root'), ('%2Fescape.md', 'outside_root'),
            ('../' * 7 + 'outside.md', 'outside_root'), ('notes.py', 'skipped_non_markdown')]
        self.write(TASKS, GUIDE + task() + '\n'.join(f'[x]({name})' for name, _ in inputs))
        before = snapshot(self.root)
        data = self.handoff()
        self.assertEqual(snapshot(self.root), before)
        self.assertEqual([i['status'] for i in data['evidence']], [s for _, s in inputs])
        self.assertEqual([g['code'] for g in data['gaps']], [s for _, s in inputs[1:-1]])
        self.assertEqual(data['evidence'][0]['target']['line'], 1)
        self.assertEqual([i['reason'] for i in data['evidence'][4:6]], ['ambiguous', 'missing'])

    @unittest.skipUnless(os.name == 'posix', 'Requires symlinks and named pipes')
    def test_real_destinations_are_checked_before_any_read(self):
        outside = self.root.parent / 'forbidden.md'
        outside.write_text('# Forbidden\n', encoding='utf-8')
        directory = self.root / PATCH
        (directory / 'out.md').symlink_to(outside)
        (directory / 'bad.py').symlink_to(outside)
        (directory / 'in.md').symlink_to('spec.md')
        self.write(PATCH + '/forbidden.py', 'print(42)\n')
        (directory / 'fake.md').symlink_to('forbidden.py')
        os.mkfifo(directory / 'pipe.md')
        env = self.instrument('''
def audit(event, args):
    if event == "open" and str(args[0]).endswith(("forbidden.md", "forbidden.py", "pipe.md")):
        raise SystemExit("forbidden file opened")
sys.addaudithook(audit)
''', observer=False)
        self.write(TASKS, GUIDE + task(rules=['out.md#rule-one']) +
                   '[out](out.md) [bad](bad.py) [in](in.md#q1) [file](fake.md) '
                   '[pipe](pipe.md) [exec](forbidden.py)')
        data = self.handoff(env=env, timeout=10)
        self.assertEqual([i['status'] for i in data['evidence']],
                         ['outside_root', 'outside_root', 'verified', 'unreadable', 'unreadable',
                          'skipped_non_markdown'])
        self.assertEqual(data['references'][0]['target'], None)
        self.assertEqual(data['gaps'][0]['reason'], 'outside_root')
        self.assertNotIn('Forbidden', json.dumps(data))


class ExcerptTests(ContextProject):
    def assert_reconstructs(self, material, original, limit):
        lines = original.splitlines()
        start, end = material['line'], material['end_line']
        segment = '\n'.join(lines[start - 1:end])
        part = material['excerpt']
        self.assertEqual(part, segment[:limit])
        if len(segment) <= limit:
            self.assertIsNone(material['next'])
        else:
            nxt = material['next']
            tail = lines[nxt['line'] - 1:end]
            tail[0] = tail[0][nxt['column'] - 1:]
            self.assertEqual(part + '\n'.join(tail), segment)

    def test_single_excerpt_lf_crlf_multibyte_and_newline_boundaries(self):
        start = task().lstrip('\n')
        for ending in ('\n', '\r\n'):
            for size in (1199, 1200, 1201):
                with self.subTest(ending=ending, size=size):
                    body = ('日🙂' * 600)[:size - len(start)]
                    raw = (GUIDE + '\n' + start + body + '\n\n').replace('\n', ending)
                    (self.root / TASKS).write_bytes(raw.encode())
                    data = self.handoff()
                    row = data['materials'][0]
                    self.assertEqual(len(row['excerpt']), min(size, 1200))
                    self.assertEqual(TASKS in data['review_paths'], size > 1200)
                    self.assert_reconstructs(row, raw, 1200)
        for offset in (0, 1):
            prefix = start + '中' * (1200 - len(start) - offset)
            raw = GUIDE + '\n' + prefix + '\n下一行\n'
            self.write(TASKS, raw)
            material = self.handoff()['materials'][0]
            self.assert_reconstructs(material, raw, 1200)
            self.assertEqual(material['next']['line'], 14 + offset)
            if offset:
                self.assertEqual(material['next']['column'], 1)

    def test_total_budget_resumes_at_first_omitted_character(self):
        for total in (5999, 6000, 6001):
            with self.subTest(total=total):
                ids = [f'rule-{i}' for i in range(5)]
                listing = GUIDE + task(rules=['spec.md#' + i for i in ids], acs=[])
                first = listing[listing.index('## T1'):].rstrip()
                spec = SPEC
                for i, name in enumerate(ids):
                    title = f'### Long Rule {i}\n'
                    width = 1200 if i != 4 else total - len(first) - 4800
                    spec += f'<a id="{name}"></a>\n' + title + '文' * (width - len(title)) + '\n'
                self.write(SOURCE, spec)
                self.write(TASKS, listing)
                data = self.handoff()
                materials = data['materials']
                self.assertEqual([m['id'] for m in materials], ['T1'] + ids)
                self.assertEqual(sum(len(m['excerpt']) for m in materials), min(6000, total))
                self.assert_reconstructs(materials[-1], spec, 6000 - len(first) - 4800)
                self.assertEqual(SOURCE in data['review_paths'], total > 6000)
        # A task can spend its full share and still retain every location.
        self.write(TASKS, listing + '长' * 1300)
        data = self.handoff()
        last = data['materials'][-1]
        self.assertEqual(last['excerpt'], '')
        self.assertEqual(last['next'], {'line': last['line'], 'column': 1})
        self.assertEqual(len(data['references']), 5)
        self.assertEqual(data['review_paths'], [SOURCE, TASKS])
        self.assertTrue(data['complete'])

    def test_text_keeps_snapshot_excerpts_continuation_and_gaps(self):
        self.write(TASKS, GUIDE + task() + '字' * 1800 + '\n[记录](invalid.md)\n')
        data = self.query('--task', 'T1', '--impact')
        text = self.run_cli('--root', str(self.root), '--patch', PATCH,
                            '--task', 'T1', '--impact', '--read-only',
                            '--snapshot', data['snapshot_id']).stdout
        self.assertIn(data['snapshot_id'], text)
        self.assertIn('complete: false', text)
        self.assertIn('invalid.md', text)
        self.assertIn('missing', text)
        for item in data['materials']:
            self.assertIn(item['excerpt'], text)
            if item['next']:
                nxt = item['next']
                self.assertIn(f"{item['path']}:{nxt['line']}:{nxt['column']}", text)
