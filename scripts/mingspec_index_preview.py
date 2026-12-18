"""Export one local project as an offline HTML document."""

import base64
from datetime import datetime
import hashlib
import html
import os
from pathlib import Path
import re
import shlex
import stat
import tempfile
from types import SimpleNamespace

import mingspec_index as index
import mingspec_index_context as context
from mingspec_index_store import SearchError, fingerprint, info, json_text, open_store


DEFAULT_OUTPUT = 'ming-index.html'
GROUPS = ('domain', 'module', 'rule', 'patch', 'task', 'ac', 'book')
MARKER = b'<!-- mingspec:index-preview:v1 '
ASSETS = Path(__file__).resolve().with_name('preview')
EXCERPT_LIMIT = {'domain': 320, 'module': 380, 'patch': 650, 'rule': 1600, 'task': 1500}


class Batch:
    """Share reads for one export only. Each target keeps its own P2 manifest."""

    def __init__(self, scan, book):
        self.root = scan.root
        self.locations = {}
        self.documents = {}
        self.observed = {}
        self.destinations = {}
        for scope in (scan, book):
            for path, real in scope.resolved.items():
                if self.destinations.setdefault(path, real) != real:
                    raise SearchError('SNAPSHOT_CHANGED', '生成期间指向已变化，请重新生成', path)
            for path, digest in scope.hashes.items():
                self.observe(scope.resolved[path], digest)

    def observe(self, real, state):
        # A file can be registered in one scope and cited through an alias in
        # another. Separate final re-reads cannot detect an intervening edit
        # followed by a restore, so compare the first observations as well.
        if self.observed.setdefault(real, state) != state:
            raise SearchError('SNAPSHOT_CHANGED', '生成期间同一来源已变化，请重新生成', real)

    def resolve(self, root, source, name):
        key = root, source, name
        if key not in self.locations:
            target = context.local_path(*key)
            path, real, _ = target
            if path in self.destinations and self.destinations[path] != real:
                # A link followed by ".." may legitimately land somewhere
                # other than the normalized spelling. Recheck that spelling.
                if context.local_path(root, path, '')[1] != self.destinations[path]:
                    raise SearchError('SNAPSHOT_CHANGED', '生成期间指向已变化，请重新生成', path)
            self.locations[key] = target
        return self.locations[key]

    def read_extra(self, path, file):
        key = path, file
        if key not in self.documents:
            self.documents[key] = context.read_extra(*key)
            _, digest, status = self.documents[key]
            self.observe(file.relative_to(self.root).as_posix(), digest or status)
        return self.documents[key]

    def verify(self):
        for key, target in self.locations.items():
            if context.local_path(*key) != target:
                raise SearchError('SNAPSHOT_CHANGED', '生成期间指向已变化，请重新生成', key[1])
        for key, (_, digest, status) in self.documents.items():
            if context.read_extra(*key)[1:] != (digest, status):
                raise SearchError('SNAPSHOT_CHANGED', '生成期间引用资料已变化，请重新生成', key[0])


class RunbookScan(index.Scan):
    """Bind link destinations to the preview only, preserving P1's runbook cache key."""

    def resolve(self, path):
        real = super().resolve(path)
        name, target = self.rel(path), self.rel(real)
        if self.resolved.setdefault(name, target) != target:
            raise SearchError('SNAPSHOT_CHANGED', '生成期间经验来源已变化，请重新生成', name)
        return real


def read_scope(store, scope):
    """Update only this scope's structural records, never a rendered page."""
    parser = context.parse_detail if scope == 'context' else None
    scanner = RunbookScan if scope == 'runbook' else index.Scan
    scan = scanner(store.root, scope, store, {}, parser)
    if scope == 'runbook' and not scan.present(scan.root / 'mingspec/runbook'):
        return scan, None
    baseline = scan.discover()
    groups = {} if scope == 'context' else scan.groups
    with store.query(scope, baseline, scan.parsed, groups, lambda: verify(scan, baseline)):
        return scan, baseline


def verify(scan, baseline):
    try:
        if baseline is None:
            if not scan.present(scan.root / 'mingspec/runbook'):
                return
        else:
            fresh = type(scan)(scan.root, scan.scope, scan.store, scan.parsed, scan.detail_parser)
            if fresh.discover() == baseline and fresh.resolved == scan.resolved:
                return
    except SearchError as exc:
        if exc.code != 'SOURCE_UNAVAILABLE':
            raise
    raise SearchError('SNAPSHOT_CHANGED', '生成期间资料已变化，请重新生成')


def entries(scan):
    return sorted((v for group in scan.groups.values() for v in group),
                  key=lambda v: (v['path'], v['line'], v['kind'], v.get('id') or ''))


def intro(doc):
    heading = next((h for h in doc['headings'] if h['level'] == 2), None)
    if not heading:
        return ''
    lines = doc['raw'][heading['line']:context.section_end(doc, heading)]
    return '\n'.join(line for line in lines if line.strip() and
                     not line.strip().startswith(('<', '|', '```', '~~~', '#')))


def mask_address(match):
    # A labelled four-part version is common in kernel and release notes.
    if match[1] or match[0] in ('127.0.0.1', '0.0.0.0'):
        return match[0]
    return '[网络地址]'


def mask_value(match):
    if (match[1] in ('口令', '密码') and match[2] != '=' and '\n' not in match[0]
            and match[3].startswith(('不得', '不应', '禁止', '严禁', '必须', '应当'))):
        return match[0]
    return match[1] + '（已省略）'


def display(text, limit=None):
    """Reduce incidental disclosure in prose. This is not a public redaction tool."""
    text = re.sub(r'\[([^\]\n]+)\]\([^) \n]*\)', r'\1', text)
    text = re.sub(r'(?i)(?:https?|file|ftp)://[^\s`<>"\u4e00-\u9fff|]+', '[外部地址]', text)
    text = re.sub(r'(?i)(?:/(?:home|mnt|root|users)/|[A-Z]:[\\/])[^\s`<>，、。；（）|]*',
                  '[本机路径]', text)
    text = re.sub(r'(?i)((?:内核|版本号?|\bkernel|\bversion|\brelease)[ \t:：]+)?'
                  r'(?<![\w.])(?:[0-9]{1,3}\.){3}[0-9]{1,3}(?![\d.])', mask_address, text)
    text = re.sub(r'(?i)(password|passwd|pwd|access[_-]?key|口令|密码|token)\s*([=：:])\s*'
                  r'([^\s,，。`；;|]+)', mask_value, text).strip()
    return text[:limit] + '…' if limit and len(text) > limit else text


def fields(item, *names):
    return {k: item[k] for k in names if k in item} if item else None


def address(item):
    return fields(item, 'kind', 'path', 'line', 'id', 'patch', 'anchor')


def history_row(row):
    """Keep a whole closure row together. ACs and rules are not paired."""
    record = fields(row, 'path', 'line', 'module', 'version', 'ac_cell', 'acs', 'association')
    record['rules'] = [
        dict(label=display(rule['label']), link=display(rule['link']),
             current=fields(rule['current'], 'kind', 'path', 'line', 'id', 'anchor', 'version'),
             version_changed=rule['version_changed'])
        for rule in row['rules']]
    return record


def outline(result, sid, keys):
    """Keep the locations and relationships used by the page, not the full reading set."""
    def task_key(task):
        return keys[task['path'], task['id']] if task else None

    def references(rows):
        return [dict(key=task_key(row['task']), line=row['line']) for row in rows]

    impact = result['impact']
    info = dict(
        sid=sid, resolved=True, complete=result['complete'], review=result['review_paths'],
        fileTable=result['scope']['file_table'],
        gaps=[fields(gap, 'code', 'path', 'line', 'message') for gap in result['gaps']],
        direct=references(result['direct']), mentions=references(impact['mentions']),
        downstream=[dict(key=task_key(t), distance=t['distance']) for t in impact['downstream']],
        edges=[dict(a=task_key(e['from']), b=task_key(e['to']), line=e['line'])
               for e in impact['edges']],
        files=[fields(row, 'line', 'file', 'ac_cell', 'association', 'table_line', 'sync')
               for row in impact['files']],
        history=[history_row(row) for row in result['closure']])
    if result['target']['kind'] == 'task':
        info['blockers'] = [dict(key=task_key(b['target']), name=b['value'], line=b['line'])
                            for b in result['blockers']]
        info['refs'] = [dict(fields(ref, 'line', 'field', 'role', 'pair'),
                             target=address(ref['target']), v=ref['value'])
                        for ref in result['references']]
        info['evidence'] = [dict(fields(e, 'line', 'status', 'text'), target=address(e['target']))
                            for e in result['evidence']]
        for record in info['evidence']:
            record['text'] = display(record['text'] or '', 180)
    for row in info['files']:
        row['file'] = display(row['file'])
        row['sync'] = display(row['sync'] or '', 460)
    return info


def trace(scan, baseline, batch, keys, item):
    args = SimpleNamespace(task=None, ac=None, rule=None, patch=item.get('patch'),
                           spec=item['path'] if item['kind'] == 'rule' else None, impact=True)
    setattr(args, item['kind'], item['id'])
    try:
        result, sid = index.assemble_context(context, args, scan, baseline, batch)
    except SearchError as exc:
        if exc.code != 'SOURCE_UNAVAILABLE':
            raise
        doc = scan.details[item['path']]
        addresses = doc['acs'] if item['kind'] == 'ac' else doc['addresses']
        lines = sorted({item['line'], *addresses.get(item['id'], ())})
        return dict(resolved=False, complete=False, review=[item['path']], lines=lines,
                    gaps=[dict(code=exc.code, message=str(exc), path=item['path'], line=lines[0])])
    return outline(result, sid, keys)


def acceptance_rows(item, doc):
    for ident, lines in doc['acs'].items():
        line = lines[0]
        header = doc['headers'][str(line)]
        yield dict(fields(item, 'patch', 'path', 'module_id', 'domain_id', 'revision'),
                   kind='ac', id=ident, title=ident, line=line,
                   headers=display(doc['visible'][header - 1]), body=display(doc['raw'][line - 1]))


def collect(scan, baseline, book, book_id, batch):
    data = {name: [] for name in GROUPS}
    data.update(project=scan.root.name, base=baseline, runbook=book_id,
                reviews=sorted(p for _, _, p, needed, _ in scan.reviews if needed))
    mains = {m: path for _, m, path, _, _ in scan.reviews}
    for entry in entries(scan):
        item = entry.copy()
        kind = item['kind']
        if kind == 'module' and item['id'] in mains:
            item['spec'] = mains[item['id']]
            doc = scan.details[item['spec']]
            item['spec_line'] = next(h['line'] for h in doc['headings'] if h['level'] == 1)
            item['overview'] = display(intro(doc), 650)
        elif kind == 'patch':
            doc = scan.details[item['path']]
            item['body'] = intro(doc)
            malformed = {n for n, _ in doc['issues']}
            duplicates = {n for numbers in doc['acs'].values() if len(numbers) > 1 for n in numbers}
            item['review_lines'] = sorted(malformed | duplicates)
            data['ac'].extend(acceptance_rows(item, doc))
        elif kind == 'task':
            item['key'] = str(len(data['task']))
            doc = scan.details[item['path']]
            task = doc['tasks'][item['id']]
            lines = doc['raw'][item['line']:task['end_line']]
            item['body'] = '\n'.join(line for n, line in enumerate(lines, item['line'] + 1)
                                     if n not in task['field_lines'].values()).strip()
        item['body'] = display(item['body'], EXCERPT_LIMIT[kind])
        item['title'] = display(item['title'])
        data[kind].append(item)
    data['book'] = [dict(address(item), title=display(item['title'])) for item in entries(book)]
    keys = {(t['path'], t['id']): t['key'] for t in data['task']}
    snapshots = []
    for kind in ('task', 'ac', 'rule'):
        for item in data[kind]:
            item['info'] = trace(scan, baseline, batch, keys, item)
            snapshots.append(item['info'].get('sid'))
    sources = ['preview', baseline, book_id, snapshots]
    links = sorted((path, real) for path, real in book.resolved.items() if path != real)
    if links:
        sources.append(links)
    data['snapshot_id'] = fingerprint(json_text(sources))
    return data


def asset(name):
    path = ASSETS / name
    if path.resolve() != path or not path.is_file():
        raise SearchError('INDEX_ERROR', '当前安装缺少本地预览资源', 'scripts/preview/' + name)
    return path.read_text(encoding='utf-8')


def render(data):
    layout = asset('layout.html')
    logic = asset('app.js')
    style = asset('theme.css')
    digest = base64.b64encode(hashlib.sha256(logic.encode('utf-8')).digest()).decode('ascii')
    # An HTML parser ends even a JSON script at a literal closing tag. Replace
    # template slots in one pass so document text never becomes a placeholder.
    payload = json_text(data).translate(str.maketrans({
        '&': r'\u0026', '<': r'\u003c', '>': r'\u003e', '\u2028': r'\u2028', '\u2029': r'\u2029'}))
    slots = dict(TITLE=html.escape('Ming Index · ' + data['project']), LOGIC=logic,
                 STYLE=style, DATA=payload, DIGEST=digest)
    if not (logic.strip() and style.strip()) or sorted(re.findall(r'@@(\w+)@@', layout)) != sorted(slots):
        raise SearchError('INDEX_ERROR', '离线预览资源不完整，请检查安装')
    return re.sub(r'@@(\w+)@@', lambda m: slots[m[1]], layout)


def footer(body):
    return MARKER + hashlib.sha256(body).hexdigest().encode('ascii') + b' -->\n'


def output_state(root, path, directory):
    """Check both before gathering data and immediately before publishing."""
    folder = root
    cache = Path(directory).as_posix().casefold()
    for part in path.parent.relative_to(root).parts:
        folder = folder / part
        if part.casefold() == '.git' or folder.relative_to(root).as_posix().casefold() == cache:
            raise SearchError('INDEX_ERROR', '预览文件不能放在 Git 或 SQLite 专用目录中')
        if not stat.S_ISDIR(folder.lstat().st_mode):
            raise SearchError('INDEX_ERROR', '输出目录必须存在且不能经过符号链接')
    metadata = info(path)
    if metadata is None:
        return None
    if not stat.S_ISREG(metadata.st_mode) or metadata.st_nlink != 1:
        raise SearchError('INDEX_ERROR', '输出必须是独占的普通文件，不能是链接')
    previous = path.read_bytes()
    body, marker, rest = previous.rpartition(MARKER)
    if not marker or marker + rest != footer(body):
        raise SearchError('INDEX_ERROR', '已有文件不是原样生成的预览，请另选 --out')
    return metadata.st_dev, metadata.st_ino, rest


def publish(root, path, directory, original, document):
    if output_state(root, path, directory) != original:
        raise SearchError('INDEX_ERROR', '生成期间输出文件已变化，请核对后重试')
    body = document.encode('utf-8')
    stage = tempfile.NamedTemporaryFile(dir=path.parent, prefix='.ming-index-preview-',
                                        suffix='.tmp', delete=False)
    try:
        temp = Path(stage.name)
        with stage:
            stage.write(body)
            stage.write(footer(body))
        if original is None:
            # A user may have created an unrelated file during generation.
            try:
                os.link(temp, path)
            except FileExistsError:
                raise SearchError('INDEX_ERROR', '预览目标已被占用，请核对后重试',
                                  path.relative_to(root).as_posix()) from None
        else:
            if output_state(root, path, directory) != original:
                raise SearchError('INDEX_ERROR', '生成期间输出文件已变化，请核对后重试')
            os.replace(temp, path)
    finally:
        temp.unlink(missing_ok=True)


def regeneration_command(root, output):
    """Offer a copyable command only when the installation is in this project."""
    try:
        cli = Path(__file__).resolve().with_name('mingspec').relative_to(root).as_posix()
    except ValueError:
        return None
    command = ['python3', '-B', './' + cli if cli.startswith('-') else cli,
               'index', 'preview', '--root', '.']
    if output != DEFAULT_OUTPUT:
        command.extend(['--out', './' + output if output.startswith('-') else output])
    return shlex.join(command)


def generate(root, args):
    output = args.out or DEFAULT_OUTPUT
    path = root / output
    with open_store(root, args, index.ENTRY_VERSION) as store:
        directory = store.directory
        original = output_state(root, path, directory)
        scan, baseline = read_scope(store, 'context')
    with open_store(root, args, index.ENTRY_VERSION) as store:
        if store.directory != directory:
            raise SearchError('INDEX_ERROR', '生成期间索引配置已变化，请核对后重试')
        book, book_id = read_scope(store, 'runbook')
    batch = Batch(scan, book)
    data = collect(scan, baseline, book, book_id, batch)
    data['regenerate'] = regeneration_command(root, output)
    data['when'] = datetime.now().astimezone().isoformat(timespec='seconds')
    document = render(data)
    batch.verify()
    verify(scan, baseline)
    verify(book, book_id)
    publish(root, path, directory, original, document)
    return dict(output=output, snapshot_id=data['snapshot_id'],
                counts={name: len(data[name]) for name in GROUPS})


def print_summary(result):
    counts = result['counts']
    print(f"已生成 {result['output']} · {counts['rule']} 条规则 · {counts['patch']} 个 Patch · "
          f"{counts['task']} 项任务 · {counts['ac']} 条验收条件")
    print('snapshot_id:', result['snapshot_id'])
