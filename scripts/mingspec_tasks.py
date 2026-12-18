"""Single-document parsers and read-only checks of task declarations.

Callers filter Markdown examples while preserving one entry per source line.
Only Checker resolves and reads related files.
"""
import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

PATCH_STATES = {'draft', 'ready', 'implemented', 'accepted', 'absorbed', 'retired'}
TASK_STATES = {'pending', 'in_progress', 'completed', 'needs_recheck', 'retired'}
FIELDS = {'state', 'blocked_by', 'rules', 'acs', 'questions'}
ID = r'[A-Za-z][A-Za-z0-9_-]*'
TASK_ID = r'(?:' + ID + r'|[0-9]+(?:\.[0-9]+)*)'


@dataclass(frozen=True)
class Diagnostic:
    path: str
    line: int
    message: str
    tid: Optional[str] = None
    unavailable: bool = False
    previous_line: Optional[int] = None


@dataclass
class Frontmatter:
    fields: dict[str, str] = field(default_factory=dict)
    lines: dict[str, int] = field(default_factory=dict)
    diagnostics: list[Diagnostic] = field(default_factory=list)


@dataclass(frozen=True)
class Heading:
    line: int
    level: int
    title: str
    anchor: str


@dataclass
class Task:
    id: str
    title: str
    line: int
    anchor: str
    fields: dict = field(default_factory=dict)
    lines: dict[str, int] = field(default_factory=dict)


@dataclass
class TaskDeclarations:
    tasks: dict[str, Task] = field(default_factory=dict)
    diagnostics: list[Diagnostic] = field(default_factory=list)


def iter_headings(lines):
    """Number ATX anchors across all heading levels in one document."""
    slugs = {}
    for number, line in enumerate(lines, 1):
        heading = re.fullmatch(r'(#{1,6})\s+(.+?)\s*#*\s*', line)
        if heading:
            title = heading[2]
            slug = re.sub(r'[^\w\- ]', '', title.lower()).replace(' ', '-')
            count = slugs.get(slug, 0)
            slugs[slug] = count + 1
            yield Heading(number, len(heading[1]), title, slug + ('-' + str(count) if count else ''))


def parse_frontmatter(path, lines):
    """Read limited scalars from visible lines, retaining original positions."""
    header = Frontmatter()
    if not lines or lines[0] != '---':
        return header
    try:
        end = lines.index('---', 1)
    except ValueError:
        header.diagnostics.append(Diagnostic(path, 1, 'unclosed frontmatter', unavailable=True))
        return header
    for number, line in enumerate(lines[1:end], 2):
        if not line.strip():
            continue
        match = re.fullmatch(r'([A-Za-z][A-Za-z0-9_-]*):\s*([^\[\]{}\'"|>]+)', line)
        if not match:
            header.diagnostics.append(Diagnostic(path, number, 'unsupported frontmatter: ' + line,
                                                 unavailable=True))
            continue
        key, value = match[1], match[2].strip()
        if key in header.fields:
            message = 'Patch state duplicate' if key == 'status' else 'duplicate field ' + key
            header.diagnostics.append(Diagnostic(path, number, message, previous_line=header.lines[key]))
        header.fields[key] = value
        header.lines[key] = number
    return header


def parse_patch(path, lines, *, legacy=False):
    header = parse_frontmatter(path, lines)
    if legacy and not any(line.strip() for line in lines):
        header.diagnostics.append(Diagnostic(path, 1, 'empty historical source', unavailable=True))
    elif (not legacy or 'status' in header.fields) and header.fields.get('status') not in PATCH_STATES:
        header.diagnostics.append(Diagnostic(path, header.lines.get('status', 1),
                                             'Patch state missing or invalid'))
    return header


def valid_legacy_spec(value):
    """Check only the spelling. The caller verifies source identity and containment."""
    path = Path(value)
    return (not path.is_absolute() and '://' not in value and '#' not in value and
            path.suffix == '.md' and path.name != 'tasks.md')


def _reference_parts(ref):
    filename, _, target = ref.partition('#')
    if filename and target and '#' not in target and not Path(filename).is_absolute() and '://' not in filename:
        return filename, target
    return None


def _valid_blocker_file(filename):
    return bool(filename) and not Path(filename).is_absolute() and Path(filename).name == 'tasks.md'


def _iter_references(fields):
    for key, kind in [('rules', 'rule'), ('acs', 'AC')]:
        for ref in fields.get(key, []):
            yield key, kind, ref
    for pair in fields.get('questions', []):
        for ref in pair:
            yield 'questions', 'question/criterion', ref


def _reference_diagnostics(path, task):
    """Check declaration syntax without loading dependencies or referenced files."""
    for ref in task.fields.get('blocked_by', []):
        filename, sep, target = ref.rpartition('#')
        if sep and not _valid_blocker_file(filename):
            yield Diagnostic(path, task.lines['blocked_by'], 'invalid blocker reference: ' + ref, task.id)
        elif not re.fullmatch(TASK_ID, target):
            yield Diagnostic(path, task.lines['blocked_by'], 'invalid blocker ID: ' + ref, task.id)
    for key, kind, ref in _iter_references(task.fields):
        if _reference_parts(ref) is None:
            yield Diagnostic(path, task.lines[key], 'invalid ' + kind + ' reference: ' + ref, task.id)


def _parse_array(key, value):
    values = json.loads(value)
    if not isinstance(values, list):
        raise ValueError('expected reference array')
    for entry in values:
        if key == 'questions':
            if not isinstance(entry, list) or len(entry) != 2 or not all(isinstance(s, str) for s in entry):
                raise ValueError('expected reference pair')
        elif not isinstance(entry, str):
            raise ValueError('expected reference')
    return values


def parse_tasks(path, lines, header, *, check_references=True):
    """Parse one list. The caller handles header diagnostics before task diagnostics."""
    result = TaskDeclarations()
    issues = result.diagnostics
    if header.fields.get('format') != 'mingspec-tasks-v1':
        issues.append(Diagnostic(path, header.lines.get('format', 1),
                                 'unsupported tasks format; expected mingspec-tasks-v1', unavailable=True))
        return result
    headings = {h.line: h for h in iter_headings(lines)}
    current = None
    for number, line in enumerate(lines, 1):
        if line.startswith('## '):
            match = re.fullmatch(r'## (' + TASK_ID + r') .+', line)
            if not match:
                current = None
                issues.append(Diagnostic(path, number, 'invalid task heading: ' + line))
                continue
            tid = match[1]
            current = result.tasks.get(tid)
            if current is not None:
                issues.append(Diagnostic(path, number, 'duplicate task', tid, previous_line=current.line))
            else:
                heading = headings[number]
                title = heading.title[len(tid):].strip()
                current = result.tasks[tid] = Task(tid, title, number, heading.anchor)
        if current is None:
            continue
        if re.match(r'^- \[[ xX]\]|^- (状态(?:/结果)?|规格|阻塞)[：:]', line):
            issues.append(Diagnostic(path, number, 'conflicting legacy task declaration', current.id))
        field_match = re.fullmatch(r'- (state|blocked_by|rules|acs|questions):\s*(.*)', line)
        if not field_match:
            continue
        key, value = field_match[1], field_match[2]
        if key in current.fields:
            issues.append(Diagnostic(path, number, 'duplicate field ' + key, current.id,
                                     previous_line=current.lines[key]))
        if key != 'state':
            try:
                value = _parse_array(key, value)
            except (ValueError, TypeError):
                issues.append(Diagnostic(path, number, 'invalid field ' + key, current.id))
                value = []
        current.fields[key] = value
        current.lines[key] = number
    for tid, task in result.tasks.items():
        for missing in sorted(FIELDS - task.fields.keys()):
            issues.append(Diagnostic(path, task.line, 'missing field ' + missing, tid))
        if task.fields.get('state') not in TASK_STATES:
            issues.append(Diagnostic(path, task.lines.get('state', task.line), 'invalid task state', tid))
        if not any(task.fields.get(k) for k in ('rules', 'acs', 'questions')):
            issues.append(Diagnostic(path, task.line, 'task requires rule, AC or question reference', tid))
        if check_references:
            issues.extend(_reference_diagnostics(path, task))
    if not result.tasks:
        issues.append(Diagnostic(path, 1, 'empty task scope', unavailable=True))
    return result


def definition_index(lines, structural=None):
    """Collect the exact positions used for task references, without opening files."""
    anchors, acs = {}, {}
    headers, issues = {}, []
    headings = {h.line: h for h in iter_headings(lines)}
    acceptance = False
    legacy_acceptance = False
    table = 0
    columns = 0
    status_column = False
    for number, line in enumerate(lines, 1):
        prose = structural[number - 1] if structural is not None else re.sub(r'(?<!`)(`+)(?!`)(.*?)(?<!`)\1(?!`)', '', line)
        for anchor in re.findall(r'<a\s+(?:id|name)=["\']([^"\']+)["\'][^>]*>', prose):
            anchors.setdefault(anchor, []).append(number)
        heading = headings.get(number)
        if heading:
            title, level, actual = heading.title, heading.level, heading.anchor
            anchors.setdefault(actual, []).append(number)
            if level <= 2:
                legacy_acceptance = level == 2 and title == '3. Behavior and Acceptance'
            if level <= 3:
                acceptance = legacy_acceptance or (level == 3 and title == 'Acceptance')
                table = False
        if not acceptance:
            continue
        if line.startswith('|'):
            cells = [c.strip() for c in line.strip().strip('|').split('|')]
            # Inside a table, "ID" is itself a valid acceptance identifier.
            if not table and cells[0] in ('ID', 'ID / 状态'):
                status_column = cells[0] == 'ID / 状态'
                table, columns, header_line = 1, len(cells), number
                continue
            if table == 1:
                if len(cells) == columns and all(re.fullmatch(r':?-{3,}:?', c) for c in cells):
                    table = 2
                    continue
                issues.append((number, 'unsupported Acceptance table delimiter'))
                table = 0
            if table == 2:
                cells[0] = re.sub(r'^<a\s+(?:id|name)=["\'][^"\']+["\']\s*></a>\s*',
                                  '', cells[0])
                if status_column:
                    # The status annotates the source. It never proves acceptance.
                    identifier, _, status = cells[0].partition('/')
                    if not status.strip() or '/' in status:
                        issues.append((number, 'unsupported Acceptance table row'))
                        continue
                    cells[0] = identifier.strip()
                if not re.fullmatch(ID, cells[0]) or len(cells) != columns or columns < 2:
                    issues.append((number, 'unsupported Acceptance table row'))
                    continue
                acs.setdefault(cells[0], []).append(number)
                headers[str(number)] = header_line
        else:
            table = False
    return anchors, acs, headers, issues


class Checker:
    def __init__(self, root):
        self.root = root
        self.findings = []
        self.documents = {}
        self.tasks = {}
        self.indices = {}
        self.notes = []

    def report(self, code, path, message, tid=None):
        subject = str(path)
        try:
            subject = path.relative_to(self.root).as_posix()
        except ValueError:
            pass
        if tid:
            subject += '#' + tid
        self.findings.append((code, subject, message))

    def resolve(self, base, value):
        try:
            path = (base / value).resolve()
            path.relative_to(self.root)
            return path
        except (OSError, RuntimeError, ValueError):
            self.report(4, base, 'source outside root or unresolvable: ' + value)
            return None

    def read(self, path):
        if path in self.documents:
            return self.documents[path]
        self.documents[path] = None
        try:
            if not path.is_file():
                raise OSError('not a readable regular file')
            text = path.read_text(encoding='utf-8')
        except (OSError, UnicodeError) as exc:
            self.report(4, path, 'unreadable source: ' + str(exc))
            return None
        # Remove fenced/indented examples and comments before looking for facts.
        visible, fence, comment = [], None, False
        for line in text.splitlines():
            if fence:
                if re.fullmatch(r' {0,3}' + re.escape(fence[0]) + '{' + str(fence[1]) + r',}\s*', line):
                    fence = None
                visible.append('')
                continue
            if comment:
                end = line.find('-->')
                if end < 0:
                    visible.append('')
                    continue
                line, comment = line[end + 3:], False
            while '<!--' in line:
                start = line.index('<!--')
                end = line.find('-->', start + 4)
                if end < 0:
                    line, comment = line[:start], True
                    break
                line = line[:start] + line[end + 3:]
            mark = re.match(r'^ {0,3}(`{3,}|~{3,})(.*)$', line)
            if mark:
                fence = (mark[1][0], len(mark[1]))
                visible.append('')
            elif line.startswith(('    ', '\t')):
                visible.append('')
            else:
                visible.append(line)
        if fence or comment:
            self.report(4, path, 'unclosed code fence or comment')
        self.documents[path] = visible
        return visible

    def report_diagnostics(self, path, diagnostics):
        for issue in diagnostics:
            self.report(4 if issue.unavailable else 3, path, issue.message, issue.tid)

    def check_patch_source(self, path, header):
        spec = path.with_name('spec.md')
        legacy = header.get('legacy_spec')
        if legacy is not None:
            if spec.is_symlink() or spec.exists():
                self.report(3, path, 'legacy_spec conflicts with existing spec.md')
                legacy = None
            elif not valid_legacy_spec(legacy):
                self.report(3, path, 'invalid legacy_spec: ' + legacy)
                return
            else:
                spec = path.parent / legacy
        spec = self.resolve(spec.parent, spec.name)
        if spec is not None:
            lines = self.read(spec)
            if lines is not None:
                if legacy is not None:
                    try:
                        same_source = spec.samefile(path)
                    except OSError as exc:
                        self.report(4, spec, 'unreadable source identity: ' + str(exc))
                        return
                    if same_source:
                        self.report(3, path, 'invalid legacy_spec: source is the task document')
                        return
                patch = parse_patch(spec.relative_to(self.root).as_posix(), lines, legacy=legacy is not None)
                self.report_diagnostics(spec, patch.diagnostics)
                if legacy is not None and 'status' not in patch.fields and any(line.strip() for line in lines):
                    self.notes.append(str(spec.relative_to(self.root)) +
                                      ': 历史来源未声明 Patch 状态；仅检查任务状态、依赖及引用，不推断历史交付状态。')

    def load_tasks(self, path):
        if path in self.tasks:
            return self.tasks[path]
        tasks = self.tasks[path] = {}
        lines = self.read(path)
        relative = path.relative_to(self.root).as_posix()
        header = parse_frontmatter(relative, lines or [])
        self.report_diagnostics(path, header.diagnostics)
        self.check_patch_source(path, header.fields)
        if lines is not None:
            # The tasks command checks references later, in graph and target order.
            result = parse_tasks(relative, lines, header, check_references=False)
            self.report_diagnostics(path, result.diagnostics)
            tasks.update((tid, task.fields) for tid, task in result.tasks.items())
        return tasks

    def index_spec(self, path):
        if path in self.indices:
            return self.indices[path]
        lines = self.read(path)
        if lines is None:
            return None
        positions, rows, _, issues = definition_index(lines)
        for _, message in issues:
            self.report(4, path, message)
        anchors = {name: len(locations) for name, locations in positions.items()}
        acs = {name: len(locations) for name, locations in rows.items()}
        self.indices[path] = (anchors, acs)
        return anchors, acs

    def check_reference(self, path, tid, ref, kind):
        parts = _reference_parts(ref)
        if parts is None:
            self.report(3, path, 'invalid ' + kind + ' reference: ' + ref, tid)
            return
        filename, target = parts
        source = self.resolve(path.parent, filename)
        if source is None:
            return
        index = self.index_spec(source)
        if index is not None:
            definitions = index[1] if kind == 'AC' else index[0]
            if definitions.get(target) != 1:
                self.report(3, path, 'missing or ambiguous ' + kind + ': ' + ref, tid)

    def check_references(self):
        for path, tasks in self.tasks.items():
            for tid, fields in tasks.items():
                for _, kind, ref in _iter_references(fields):
                    self.check_reference(path, tid, ref, kind)

    def check_graph(self, start):
        queue, queued, edges = [start], {start}, {}
        for path in queue:
            for tid, task in self.load_tasks(path).items():
                node = (path, tid)
                edges[node] = []
                for ref in task.get('blocked_by', []):
                    if '#' in ref:
                        filename, target = ref.rsplit('#', 1)
                        if not _valid_blocker_file(filename):
                            self.report(3, path, 'invalid blocker reference: ' + ref, tid)
                            continue
                        source = self.resolve(path.parent, filename)
                    else:
                        source, target = path, ref
                    if not re.fullmatch(TASK_ID, target):
                        self.report(3, path, 'invalid blocker ID: ' + ref, tid)
                        continue
                    if source is None:
                        continue
                    if source not in queued:
                        queued.add(source)
                        queue.append(source)
                    edges[node].append((source, target))
        for (path, tid), blockers in edges.items():
            for source, target in blockers:
                other = self.tasks.get(source, {}).get(target)
                if other is None:
                    # A missing/unreadable source has its own UNAVAILABLE result.
                    if self.documents.get(source) is not None and self.tasks.get(source):
                        self.report(3, path, 'unknown blocker: ' + str(source) + '#' + target, tid)
                    continue
                if other.get('state') == 'retired':
                    self.report(3, path, 'retired blocker: ' + target, tid)
                if self.tasks[path][tid].get('state') == 'completed' and other.get('state') != 'completed':
                    self.report(3, path, 'blocker not completed: ' + target, tid)
        # Iterative DFS keeps large but valid task chains off Python's call stack.
        color = {}
        for start in edges:
            if color.get(start):
                continue
            color[start] = 1
            stack = [(start, iter(edges[start]))]
            while stack:
                node, children = stack[-1]
                child = next(children, None)
                if child is None:
                    color[node] = 2
                    stack.pop()
                elif color.get(child) == 1:
                    self.report(3, node[0], 'dependency cycle -> ' + str(child[0]) + '#' + child[1], node[1])
                elif child in edges and not color.get(child):
                    color[child] = 1
                    stack.append((child, iter(edges[child])))

    def finish(self):
        for note in self.notes:
            print('NOTE ' + note)
        for path, tasks in self.tasks.items():
            for tid in tasks:
                print('CHECKED ' + path.relative_to(self.root).as_posix() + '#' + tid)
        for code, subject, message in self.findings:
            print(('UNAVAILABLE' if code == 4 else 'FAIL') + ' ' + subject + ': ' + message)
        if self.findings:
            return 4 if any(code == 4 for code, _, _ in self.findings) else 3
        print('当前声明检查通过；不证明任务真实完成、状态历史或业务验收。')
        return 0


def check_tasks(root, patch):
    try:
        root = Path(root).resolve()
        checker = Checker(root)
        path = checker.resolve(root, patch)
        if path is not None:
            path = checker.resolve(path, 'tasks.md')
        if path is not None:
            checker.check_graph(path)
            checker.check_references()
        return checker.finish()
    except (OSError, RuntimeError) as exc:
        print('运行失败：' + str(exc))
        return 1
