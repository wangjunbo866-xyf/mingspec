"""Reverse references, downstream dependencies and historical associations."""

from collections import defaultdict, deque
import re

from mingspec_index_context import position, section_end
from mingspec_index_markdown import inline_links, task_body


def direct_tasks(ctx):
    """Keep every matching declaration, even when several name the same task."""
    if ctx.args.task:
        return []
    field = 'acs' if ctx.args.ac else 'rules'
    return [dict(ctx.origin(task_key(task), field, value), target=ctx.target)
            for task in sorted(ctx.tasks.values(), key=position)
            for value in task['fields'][field] if ctx.match(task, field, value)]


def mentions(ctx):
    """Report visible prose in the selected patch, independently of declarations."""
    if not ctx.args.patch:
        return
    ident = ctx.args.task or ctx.args.ac or ctx.args.rule
    token = re.compile(r'(?<![A-Za-z0-9_.-])' + re.escape(ident) + r'(?![A-Za-z0-9_.-])')
    for task in sorted(ctx.tasks.values(), key=position):
        if task['patch'] != ctx.target['patch']:
            continue
        doc = ctx.docs[task['path']]
        for first, _, lines in task_body(doc, task):
            for number, text in enumerate(lines, first):
                if re.match(r'^ {0,3}#{1,6}\s', text):
                    continue
                prose = re.sub(r'</?[A-Za-z][^>]*>', '', text)
                if token.search(prose):
                    yield dict(task=ctx.describe(task_key(task)),
                               path=task['path'], line=number)


def task_key(item):
    return item['path'], item['id']


def check_cycles(ctx, starts, graph):
    """An edge to an active ancestor closes a cycle. A BFS revisit need not."""
    done, active = set(), set()
    for start in starts:
        if start in done:
            continue
        active.add(start)
        stack = [(start, iter(graph[start]))]
        while stack:
            node, edges = stack[-1]
            edge = next(edges, None)
            if edge is None:
                stack.pop()
                active.remove(node)
                done.add(node)
                continue
            child = task_key(edge['to'])
            if child in active:
                message = '任务依赖自身' if node == child else '任务依赖形成环'
                ctx.gap('dependency_cycle', message, edge['path'], edge['line'],
                        task=edge['to'], blocker=edge['from'], field=edge['field'], value=edge['value'])
            elif child not in done:
                active.add(child)
                stack.append((child, iter(graph[child])))


def downstream(ctx, starts):
    """Traverse prerequisite → declaring task from all roots simultaneously."""
    if not starts:
        return [], []
    graph = defaultdict(list)
    for edge in ctx.all_edges():
        graph[task_key(edge['from'])].append(edge)
    distance = dict.fromkeys(starts, 0)
    queue = deque(distance)
    edges, tasks = [], []
    while queue:
        key = queue.popleft()
        if distance[key]:
            ctx.validate(key)
            tasks.append(dict(ctx.describe(key), distance=distance[key]))
        for edge in graph[key]:
            edges.append(edge)
            child = task_key(edge['to'])
            if child not in distance:
                distance[child] = distance[key] + 1
                queue.append(child)
    check_cycles(ctx, starts, graph)
    tasks.sort(key=lambda task: (task['distance'], position(task)))
    edges.sort(key=position)
    return tasks, edges


FILE_HEADERS = {'文件', '文件及读取基线', '文件 / 规则或章节'}
AC_HEADERS = {'AC', 'AC / 核对依据'}
CLOSURE_HEADERS = {'模块', '版本', '实际规则位置', 'AC'}

# These three-column layouts permit exactly one free description between
# the two named columns. All other layouts match the complete heading.
DESCRIBED_FILES = {
    '文件': {'验收', '对应验收', '判据', '关联判据', '规则或验收', '保留项或验收'},
    '文件和原有职责': {'对应检查'},
    '仓内位置': {'覆盖', '对应验收'},
    **{name: {'验收'} for name in ('文件及依据', '文件及定位', '文件与基线', '文件和范围',
                                  '文件或已有入口', '仓库相对路径或模块', '模块与文件范围',
                                  '涉及位置', '影响位置', '位置及操作')},
}
FIXED_FILE_COLUMNS = {
    ('文件', '操作及保持项', '验收', '状态'): 2,
    ('文件', '修改范围与保持项', '依据', '同步'): 2,
    ('文件', '基线', '操作', '范围', '规则 / AC'): 4,
    ('位置', '本次职责与边界', '验收'): 2,
    ('位置', '本次操作及职责', '验收'): 2,
    ('位置', '影响和边界', '验收'): 2,
    ('位置', '改动及保留项', '检查'): 2,
    ('位置', '变更与保持项', 'AC', '状态'): 2,
    ('路径', '动作与保留项', '验收', '状态'): 2,
    ('项目根相对路径', '基线与操作', '目标与保持项', '场景', '同步'): 3,
    ('项目根相对路径', '操作与边界', '核对', '状态'): 2,
    ('老版代码', '保留什么', '待改或重写', '对应验收'): 3,
}
RESERVED_TITLES = (
    FILE_HEADERS | AC_HEADERS | {'', '同步结果', '同步', '状态'}
    | set(DESCRIBED_FILES).union(*DESCRIBED_FILES.values())
    | {title for row, column in FIXED_FILE_COLUMNS.items() for title in (row[0], row[column])}
)


def cells(line):
    return [cell.strip() for cell in line.strip().removeprefix('|').removesuffix('|').split('|')]


def tables(doc, files):
    """Yield header and body line numbers for every table in the requested section."""
    headings = doc['headings']
    if files:
        # The numbered file chapter follows Task Checks' top-level syntax.
        # Closure is a named Markdown section, including indented ATX headings.
        headings = [h for h in headings if doc['visible'][h['line'] - 1].startswith('#')]
        sections = [h for h in headings if h['level'] == 2][1:2]
    else:
        sections = [h for h in headings if h['title'] == 'Closure']
    lines = doc['structural']
    end = 0
    for section in sections:
        if section['line'] <= end:  # A nested Closure is already inside its parent.
            continue
        end = section_end(doc, section, headings)
        i = section['line']
        while i + 1 < end:
            if '|' not in lines[i] or '|' not in lines[i + 1]:
                i += 1
                continue
            separator = cells(lines[i + 1])
            if not all(re.fullmatch(r':?-+:?', c) for c in separator):
                i += 1
                continue
            header = i + 1
            i += 2
            while i < end and '|' in lines[i]:
                i += 1
            yield header, len(separator), range(header + 2, i + 1)


def table_ac_column(header, files):
    if files:
        indexes = [i for i, title in enumerate(header) if title in AC_HEADERS]
        if len(indexes) > 1:
            return None
        if header[0] in FILE_HEADERS and indexes:
            return indexes[0]  # The original column wins even when its rows are bad.
        if (len(header) == 3 and header[1] not in RESERVED_TITLES
                and header[2] in DESCRIBED_FILES.get(header[0], ())):
            return 2
        return FIXED_FILE_COLUMNS.get(tuple(header))
    elif len(header) == 4 and set(header) == CLOSURE_HEADERS:
        return header.index('AC')
    return None


def expand_ac(ends, definitions, *, natural):
    """Bound a range before enumerating it. The caller checks every member."""
    ids = ['AC-' + v if re.fullmatch(r'[0-9]+', v) else v for v in ends]
    if len(ids) == 1:
        return ids
    if len(ids) != 2 or any(v not in definitions for v in ids):
        raise ValueError
    left, right = (re.fullmatch(r'(.+?)([0-9]+)', v) for v in ids)
    if not left or not right or left[1] != right[1]:
        raise ValueError
    if (len(left[2]) != len(right[2])
            and (not natural or left[2].startswith('0') or right[2].startswith('0'))):
        raise ValueError
    start, stop = int(left[2]), int(right[2])
    # Do not materialize an unbounded range from two untrusted endpoints.
    if start >= stop or stop - start >= len(definitions):
        raise ValueError
    return [left[1] + str(n).zfill(len(left[2])) for n in range(start, stop + 1)]


def qualify_file_ids(groups, definitions):
    """Resolve shorthand from the first endpoint only, within this cell."""
    first = groups[0][0]
    series = re.fullmatch(r'AC-([A-Z]+)[0-9]+', first)
    if not series:
        if not re.fullmatch(r'(?:AC-)?[0-9]+', first):
            # P01、04 must not silently associate an unrelated AC-04.
            if any(re.fullmatch(r'[0-9]+', v) for group in groups for v in group):
                raise ValueError
        return

    prefix = series[1]
    shorthand = False
    for group in groups:
        for i, value in enumerate(group):
            if re.fullmatch(r'[0-9]+', value):
                other = 'AC-' + value
                group[i] = 'AC-' + prefix + value
            elif re.fullmatch(prefix + r'[0-9]+', value):
                other = value
                group[i] = 'AC-' + value
            else:
                continue
            if other in definitions:
                raise ValueError
            shorthand = True
    if shorthand and any(not re.fullmatch('AC-' + prefix + r'[0-9]+', v)
                         for group in groups for v in group):
        raise ValueError


def ac_group(cell, definitions, *, extended=False):
    groups = [[v.strip() for v in part.split('–')] for part in cell.split('、')]
    if extended:
        qualify_file_ids(groups, definitions)
    ids = [ident for group in groups for ident in expand_ac(group, definitions, natural=extended)]
    if any(len(definitions.get(ident, ())) != 1 for ident in ids):
        raise ValueError
    return ids


def file_ac_group(cell, definitions, original_column):
    if original_column == 'AC / 核对依据':
        if cell == '—':
            return []
        comparison = re.fullmatch(r'(AC-[0-9]+)（对照）', cell)
        cell = comparison[1] if comparison else cell.removesuffix('的核对依据').rstrip()
    cell = cell.replace('～', '–')
    if original_column is not None:
        # An existing interpretation of the *whole* cell always wins. A
        # new layout has no such precedent, even if its ID column says AC.
        try:
            return ac_group(cell, definitions)
        except ValueError:
            pass
    return ac_group(cell.replace('至', '–'), definitions, extended=True)


def closure_record(ctx, record, header, values, shape):
    """Keep links together on the historical row. Do not pair rules with ACs."""
    path, line = record['path'], record['line']
    module = values[header.index('模块')]
    version = values[header.index('版本')]
    column = header.index('实际规则位置')
    rules = []
    links, _ = inline_links(values[column], shape[column])
    for _, label, link in links:
        current = ctx.current_rule(path, link) if '#' in link else None
        changed = None
        if current is None:
            ctx.gap('closure_rule', '无法唯一定位收尾记录中的现行规则', path, line,
                    value=link, acs=record['acs'])
        else:
            changed = current['version'] != version
            if changed:
                ctx.review.update((path, current['path']))
        rules.append(dict(label=label, link=link, current=current, version_changed=changed))
    if not rules or not module or not version:
        ctx.gap('closure_record', '收尾记录缺少模块、版本或规则链接', path, line, acs=record['acs'])
    return dict(record, module=module, version=version, rules=rules)


def associations(ctx, path, wanted, *, files):
    """An ambiguous table or row cannot invalidate matches in other rows."""
    doc = ctx.docs[path]
    result = []
    state = 'absent'
    code = 'file_table' if files else 'closure_table'
    name = '文件影响表' if files else '收尾表'
    for table, width, numbers in tables(doc, files):
        if state == 'absent':
            state = 'recognized'
        header = cells(doc['visible'][table - 1])
        column = table_ac_column(header, files)
        if column is None or len(header) != width:
            ctx.gap(code, name + '表头无法识别', path, table, acs=sorted(wanted))
            state = 'needs_review'
            continue
        original = header[column] if header[0] in FILE_HEADERS and header[column] in AC_HEADERS else None
        for line in numbers:
            values = cells(doc['visible'][line - 1])
            shape = cells(doc['structural'][line - 1])
            try:
                if len(values) != width or len(shape) != width or (files and not values[0]):
                    raise ValueError
                if files:
                    ids = file_ac_group(values[column], doc['acs'], original)
                else:
                    ids = ac_group(values[column], doc['acs'])
            except ValueError:
                ctx.gap(code, name + '行宽或 AC 编号无法唯一解释', path, line, acs=sorted(wanted))
                state = 'needs_review'
                continue
            matched = [ident for ident in dict.fromkeys(ids) if ident in wanted]
            if not matched:
                continue
            record = dict(path=path, line=line, table_line=table, raw=doc['raw'][line - 1],
                          ac_cell=values[column], acs=matched,
                          association='single' if len(ids) == 1 else 'grouped')
            if files:
                sync = values[header.index('同步结果')] if '同步结果' in header else None
                result.append(dict(record, file=values[0], sync=sync))
            else:
                result.append(closure_record(ctx, record, header, values, shape))
    return result, state


def analyse(ctx, starts, selected_acs):
    """Historical closure follows selected ACs. File lookup requires an explicit AC."""
    by_path = defaultdict(set)
    for path, ident in selected_acs:
        by_path[path].add(ident)
    ctx.data['closure'] = []
    for path, ids in sorted(by_path.items()):
        rows, _ = associations(ctx, path, ids, files=False)
        ctx.data['closure'].extend(rows)
    ctx.data['scope']['file_table'] = None
    ctx.data['impact'] = None
    if ctx.args.impact:
        tasks, edges = downstream(ctx, starts)
        files = []
        if ctx.args.ac:
            files, ctx.data['scope']['file_table'] = associations(
                ctx, ctx.target['path'], {ctx.args.ac}, files=True)
        ctx.data['impact'] = dict(downstream=tasks, edges=edges, files=files,
                                  mentions=list(mentions(ctx)))
