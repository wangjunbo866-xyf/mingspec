"""Optional real-browser checks. Run python3 -B tests/preview_browser.py -v
with Playwright for Python and Chromium (or set CHROME to its executable).
"""

import os
import shutil
import unittest

from playwright.sync_api import sync_playwright

from test_index_context import DOCUMENT, SOURCE, TASKS
from test_index_impact import A, B, SPEC, task
from test_index_preview import OUTPUT, PreviewProject, partial_file_spec
from test_index_search import CLI, CURRENT, HEADER, MAIN


class BrowserPreview(PreviewProject):
    @classmethod
    def setUpClass(cls):
        driver = sync_playwright().start()
        cls.addClassCleanup(driver.stop)
        cls.browser = driver.chromium.launch(executable_path=os.environ.get('CHROME'))
        cls.addClassCleanup(cls.browser.close)

    def setUp(self):
        super().setUp()
        self.tab = self.browser.new_page(offline=True, viewport={'width': 1440, 'height': 900})
        self.tab.set_default_timeout(4000)
        self.addCleanup(self.tab.close)
        self.locate = self.tab.locator
        failures = []
        self.tab.on('pageerror', lambda err: failures.append(str(err)))
        self.tab.on('request', lambda req: failures.append(req.url)
                    if req.url != (self.root / OUTPUT).as_uri() else None)
        self.addCleanup(self.assertEqual, failures, [])
        self.invoke('--enable-cache')

    def generate(self):
        self.preview()
        self.tab.goto((self.root / OUTPUT).as_uri())

    def open_ac(self):
        self.locate('[data-act=tab][data-v=ac]').click()
        self.locate('#rows [data-act=detail]').first.click()

    def section(self, name):
        return self.locate('#sheet .section').filter(has=self.tab.get_by_role('heading', name=name))

    def test_offline_command_is_copyable_and_document_text_stays_text(self):
        scripts = self.root / 'tools/mingspec/scripts'
        shutil.copytree(CLI.parent, scripts)
        sample = '</script> <b>原文</b> @@TITLE@@'
        self.write(SOURCE, DOCUMENT)
        self.write(TASKS, HEADER + task('T1', rules=['spec.md#rule-one'], body=sample))
        self.preview(cli=scripts / 'mingspec')
        self.tab.context.grant_permissions(['clipboard-read', 'clipboard-write'])
        self.tab.goto((self.root / OUTPUT).as_uri())
        self.locate('#rows [data-act=detail]').first.click()
        self.assertIn(sample, self.section('任务摘录').inner_text())
        self.tab.keyboard.press('Escape')
        self.locate('#sidebar [data-act=about]').click()
        button = self.tab.get_by_role('button', name='复制重新生成命令')
        button.click()
        button.filter(has_text='已复制').wait_for()
        self.assertEqual(self.tab.evaluate('navigator.clipboard.readText()'),
                         'python3 -B tools/mingspec/scripts/mingspec index preview --root .')

    def test_rule_with_a_colliding_heading_is_not_reported_as_unreferenced(self):
        self.write(MAIN, CURRENT + '\n### Rule Refund Audit\n')
        self.generate()
        self.assertIn('影响未知', self.locate('#rules').inner_text())
        self.locate('#rules [data-act=rule]').first.click()
        text = self.locate('#sheet').inner_text()
        self.assertIn('影响未知', text)
        self.assertIn('退款需要审核', text)
        self.assertNotRegex(text, '没有找到明确|下游任务 · 0|没有可达')
        where = self.locate('#sheet .notice [data-act=copy]').evaluate_all(
            'buttons => buttons.map(b => b.dataset.v)')
        self.assertIn(MAIN + '#L9', where)
        self.assertIn(MAIN + '#L15', where)

    def test_partial_file_table_keeps_known_entries_and_highlights_the_gap(self):
        self.write(SOURCE, SPEC.replace('| `two.md` | 03 |', '| `two.md` | AC-99 |'))
        self.write(TASKS, HEADER + task('T1', acs=['spec.md#AC-01']))
        self.generate()
        self.open_ac()
        text = self.locate('#sheet').inner_text()
        self.assertIn('待复核', text)
        self.assertIn('直接引用 · 1', text)
        self.assertIn('文件记录 · 2', text)
        self.assertIn('one.py', text)
        self.assertIn('three', text)
        self.assertNotIn('影响未知', text)

    def test_known_file_rows_and_unresolved_lines_are_visible_together(self):
        source = partial_file_spec()
        self.write(SOURCE, source)
        self.generate()
        self.locate('[data-act=tab][data-v=ac]').click()
        row = self.locate('#rows [data-act=detail]').filter(has_text='AC-05')
        self.assertIn('9 行', row.inner_text())
        self.assertIn('待复核', row.inner_text())
        row.click()
        files = self.section('文件记录 · 9').locator('.file')
        self.assertEqual(files.count(), 9)
        for i, line in enumerate(list(range(26, 34)) + [39]):
            text = files.nth(i).inner_text()
            self.assertIn(f'src/{line}.py', text)
            self.assertIn(f'L{line}', text)
            self.assertIn(source.splitlines()[line - 1].split('|')[3].strip(), text)
            self.assertNotIn('已登记', text)
        gaps = self.section('待复核 · 3').inner_text()
        for line in (34, 35, 37):
            self.assertIn(f'{SOURCE} #L{line}', gaps)
        self.assertNotIn('影响未知', self.locate('#sheet').inner_text())

    def test_no_file_table_no_record_and_unregistered_ids_stay_distinct(self):
        text = partial_file_spec()
        no_table = text[:text.index('| 文件 |')] + text[text.index('## 3.'):]
        one = '| 文件 | 操作 | 验收 |\n| --- | --- | --- |\n| a | 改 | 02 |\n\n'
        for sample, hint in [(no_table, '没有文件影响表'),
                             (no_table.replace('## 3.', one + '## 3.'), '没有登记此 AC 的文件行')]:
            self.write(SOURCE, sample)
            self.generate()
            self.open_ac()
            message = self.section('文件记录 · 0').inner_text()
            self.assertIn(hint, message)
            self.assertIn('空结果不能排除实际代码影响', message)
        self.write(SOURCE, text.replace('| ID |', '| 编号 |'))
        self.generate()
        self.locate('[data-act=tab][data-v=ac]').click()
        self.assertEqual(self.locate('#rows [data-act=detail]').count(), 0)
        self.assertIn('没有已定位的验收条目', self.tab.locator('body').inner_text())

    def test_history_groups_current_links_changed_versions_and_missing_rules(self):
        self.write(SOURCE, SPEC.replace('[审核](../../spec.md#rule-refund-audit)',
                                        '[rule-refund-audit](../../spec.md#rule-refund-audit)'))
        self.write(TASKS, HEADER + task('T1', acs=['spec.md#AC-01', 'spec.md#AC-03']))
        self.generate()
        self.locate('#rows [data-act=detail]').first.click()
        history = self.section('收尾记录')
        self.assertIn('current-v2', history.inner_text())
        self.assertIn('版本有变化', history.inner_text())
        groups = history.locator('.box')
        self.assertEqual(groups.count(), 2)
        first, second = groups.all_inner_texts()
        self.assertIn('current-v1', first)
        self.assertIn('01–02', first)
        self.assertIn('AC-01', first)
        self.assertEqual(first.count('rule-refund-audit'), 1)
        self.assertIn(MAIN + '#L11', first)
        self.assertIn('03–05', second)
        self.assertIn('AC-03', second)
        self.assertIn('rule-refund-audit', second)
        self.assertIn('rule-credit', second)
        self.assertIn('无法定位', second)
        self.assertNotIn('版本有变化', second)
        groups.first.get_by_role('button').filter(has_text='rule-refund-audit').click()
        self.assertIn('rule-refund-audit', self.locate('#sheetTitle').inner_text())
        self.assertEqual(self.locate('#sheet .sourcebtn').first.get_attribute('data-v'), MAIN + '#L11')

    def test_question_pairs_retain_roles_repetitions_and_unresolved_criteria(self):
        self.write(SOURCE, DOCUMENT)
        pairs = [['spec.md#q1', 'spec.md#rule-two'], ['spec.md#rule-one', 'spec.md#rule-one'],
                 ['spec.md#q1', 'spec.md#missing'], ['spec.md#q1', 'spec.md#rule-two']]
        self.write(TASKS, HEADER + task('T1', rules=[], questions=pairs))
        self.generate()
        self.locate('#rows [data-act=detail]').first.click()
        self.assertIn('问题与判据 · 4 组', self.locate('#sheet').inner_text())
        groups = self.section('问题与判据').locator('.box')
        self.assertEqual(groups.count(), len(pairs))
        for i, (question, criterion) in enumerate(pairs):
            lines = groups.nth(i).locator('.oneLine')
            self.assertEqual(lines.count(), 2)
            self.assertIn('问题 ' + question, lines.first.inner_text())
            self.assertIn('判据 ' + criterion, lines.last.inner_text())
            self.assertIn('待复核' if 'missing' in criterion else 'spec.md#L', lines.last.inner_text())

    def test_legacy_status_survives_header_comments_and_row_anchors(self):
        self.write(TASKS, HEADER + task('T1', rules=[], acs=['spec.md#AC-2']))
        for header in ('ID / 状态', 'ID / 状态 <!-- 保留旧格式 -->'):
            with self.subTest(header=header):
                doc = DOCUMENT.replace('### Acceptance', '### Checks').replace('| ID |', f'| {header} |')
                self.write(SOURCE, doc.replace('AC-1 |', 'AC-1 / 未核 |').replace('AC-2 |', 'AC-2 / 旧 |'))
                self.generate()
                self.locate('[data-act=tab][data-v=ac]').click()
                self.locate('#rows [data-act=detail]').last.click()
                text = self.section('验收条件').inner_text()
                self.assertIn('ID / 状态', text)
                self.assertIn('AC-2 / 旧', text)
                self.assertIn('复核', text)
                self.assertNotIn('保留旧格式', text)

    def test_case_sensitive_ids_outrank_other_definitions_and_mentions(self):
        self.write(SOURCE, DOCUMENT.replace(
            '| AC-1 | 验收 | 查看历史 |',
            '| AC-0 | 提及 AC-1 | 对照 |\n| ac-1 | 小写 | 旧项 |\n| AC-1 | 大写 | 新项 |'))
        self.write(TASKS, HEADER + task('T0', rules=['spec.md#rule-one'], body='提及 T1') +
                   task('t1', rules=[], acs=['spec.md#ac-1']) +
                   task('T1', rules=[], acs=['spec.md#AC-1']))
        self.generate()
        for kind, exact, other, mention in [('task', 'T1', 't1', 'T0'), ('ac', 'AC-1', 'ac-1', 'AC-0')]:
            self.locate(f'[data-act=tab][data-v={kind}]').click()
            for wanted, fallback in [(exact, other), (other, exact)]:
                self.locate('#innerFilter').fill(' ' + wanted + ' ')
                self.assertEqual(self.locate('#rows .dID').all_inner_texts(), [wanted, fallback, mention])
                self.locate('#rows [data-act=detail]').first.click()
                self.assertEqual(self.locate('#sheetTitle').inner_text().split()[0], wanted)
                self.tab.keyboard.press('Escape')
                self.locate('[data-act=search]').first.click()
                self.locate('#global').fill(wanted)
                self.tab.keyboard.press('Enter')
                self.assertEqual(self.locate('#sheetTitle').inner_text().split()[0], wanted)
                self.tab.keyboard.press('Escape')

    def test_same_task_ids_link_both_ends_of_each_dependency(self):
        self.write(A + '/spec.md', SPEC)
        self.write(B + '/spec.md', SPEC)
        self.write(A + '/tasks.md', HEADER + task('T1', acs=['spec.md#AC-01']))
        listing = (HEADER + task('T1', acs=['../A/spec.md#AC-01']) +
                   task('T9', blockers=['../A/tasks.md#T1', 'T1']))
        self.write(B + '/tasks.md', listing)
        declaration = next(i for i, line in enumerate(listing.splitlines(), 1) if '../A/tasks' in line)
        self.generate()
        self.open_ac()
        paths = self.section('依赖路径').locator('.oneLine')
        self.assertEqual(paths.count(), 2)
        for i, origin in enumerate((A, B)):
            row = paths.nth(i)
            self.assertIn(f'L{declaration}', row.inner_text())
            for side, owner, tid in [(0, origin, 'T1'), (1, B, 'T9')]:
                link = row.get_by_role('button').nth(side)
                self.assertIn('orders.refund / ' + owner.split('/')[-1], link.inner_text())
                self.assertIn(tid, link.inner_text())
                link.click()
                self.assertEqual(self.locate('#sheetTitle').inner_text().split()[0], tid)
                where = self.locate('#sheet .sourcebtn').first.get_attribute('data-v')
                self.assertTrue(where.startswith(owner + '/tasks.md#L'), where)
                self.locate('#sheet [data-act=back]').click()
        self.tab.set_viewport_size({'width': 320, 'height': 640})
        self.assertTrue(self.locate('#sheet').evaluate('el => el.scrollWidth <= el.clientWidth'))

    def test_ambiguous_is_distinct_from_unreferenced(self):
        self.write(SOURCE, DOCUMENT.replace('AC-2', 'AC-1'))
        self.write(TASKS, HEADER + task('T1', rules=[], acs=['spec.md#AC-1']))
        self.generate()
        self.open_ac()
        text = self.locate('#sheet').inner_text()
        self.assertIn('影响未知', text)
        self.assertIn('验收条件', text)
        self.assertIn('SOURCE_UNAVAILABLE', text)
        self.assertNotRegex(text, r'(直接引用|下游任务|文件记录) · 0|未找到明确|没有可达')
        self.assertIn('未知', self.locate('#rows').inner_text())
        self.write(SOURCE, DOCUMENT)
        self.generate()
        self.open_ac()
        text = self.locate('#sheet').inner_text()
        self.assertIn('直接引用 · 1', text)
        self.assertIn('下游任务 · 0', text)
        self.assertNotIn('影响未知', text)


if __name__ == '__main__':
    unittest.main()
