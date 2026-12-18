"""Ming Index. Extract facts from Markdown; return positions, never verdicts."""

import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import sqlite3
import sys

from mingspec_index_markdown import LIST, links, markdown_lines, registration_rows
from mingspec_index_store import PublishedByPeer, SearchError, fingerprint, json_text, open_store
from mingspec_tasks import (iter_headings, parse_frontmatter, parse_patch,
                            parse_tasks, valid_legacy_spec)


# Search entries keep the original P1 representation and owner signatures.
ENTRY_VERSION = 2
PARSER_VERSION = 3
CONTEXT_VERSION = 3
FILE_TABLE_VERSION = 3
HOMES = ('README.md', 'readme.md')


def source_version(version, raw):
    # v3 only changes how backticks immediately after a backslash are read.
    # Reuse v2 records everywhere else, including in a shared P1 database.
    return 2 if version == 3 and b'\\`' not in raw else version


def unavailable(path, message, line=None):
    location = f'第 {line} 行：' if line else ''
    raise SearchError('SOURCE_UNAVAILABLE', location + message, str(path))


def check(diagnostics):
    if diagnostics:
        first = diagnostics[0]
        unavailable(first.path, first.message, first.line)


def location(heading):
    return dict(title=heading.title, line=heading.line, anchor=heading.anchor)


def registrations(path, visible, structural):
    """Only a direct child home identifies a registration, never the directory name."""
    children = []
    for start, line, shape in registration_rows(visible, structural):
        for link, target in links(shape):
            parts = PurePosixPath(target).parts
            if len(parts) != 2 or parts[0] in ('/', '..') or parts[1] not in HOMES:
                continue
            number = start + shape.count('\n', 0, link.start())
            title = line[link.start(1):link.end(1)].strip()
            before, after = line[:link.start()].lstrip(), line[link.end():].strip()
            marker = LIST.match(before)
            if marker:
                before = before[marker.end():]
            elif '|' in before and after.startswith('|'):
                # The next cell is the responsibility. Later columns may
                # contain history and must not participate in matching.
                after = re.split(r'(?<!\\)\|', after[1:], maxsplit=1)[0]
            else:
                unavailable(path, '子入口需要表格行或列表登记项', number)
            identity = re.sub(r'\s+-$', '', before.strip(' \t\n|：:—，,'))
            body = re.sub(r'^-\s+', '', after.strip(' \t\n|：:—，,'))
            # Also accept a list with the linked title first and an explicit
            # identifier immediately after it, e.g. [Orders](...) (`sales`) ...
            if not identity and marker:
                tail = re.fullmatch(r'(?:[(（](`?[\w.-]+`?)[)）]|(`[\w.-]+`))[\s：:—，,|-]+(.+)',
                                    body, re.S)
                if tail:
                    identity, body = tail[1] or tail[2], tail[3]
            if identity.startswith('`') and identity.endswith('`'):
                identity = identity[1:-1]
            if not re.fullmatch(r'[\w][\w.-]*', identity) or not title or not body:
                unavailable(path, '登记项缺少唯一的稳定 ID、标题或职责', number)
            children.append(dict(id=identity, title=title, target='/'.join(parts),
                                 body=body, line=number))
    return children


def current_link(structural, headings):
    by_line = {h.line: h for h in headings}
    historical = None
    for number, shape in enumerate(structural, 1):
        h = by_line.get(number)
        if h and historical and h.level <= historical:
            historical = None
        if h and not historical and h.title.startswith('Historical'):
            historical = h.level
        if not historical and any(PurePosixPath(t).parts == ('spec.md',) for _, t in links(shape)):
            return number
    return None


def task_list(path, raw, lines):
    header = parse_frontmatter(path, lines)
    check(header.diagnostics)
    declared = parse_tasks(path, lines, header)
    check(declared.diagnostics)
    tasks = list(declared.tasks.values())
    items = []
    for i, task in enumerate(tasks):
        if not task.title:
            unavailable(path, '任务缺少标题', task.line)
        end = tasks[i + 1].line - 1 if i + 1 < len(tasks) else len(raw)
        items.append(dict(location(task), id=task.id, state=task.fields['state'],
                          body='\n'.join(raw[task.line:end])))
    return dict(items=items, legacy_spec=header.fields.get('legacy_spec'),
                legacy_line=header.lines.get('legacy_spec'))


def patch_document(path, raw, lines, headings, primary, legacy):
    header = parse_patch(path, lines, legacy=legacy)
    check(header.diagnostics)
    if not primary and not legacy:
        unavailable(path, 'Patch 缺少一级标题')
    first = primary or next(iter(headings), None)
    home = location(first) if first else dict(title=Path(path).name, line=1, anchor=None)
    return dict(home, status=header.fields.get('status'), revision=header.fields.get('revision'),
                body='\n'.join(raw), legacy=legacy)


def knowledge(path, raw, headings):
    if not headings:
        unavailable(path, '知识文件缺少标题')
    chapters = [h for h in headings if h.level <= 2]
    items = []
    for index, heading in enumerate(chapters):
        if heading.level == 2:
            end = chapters[index + 1].line - 1 if index + 1 < len(chapters) else len(raw)
            items.append(dict(location(heading), kind='experience', id=None,
                              path=path, body='\n'.join(raw[heading.line:end])))
    return items


def document_headings(lines):
    """Allow up to three spaces before ATX headings outside task declarations."""
    return iter_headings(re.sub(r'^ {1,3}(?=#{1,6}\s)', '', line) for line in lines)


def parse_source(path, text, role):
    """Single file entry point. All paths are project-relative; no I/O here."""
    raw = text.splitlines()
    try:
        lines, structural = markdown_lines(raw, lists=role in ('root', 'domain', 'module', 'runbook'))
    except ValueError as error:
        unavailable(path, *error.args)
    if role == 'tasks':
        return task_list(path, raw, lines)
    headings = list(document_headings(lines))
    if role == 'knowledge':
        return knowledge(path, raw, headings)
    primary = next((h for h in headings if h.level == 1 and h.title.strip()), None)
    if role in ('patch', 'legacy'):
        return patch_document(path, raw, lines, headings, primary, role == 'legacy')
    if primary is None:
        unavailable(path, '缺少一级标题')
    if role == 'runbook':
        return [(target, number) for number, shape in enumerate(structural, 1)
                for _, target in links(shape)]
    home = location(primary)
    if role in ('root', 'domain'):
        return dict(home=home, children=registrations(path, lines, structural))
    if role == 'module':
        return dict(home=home, registered=current_link(structural, headings))
    header = parse_frontmatter(path, lines)
    check(header.diagnostics)
    for key in ('status', 'version'):
        if not header.fields.get(key) or (key == 'status' and header.fields[key] != 'current'):
            unavailable(path, '主规格文头无效：' + key, header.lines.get(key, 1))
    return main_spec(path, raw, structural, headings, header.fields['version'])


ANCHOR = re.compile(r"""<a\s+((?:[^>"']|"[^"]*"|'[^']*')*)>(?:\s*</a>)?""", re.I)
ATTRIBUTE = re.compile(r"""([\w:-]+)\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s>]+))""")


def explicit_ids(line):
    for tag in ANCHOR.finditer(line):
        seen = set()
        for name, double, single, plain in ATTRIBUTE.findall(tag[1]):
            value = double or single or plain
            if name.lower() in ('id', 'name') and value and value not in seen:
                seen.add(value)
                yield value


def main_spec(path, raw, structural, headings, version):
    """Bind only consecutive, standalone anchor lines to a heading.

    Keep every other explicit anchor for exact lookups, including anchors in
    paragraphs. The range of a rule ends *before* the next anchor block.
    """
    positions = {}
    prefixes = {}
    for index, line in enumerate(structural):
        ids = []
        for ident in explicit_ids(line):
            if ident in positions:
                unavailable(path, f'锚点重复：{ident}（首次在第 {positions[ident]} 行）', index + 1)
            positions[ident] = index + 1
            ids.append(ident)
        if ids and not ANCHOR.sub('', line).strip():
            prefixes[index] = ids

    starts, aliases, canonical = [], [], []
    for heading in headings:
        start = heading.line - 1
        while start - 1 in prefixes:
            start -= 1
        ids = [key for row in range(start, heading.line - 1) for key in prefixes[row]]
        starts.append(start)
        aliases.append(ids)
        canonical.append(next((key for key in ids if re.fullmatch(r'rule-.+', key)), None))
    starts.append(len(raw))

    chapters = [i for i, h in enumerate(headings) if h.level == 2 and h.title == 'Behavior']
    rules = []
    unbound = set(positions)
    review = True
    if len(chapters) == 1:
        first = chapters[0] + 1
        end = next((i for i in range(first, len(headings)) if headings[i].level <= 2),
                   len(headings))
        review = any(canonical[:first]) or any(canonical[end:])
        # Prose before the first rule, including a group introduction, is not
        # searchable through one of that group's child rules.
        if any(s.strip() for s in structural[headings[first - 1].line:starts[first]]):
            review = True
        covered_until = first
        for i in range(first, end):
            h = headings[i]
            if canonical[i]:
                stop = i + 1
                while stop < end and not canonical[stop] and headings[stop].level > h.level:
                    stop += 1
                covered_until = stop
                entry = location(h)
                entry.update(id=canonical[i], anchor=canonical[i], aliases=aliases[i],
                             body='\n'.join(raw[h.line:starts[stop]]))
                rules.append(entry)
                unbound.difference_update(aliases[i])
            elif i >= covered_until:
                # A pure grouping heading needs a recognized descendant and
                # cannot have independent prose or be an empty leaf.
                child = i + 1
                while child < end and headings[child].level > h.level and not canonical[child]:
                    child += 1
                if (child >= end or headings[child].level <= h.level
                        or any(s.strip() for s in structural[h.line:starts[i + 1]])):
                    review = True

    return dict(version=version, rules=rules, review=review or not rules, unbound=sorted(unbound))



class Scan:
    def __init__(self, root, scope, store, parsed, detail_parser=None):
        self.root = root
        self.scope = scope
        self.store = store
        self.parsed = parsed
        self.search_version = 0
        self.hashes = {}
        self.groups = {}
        self.reviews = []
        self.patches = set()
        self.reading_patch = None
        self.patch_targets = {}
        self.linked_mains = {}
        self.detail_parser = detail_parser
        self.details = {}
        self.resolved = {}
        self.real_hashes = {}

    def rel(self, path):
        return path.relative_to(self.root).as_posix()

    def resolve(self, path):
        try:
            real = path.resolve(strict=True)
            real.relative_to(self.root)
            return real
        except (OSError, ValueError, RuntimeError) as exc:
            unavailable(self.rel(path), f'来源不可读或越界：{exc}')

    def present(self, path):
        """Do not treat broken links or access errors as missing optional files."""
        try:
            path.lstat()
        except FileNotFoundError:
            return False
        except OSError as exc:
            unavailable(self.rel(path), str(exc))
        return True

    def document(self, path, role, raw, digest, parser, version, namespace=''):
        key = path, namespace + role, digest, version
        if key not in self.parsed:
            doc = self.store.lookup(*key)
            if doc is None:
                doc = parser(path, raw.decode('utf-8'), role)
            self.parsed[key] = doc
        return self.parsed[key]

    def read(self, path, role):
        rel = self.rel(path)
        resolved = self.resolve(path)
        try:
            if not resolved.is_file():
                unavailable(rel, '应为普通文件')
            if role == 'main':
                parts = resolved.relative_to(self.root).parts
                # In specs/<domain>/<module>/, both names are user-defined.
                if parts[:2] == ('mingspec', 'specs'):
                    parts = parts[4:]
                if 'patches' in parts:
                    unavailable(rel, '主规格不能指向 Patch')
                metadata = resolved.stat()
                if metadata.st_nlink > 1:
                    self.linked_mains[metadata.st_dev, metadata.st_ino] = rel
            raw = resolved.read_bytes()
            digest = hashlib.sha256(raw).hexdigest()
            # A legacy reference and a patch (or multiple references) may
            # read the same path. Never let the last read mask an earlier one.
            if self.hashes.setdefault(rel, digest) != digest:
                raise SearchError('SNAPSHOT_CHANGED', '读取期间来源已变化，请重新查询', rel)
            if self.scope == 'context':
                real = self.rel(resolved)
                if (self.resolved.setdefault(rel, real) != real
                        or self.real_hashes.setdefault(real, digest) != digest):
                    raise SearchError('SNAPSHOT_CHANGED', '读取期间来源或指向已变化，请重新查询', rel)
            version = source_version(PARSER_VERSION, raw)
            self.search_version = max(self.search_version, version)
            doc = self.document(rel, role, raw, digest, parse_source, version)
            if self.detail_parser and role in ('main', 'patch', 'legacy', 'tasks'):
                detail = self.document(rel, role, raw, digest, self.detail_parser,
                                       source_version(CONTEXT_VERSION, raw), 'context:')
                # A legacy reference can name a registered specification.
                if role != 'legacy' or rel not in self.details:
                    self.details[rel] = detail
            return doc
        except (OSError, UnicodeError) as exc:
            unavailable(rel, f'来源不可读：{exc}')

    def home(self, directory, role, expected=None):
        self.resolve(directory)
        # Count actual entries. On WSL mounts both lookups may find one file.
        try:
            choices = [entry for entry in directory.iterdir() if entry.name in HOMES]
        except OSError as exc:
            unavailable(self.rel(directory), f'无法枚举入口：{exc}')
        if len(choices) != 1 or (expected and expected.name != choices[0].name):
            unavailable(self.rel(directory), '需要与登记链接一致的唯一 README.md 或 readme.md')
        return choices[0], self.read(choices[0], role)

    def children(self, path, page, kind):
        for row in page['children']:
            target = path.parent / row['target']
            folder = self.resolve(target.parent)
            if row['id'] in self.identities or folder in self.folders:
                unavailable(self.rel(path), '重复或冲突的登记项：' + row['id'], row['line'])
            self.identities.add(row['id'])
            self.folders.add(folder)
            child, doc = self.home(target.parent, kind, target)
            yield row, child, doc

    def discover(self):
        if self.scope == 'runbook':
            self.runbook()
        else:
            self.business()
        facts = [str(self.root), self.scope, self.search_version, sorted(self.hashes.items())]
        if self.patch_targets:
            # Swapping two symlinks can change a patch's source while leaving
            # the set of reachable paths and every file digest unchanged.
            facts.append(sorted(self.patch_targets.items()))
        if self.scope == 'context':
            # Extra definitions and evidence use the new parser too, but
            # their bytes are not known until after structural discovery.
            facts.extend([CONTEXT_VERSION, sorted(self.resolved.items())])
        return fingerprint(json_text(facts))

    def runbook(self):
        base = self.root / 'mingspec/runbook'
        home, targets = self.home(base, 'runbook')
        seen = {self.resolve(home)}
        for target, line in targets:
            # Collapse dot segments *before* resolving any symlink. Navigation
            # outside the runbook may point to an uninstalled resource.
            parts = list(base.relative_to(self.root).parts)
            for part in PurePosixPath(target).parts:
                if part == '..' and parts:
                    parts.pop()
                elif part in ('..', '/'):
                    unavailable(self.rel(home), '链接越出项目：' + target, line)
                else:
                    parts.append(part)
            path = self.root.joinpath(*parts)
            if path == home or base not in path.parents:
                continue
            real = self.resolve(path)
            if base not in real.parents:
                unavailable(self.rel(home), '知识链接指向经验目录外：' + target, line)
            if real not in seen:
                seen.add(real)
                self.groups[self.rel(path)] = self.read(path, 'knowledge')

    def business(self):
        self.identities, self.folders = set(), set()
        patch_roots = []
        path, product = self.home(self.root / 'mingspec/specs', 'root')
        for domain, home, doc in self.children(path, product, 'domain'):
            if self.scope in ('current', 'context'):
                self.register('domain', home, domain, doc, domain['id'])
            for module, page, info in self.children(home, doc, 'module'):
                parent = page.parent / 'patches'
                if self.scope in ('current', 'context'):
                    patch_roots.append(parent)
                    self.current(domain['id'], module, page, info)
                if self.scope != 'current':
                    for folder in self.patch_folders(parent):
                        self.reading_patch = self.rel(folder)
                        self.patch(domain['id'], module['id'], folder)
                        self.reading_patch = None
        if self.linked_mains:
            self.check_patch_links(patch_roots)

    def check_patch_links(self, roots):
        # A hard link can cross registered modules or domains. Check identities
        # only, without reading Patch contents or adding them to this snapshot.
        for parent in roots:
            for folder in self.patch_folders(parent):
                candidate = folder / 'spec.md'
                if not self.present(candidate):
                    if self.present(folder / 'tasks.md'):
                        continue
                    candidate = folder / 'change.md'
                    if not self.present(candidate):
                        continue
                try:
                    metadata = candidate.lstat()
                except OSError as exc:
                    unavailable(self.rel(candidate), str(exc))
                main = self.linked_mains.get((metadata.st_dev, metadata.st_ino))
                if main:
                    unavailable(main, '主规格与 Patch 是同一文件')

    def current(self, domain, module, page, info):
        spec = page.with_name('spec.md')
        registered = info['registered']
        if bool(registered) != self.present(spec):
            unavailable(self.rel(page), '同目录 spec.md 与现行登记不一致', registered)
        main = self.read(spec, 'main') if registered else {}
        self.register('module', page, module, info, domain, main.get('version'))
        if main:
            rel = self.rel(spec)
            self.reviews.append((domain, module['id'], rel, main['review'], main['unbound']))
            self.groups[rel] = [dict(rule, path=rel, kind='rule', domain_id=domain,
                                     module_id=module['id'], version=main['version'])
                                for rule in main['rules']]

    def patch_folders(self, parent):
        if not self.present(parent):
            return
        self.resolve(parent)
        try:
            for folder in sorted(parent.iterdir()):
                if folder.is_symlink():
                    self.resolve(folder)
                if folder.is_dir():
                    yield folder
        except OSError as exc:
            unavailable(self.rel(parent), '无法枚举 Patch：' + str(exc))

    def patch(self, domain, module, folder):
        patch = self.rel(folder)
        self.patches.add(patch)
        spec = folder / 'spec.md'
        tasks = folder / 'tasks.md'
        listing = self.read(tasks, 'tasks') if self.present(tasks) else None
        legacy = not self.present(spec)
        if listing:
            source, line = listing['legacy_spec'], listing['legacy_line']
            if legacy:
                if not source or not valid_legacy_spec(source):
                    unavailable(self.rel(tasks), '缺少合法的 legacy_spec', line or 1)
                spec = self.resolve(folder / source)
                try:
                    if tasks.samefile(spec):
                        unavailable(self.rel(tasks), 'legacy_spec 指向任务清单自身', line)
                except OSError as exc:
                    unavailable(self.rel(tasks), str(exc), line)
            elif source is not None:
                unavailable(self.rel(tasks), 'legacy_spec 与同级 spec.md 冲突', line)
        elif legacy:
            spec = folder / 'change.md'
        doc = self.read(spec, 'legacy' if legacy else 'patch')
        common = dict(domain_id=domain, module_id=module, patch=patch)
        if self.scope == 'context' or (legacy and listing):
            self.patch_targets[patch] = self.rel(spec)
        if self.scope in ('patches', 'context'):
            self.groups[patch] = [dict(doc, **common, kind='patch', id=folder.name,
                                       path=self.rel(spec),
                                       task_count=len(listing['items']) if listing else None)]
        if self.scope in ('tasks', 'context') and listing:
            self.groups.setdefault(patch, []).extend(
                dict(item, **common, kind='task', path=self.rel(tasks),
                     revision=doc['revision'], status=doc['status'], legacy=legacy)
                for item in listing['items'])

    def register(self, kind, path, row, doc, domain, version=None):
        rel = path.relative_to(self.root).as_posix()
        self.groups[rel] = [dict(doc['home'], path=rel, kind=kind, id=row['id'],
                                 title=row['title'], body=row['body'], domain_id=domain,
                                 module_id=row['id'] if kind == 'module' else None,
                                 version=version)]


def results(db, args, scan, snapshot):
    sql = 'SELECT item, aliases FROM entries WHERE scope = ?'
    values = [args.scope]
    for key in ('domain', 'module', 'patch'):
        value = getattr(args, key)
        if value is not None:
            sql += f' AND {key} = ?'
            values.append(value)
    if args.query:
        sql += ' AND instr(searchable, ?) > 0'
        values.append(args.query.casefold())
    items = []
    for raw, aliases in db.execute(sql, values):
        item = json.loads(raw)
        if not args.id or args.id == item['id'] or args.id in json.loads(aliases):
            items.append(item)
    items.sort(key=lambda i: (i['path'], i['line'], i['kind'], i['id'] or ''))
    reviews = sorted({path for domain, module, path, required, unbound in scan.reviews
                      if (not args.domain or args.domain == domain)
                      and (not args.module or args.module == module)
                      and (required or args.id in unbound)})
    return dict(snapshot_id=snapshot, fresh=True, total=len(items), items=items, review_paths=reviews)


def run(root, args):
    with open_store(root, args, ENTRY_VERSION) as store:
        parsed = {}
        scan = Scan(root, args.scope, store, parsed)
        snapshot = scan.discover()
        if args.patch:
            path = root / args.patch
            scan.resolve(path)
            args.patch = scan.rel(path)
            if args.patch not in scan.patches:
                unavailable(args.patch, '不属于已登记模块的 Patch 目录')
        if args.snapshot and args.snapshot != snapshot:
            raise SearchError('SNAPSHOT_CHANGED', '快照已变化，请重新查询')

        def recheck():
            try:
                fresh = Scan(root, args.scope, store, parsed).discover() == snapshot
            except SearchError as exc:
                if exc.code != 'SOURCE_UNAVAILABLE':
                    raise
                fresh = False
            if not fresh:
                raise SearchError('SNAPSHOT_CHANGED', '读取期间来源已变化，请重新查询')

        with store.query(args.scope, snapshot, parsed, scan.groups, recheck) as db:
            return results(db, args, scan, snapshot)


def context_selector(root, value):
    """Use the registered project path, preserving distinct logical owners."""
    parts = []
    for part in PurePosixPath(value).parts:
        if part == '..' and parts:
            parts.pop()
        elif part in ('/', '..'):
            unavailable(value, '选择器越出项目目录')
        else:
            parts.append(part)
    normalized = PurePosixPath(*parts).as_posix()
    if '..' in PurePosixPath(value).parts:
        try:
            actual = (root / value).resolve()
            actual.relative_to(root)
            if actual != (root / normalized).resolve():
                unavailable(value, '选择器经符号链接指向其他位置')
        except (ValueError, OSError, RuntimeError):
            unavailable(value, '选择器无法解析或越出项目目录')
    return normalized


def assemble_context(module, args, scan, baseline, batch=None):
    current, patches, tasks = [], [], []
    destinations = {'patch': patches, 'task': tasks}
    for group in scan.groups.values():
        for item in group:
            destinations.get(item['kind'], current).append(item)
    data, extra = module.assemble(args, scan.root, current, patches, tasks, scan.details,
                                 scan.reviews, scan.hashes, scan.resolved, batch)
    # The public snapshot binds the requested ID (including an alias) and
    # query-specific dependencies. These are never part of the SQLite manifest.
    identity = ['context', baseline, args.patch, args.spec, args.task, args.ac,
                args.rule, args.impact, extra]
    # File associations are interpreted at query time from stored lines.
    # Version this result independently of the shared document cache.
    if args.ac and args.impact:
        identity.append(FILE_TABLE_VERSION)
    snapshot = fingerprint(json.dumps(identity, ensure_ascii=False, sort_keys=True))
    return data, snapshot


def run_context(root, args, module):
    with open_store(root, args, ENTRY_VERSION) as store:
        if args.patch:
            args.patch = context_selector(root, args.patch)
        else:
            args.spec = context_selector(root, args.spec)
        parsed = {}
        scan = Scan(root, 'context', store, parsed, module.parse_detail)
        try:
            baseline = scan.discover()
        except SearchError as exc:
            if exc.code != 'SOURCE_UNAVAILABLE':
                raise
            target = f'Patch {args.patch}' if args.patch else f'主规格 {args.spec}'
            source = exc.path or '无法定位'
            if scan.reading_patch and scan.reading_patch != args.patch:
                source += f' 属于非目标 Patch {scan.reading_patch}'
            reason = f'{exc}（基础来源 {source}，所选目标 {target}）'
            raise SearchError(exc.code, reason, exc.path) from exc
        if args.patch and args.patch not in scan.patches:
            unavailable(args.patch, '不属于已登记模块的 Patch 目录')
        if args.spec and args.spec not in {r[2] for r in scan.reviews}:
            unavailable(args.spec, '不属于已登记模块的主规格')
        data, snapshot = assemble_context(module, args, scan, baseline)
        if args.snapshot and args.snapshot != snapshot:
            raise SearchError('SNAPSHOT_CHANGED', '快照不符，请核对查询参数与来源并重新查询')

        def recheck():
            other = Scan(root, 'context', store, parsed, module.parse_detail)
            try:
                if other.discover() == baseline:
                    result, latest = assemble_context(module, args, other, baseline)
                    if latest == snapshot and result == data:
                        return
            except SearchError as exc:
                if exc.code != 'SOURCE_UNAVAILABLE':
                    raise
            raise SearchError('SNAPSHOT_CHANGED', '读取期间来源已变化，请核对查询参数与来源并重新查询')

        # Only validated structural documents belong in the cache. Neither
        # the assembled result nor extra evidence is a search entry.
        with store.query('context', baseline, parsed, {}, recheck):
            return dict(data, snapshot_id=snapshot, fresh=True)


def execute(args):
    try:
        root = Path(args.root).resolve(strict=True)
        if not root.is_dir():
            raise SearchError('INDEX_ERROR', '项目根必须是现存目录')
        if args.action == 'preview':
            import mingspec_index_preview as module
            data = module.generate(root, args)
        elif args.action == 'context':
            import mingspec_index_context as module
            data = run_context(root, args, module)
        else:
            try:
                data = run(root, args)
            except PublishedByPeer:
                # Release our own unpublished database before re-reading the
                # winner. An explicit conflicting --cache-dir still fails.
                args.enable_cache = False
                data = run(root, args)
    except (SearchError, OSError, ValueError, RuntimeError, sqlite3.Error) as exc:
        code = exc.code if isinstance(exc, SearchError) else 'INDEX_ERROR'
        path = getattr(exc, 'path', None)
        error = dict(code=code, message=str(exc))
        if path:
            error['path'] = path
        if args.json:
            print(json_text({'error': error}))
        else:
            print(f'{code}: {path + ": " if path else ""}{exc}', file=sys.stderr)
        return {'SNAPSHOT_CHANGED': 3, 'SOURCE_UNAVAILABLE': 4}.get(code, 1)
    if args.json:
        print(json_text(data))
    elif args.action == 'preview':
        module.print_summary(data)
    elif args.action == 'context':
        module.print_context(data)
    else:
        print(f"snapshot_id: {data['snapshot_id']}  fresh: true  total: {data['total']}")
        for i in data['items']:
            anchor = '#' + i['anchor'] if i['anchor'] else ''
            print(f"{i['path']}:{i['line']}{anchor}  {i['kind']} {i['id'] or ''} {i['title']}")
        for path in data['review_paths']:
            print(f'规则可能未收全，请回读 {path}')
    return 0
