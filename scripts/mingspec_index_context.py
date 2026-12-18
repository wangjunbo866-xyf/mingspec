"""Assemble the reading set for one Ming Index query, without changing sources."""

import hashlib
import os
from pathlib import Path, PureWindowsPath
import re
import stat
from urllib.parse import unquote

from mingspec_index import ANCHOR, check, document_headings, explicit_ids, unavailable
from mingspec_index_markdown import markdown_lines, task_body
from mingspec_index_store import SearchError, json_text
from mingspec_tasks import definition_index, parse_frontmatter, parse_tasks


GUIDE = (('1', 'Goal and Scope'), ('4', 'Design and Test Decisions'),
         ('5', 'Open Questions and Decision Sources'))
PATCH_KEYS = ('domain_id', 'module_id', 'patch', 'status', 'revision', 'legacy')
FIELD_KINDS = {'rules': 'rule', 'acs': 'ac', 'questions': 'fragment'}
EXTERNAL = re.compile(r'^(?:[a-zA-Z][\w+.-]*:|//)')


def trim(lines, end):
    while end and not lines[end - 1].strip():
        end -= 1
    return end


def section_end(doc, heading, headings=None):
    if headings is None:
        headings = doc['headings']
    end = next((h['line'] - 1 for h in headings
                if h['line'] > heading['line'] and h['level'] <= heading['level']),
               len(doc['raw']))
    return trim(doc['raw'], end)


def parse_detail(path, text, role):
    """Return JSON-compatible positions only for the independent context role."""
    raw = text.splitlines()
    visible, structural = markdown_lines(raw)
    # Keep the declaration grammar of the standalone tasks command. Fields
    # are not parent list items of the prose that follows them.
    anchors, acs, headers, issues = definition_index(visible, structural)
    if role == 'tasks':
        declarations = parse_tasks(path, visible, parse_frontmatter(path, visible))
        check(declarations.diagnostics)
        fields = {n for task in declarations.tasks.values() for n in task.lines.values()}
        prose = ['' if n in fields else line for n, line in enumerate(raw, 1)]
        try:
            visible, structural = markdown_lines(prose, lists=True)
        except ValueError as exc:
            unavailable(path, *exc.args)

    # Browser-facing addresses include every explicit alias and visible
    # heading, even ones the task declaration syntax cannot reference.
    headings = [vars(h) for h in document_headings(visible)]
    addresses = {}
    for n, line in enumerate(structural, 1):
        for name in explicit_ids(line):
            addresses.setdefault(name, []).append(n)
    for h in headings:
        addresses.setdefault(h['anchor'], []).append(h['line'])
    doc = dict(raw=raw, visible=visible, structural=structural, headings=headings,
               anchors=anchors, addresses=addresses, acs=acs, headers=headers, issues=issues)
    if role == 'tasks':
        doc['tasks'] = {}
        end = len(raw)
        for task in reversed(list(declarations.tasks.values())):
            doc['tasks'][task.id] = dict(fields=task.fields, field_lines=task.lines,
                                         end_line=trim(raw, end))
            end = task.line - 1
    else:
        # A generated title slug and an explicit rule ID are different addresses.
        # Only adjacent, standalone HTML anchors can form a block of aliases.
        blocks = {}
        for h in headings:
            start = h['line'] - 1
            ids = []
            while start:
                shape = structural[start - 1]
                found = list(explicit_ids(shape))
                if not found or ANCHOR.sub('', shape).strip():
                    break
                ids = found + ids
                start -= 1
            h['start'] = start + 1
            h['rule'] = next((i for i in ids if re.fullmatch(r'rule-.+', i)), None)
            for name in ids:
                blocks[name] = h
        doc['blocks'] = blocks
    return doc


def unique_reference(doc, name):
    """A declaration and the visible address must identify the same line."""
    lines = doc['anchors'].get(name, ())
    return len(lines) == 1 and doc['addresses'].get(name) == lines


def section(doc, name, number):
    """Use the heading's own range, or just the paragraph at a loose anchor."""
    heading = doc.get('blocks', {}).get(name)
    if heading is None:
        heading = next((h for h in doc['headings'] if h['line'] == number), None)
    if heading:
        start = heading['line']
        end = len(doc['raw'])
        for other in doc['headings']:
            if other['line'] > start and (other.get('rule') or other['level'] <= heading['level']):
                end = other.get('start', other['line']) - 1
                break
        return dict(line=start, title=heading['title'], end_line=trim(doc['raw'], end))
    end = number
    if not ANCHOR.sub('', doc['structural'][number - 1]).strip():
        while end < len(doc['raw']) and not doc['raw'][end].strip():
            end += 1
    while end < len(doc['raw']) and doc['raw'][end].strip():
        if re.match(r'^ {0,3}(?:#{1,6}\s|<a\s)', doc['structural'][end]):
            break
        end += 1
    return dict(line=number, title=name, end_line=max(number, trim(doc['raw'], end)))


def select(item, keys):
    return {key: item[key] for key in keys}


def position(item):
    return (item['path'], item['line'], item.get('kind', ''), item.get('id', ''))


def excerpt(item, doc, remaining):
    """Count Unicode code points after LF normalization, even at a line break."""
    text = '\n'.join(doc['raw'][item['line'] - 1:item['end_line']])
    part = text[:min(remaining, 1200)]
    resume = None
    if len(part) < len(text):
        resume = dict(line=item['line'] + part.count('\n'), column=len(part.rpartition('\n')[2]) + 1)
    return dict(item, excerpt=part, next=resume)


def guide(path, doc, review, first_task=None):
    headings = doc['headings']
    if first_task:
        groups = [[h for h in headings if h['level'] == 1 and h['line'] < first_task]]
    else:
        groups = [[h for h in headings if h['level'] == 2 and
                   h['title'].strip() in (title, num + '. ' + title)] for num, title in GUIDE]
    for candidates in groups:
        if len(candidates) > 1:
            review.add(path)
        elif candidates:
            h = candidates[0]
            end = trim(doc['raw'], first_task - 1) if first_task else section_end(doc, h)
            yield dict(path=path, kind='guide', id=h['anchor'], title=h['title'],
                       anchor=h['anchor'], line=h['line'], end_line=end)


def local_path(root, source, name):
    """Resolve both spelling and destination. Do not silently accept an escaped path."""
    if not name:
        name = Path(source).name
    if name.startswith('//'):
        return None, None, 'external'
    if '\0' in name or Path(name).is_absolute() or PureWindowsPath(name).anchor:
        return None, None, 'outside_root'
    if EXTERNAL.match(name):
        return None, None, 'external'
    path = (root / source).parent / name
    try:
        rel = Path(os.path.normpath(path)).relative_to(root).as_posix()
        real = path.resolve().relative_to(root).as_posix()
    except ValueError:
        return None, None, 'outside_root'
    except (OSError, RuntimeError):
        return None, None, 'unreadable'
    return rel, real, None


def read_extra(path, file):
    """Read a one-hop Markdown source, preserving missing and unreadable states."""
    doc, digest = None, None
    try:
        if not stat.S_ISREG(file.stat().st_mode):
            raise OSError('not a regular file')
        raw = file.read_bytes()
        digest = hashlib.sha256(raw).hexdigest()
        doc = parse_detail(path, raw.decode('utf-8'), 'extra')
        status = 'verified'
    except FileNotFoundError:
        status = 'missing'
    except (OSError, UnicodeError, ValueError):
        status = 'unreadable'
    return doc, digest, status


class ReadingSet:
    """Keep extra source bytes out of the persistent structural index."""

    def __init__(self, root, docs, hashes, resolved, batch=None):
        self.root, self.docs, self.hashes = root, docs, hashes
        self.resolved = resolved
        self.resolve = local_path if batch is None else batch.resolve
        self.read_extra = read_extra if batch is None else batch.read_extra
        self.by_real = {}
        self.checks = {}
        self.locations = {}
        self.extra = {}
        for path, digest in hashes.items():
            real = resolved[path]
            self.observe(real, ('verified', digest))
            if path in docs:
                self.by_real.setdefault(real, path)

    def observe(self, real, state):
        if self.checks.setdefault(real, state) != state:
            raise SearchError('SNAPSHOT_CHANGED', '读取期间同一来源已变化，请重新查询', real)

    def same_definition_file(self, path, registered):
        """Compare physical sources, never the identities of their task lists."""
        return self.resolved.get(path, path) == self.resolved[registered]

    def locate(self, source, name, *, track=True):
        rel, real, reason = self.resolve(self.root, source, name)
        key = (source, name)
        target = (rel, real, reason)
        if self.locations.setdefault(key, target) != target:
            raise SearchError('SNAPSHOT_CHANGED', '读取期间指向已变化，请重新查询', source)
        if track:
            self.extra[key] = target
        # Resolving a symlink before ".." can lead to a different source than
        # collapsing the spelling. Keep a registered spelling only when the
        # scan actually read that destination.
        if real is not None and self.resolved.get(rel) != real:
            rel = self.by_real.get(real, real)
        return rel, real, reason

    def read(self, source, name, *, evidence=False):
        """Verify one local Markdown file. Never follow links in that document."""
        path, real, reason = self.locate(source, name)
        if reason:
            return None, None, None, reason
        if name and not name.lower().endswith('.md'):
            return path, None, None, 'skipped_non_markdown' if evidence else 'unreadable'
        if not real.lower().endswith('.md'):
            return path, None, None, 'unreadable'
        if path in self.docs:
            return path, self.docs[path], self.hashes[path], 'verified'

        # A navigation file is already hashed, but has no definition detail.
        # Compare bytes even for a second spelling of a shared source.
        doc, digest, status = self.read_extra(path, self.root / real)
        self.observe(real, ('verified' if digest else status, digest))
        return path, doc, digest, status

    def manifest(self):
        return [(source, name, rel, real, reason, self.checks.get(real))
                for (source, name), (rel, real, reason) in sorted(self.extra.items())]


class Context:
    def __init__(self, args, root, current, patches, tasks, details, reviews, hashes, resolved,
                 batch=None):
        self.args, self.docs = args, details
        self.sources = ReadingSet(root, details, hashes, resolved, batch)
        self.patches = {p['patch']: p for p in patches}
        self.owners = {}
        for patch in patches:
            self.owners.setdefault(patch['path'], []).append(patch)
        self.mains = {path for _, _, path, _, _ in reviews}
        self.hints = {path: (review, unbound) for _, _, path, review, unbound in reviews}
        self.rules = {}
        for item in current:
            if item['kind'] == 'rule':
                for alias in item['aliases']:
                    self.rules[item['path'], alias] = item
        self.tasks = {}
        for item in tasks:
            key = item['path'], item['id']
            task = {k: v for k, v in item.items() if k != 'body'}
            self.tasks[key] = dict(task, **details[key[0]]['tasks'][key[1]])
        self.review = set()
        self.materials = {}
        self.relations = {}
        self.unresolved = []
        self.checked = set()
        self.table_issues = set()
        self.data = dict(
            scope=dict(modules=sum(i['kind'] == 'module' for i in current), patches=len(patches),
                       task_lists=len({path for path, _ in self.tasks}), impact=args.impact,
                       file_table=None),
            guide=[], references=[], blockers=[], direct=[], evidence=[], closure=[],
            impact=None, gaps=[])
        self.target = self.select_target()
        self.data['target'] = self.target

    def gap(self, code, message, path, line, **extra):
        self.data['gaps'].append(dict(code=code, message=message, path=path, line=line, **extra))
        if path:
            self.review.add(path)

    def describe(self, key):
        return select(self.tasks[key], ('kind', 'path', 'id', 'title', 'anchor', 'line', 'state') + PATCH_KEYS)

    def hint(self, path, name):
        review, unbound = self.hints.get(path, (False, ()))
        if review or name in unbound:
            self.review.add(path)

    def current_rule(self, source_path, link):
        filename, _, name = link.partition('#')
        path, _, error = self.sources.locate(source_path, unquote(filename))
        if not error and path in self.mains and self.sources.read(source_path, unquote(filename))[1]:
            return self.main_definition(path, unquote(name))
        return None

    def main_definition(self, path, name):
        self.hint(path, name)
        rule = self.rules.get((path, name))
        if rule is not None:
            # Search recognizes explicit aliases. Context also needs the link
            # to have a unique destination among generated heading anchors.
            addresses = self.docs[path]['addresses']
            if len(addresses.get(name, ())) != 1:
                self.review.add(path)
                return None
            item = select(rule, ('kind', 'path', 'id', 'anchor', 'title', 'line',
                                 'domain_id', 'module_id', 'version', 'aliases'))
            if len(addresses.get(item['anchor'], ())) != 1:
                item['anchor'] = name
            end = rule['line'] + (rule['body'].count('\n') + 1 if rule['body'] else 0)
            return dict(item, end_line=trim(self.docs[path]['raw'], end))
        return None

    def check_acceptance(self, path, doc, name):
        """A malformed row must not disappear behind another valid occurrence."""
        for line, message in doc['issues']:
            first = doc['visible'][line - 1].strip('|').split('|', 1)[0]
            ident = ANCHOR.sub('', first).split('/', 1)[0].strip()
            if ident == name and (path, line) not in self.table_issues:
                self.table_issues.add((path, line))
                self.gap('invalid_acceptance', message, path, line, id=name)

    def definition(self, path, doc, kind, name, owner=None):
        """Match one address. A reference never acquires a different task's ownership."""
        self.hint(path, name)
        if kind == 'ac':
            self.check_acceptance(path, doc, name)
        positions = doc['acs'] if kind == 'ac' else doc['anchors']
        lines = positions.get(name, [])
        if len(lines) != 1 or (kind != 'ac' and not unique_reference(doc, name)):
            return None
        if kind == 'rule' and (path, name) in self.rules:
            return self.main_definition(path, name)
        line = lines[0]
        result = dict(kind=kind, path=path, id=name, anchor=name)
        owners = self.owners.get(path, [])
        if owners:
            if owner is None and len(owners) == 1:
                owner = owners[0]
            if owner:
                result.update(select(owner, PATCH_KEYS))
            elif len(owners) > 1:
                result['owners'] = [select(p, PATCH_KEYS) for p in owners]
        if kind == 'ac':
            header = doc['headers'][str(line)]
            first = doc['structural'][line - 1].split('|')[1]
            anchor = next(explicit_ids(first), None)
            if anchor and doc['addresses'].get(anchor) != [line]:
                anchor = None
            result.update(title=name, line=line, end_line=line, anchor=anchor,
                          header_line=header, header=doc['raw'][header - 1])
        else:
            heading = doc.get('blocks', {}).get(name)
            canonical = heading and heading['rule']
            if kind == 'rule' and canonical and path in self.owners:
                aliases = [alias for row in doc['structural'][heading['start'] - 1:heading['line'] - 1]
                           for alias in explicit_ids(row)]
                if not unique_reference(doc, canonical):
                    canonical = next(alias for alias in aliases if unique_reference(doc, alias))
                result.update(id=canonical, anchor=canonical, aliases=aliases)
            else:
                result['fragment'] = True
            result.update(section(doc, name, line))
        return result

    def loose_rule(self, path, name):
        """Distinguish an old rule address from a question-only anchor."""
        question = False
        for task in self.tasks.values():
            fields = task['fields']
            for field in ('rules', 'questions'):
                values = (fields['rules'] if field == 'rules' else
                          (value for pair in fields['questions'] for value in pair))
                for value in values:
                    filename, _, target = value.partition('#')
                    if target != name:
                        continue
                    source, _, _ = self.sources.locate(task['path'], filename, track=False)
                    if not self.sources.same_definition_file(source, path):
                        continue
                    if self.sources.read(task['path'], filename)[1] is not None:
                        if field == 'rules':
                            return True
                        question = True
        doc = self.docs[path]
        return (not question and name.startswith('rule-') and
                any(name in explicit_ids(doc['structural'][n - 1]) for n in doc['anchors'][name]))

    def select_target(self):
        args = self.args
        if args.spec:
            target = self.main_definition(args.spec, args.rule)
            if not target:
                lines = self.docs[args.spec]['addresses'].get(args.rule, [])
                unavailable(args.spec, f'未找到唯一登记的现行规则或别名 {args.rule}',
                            lines[0] if lines else None)
            return target
        patch = self.patches.get(args.patch)
        if not patch:
            unavailable(args.patch, '未找到登记的 Patch 目录')
        path = patch['path']
        doc = self.docs[path]
        self.data['guide'].extend(guide(path, doc, self.review))
        listing = args.patch + '/tasks.md'
        if listing in self.docs and 'tasks' in self.docs[listing]:
            first = min(t['line'] for (p, _), t in self.tasks.items() if p == listing)
            self.data['guide'].extend(guide(listing, self.docs[listing], self.review, first))
        if args.task:
            task = self.tasks.get((listing, args.task))
            if task is None:
                unavailable(listing, f'未找到唯一任务 {args.task}')
            return dict(task, spec=path)
        kind, name = ('ac', args.ac) if args.ac else ('rule', args.rule)
        target = self.definition(path, doc, kind, name, patch)
        if kind == 'rule' and target and target.get('fragment') and not self.loose_rule(path, name):
            target = None
        if not target:
            positions = doc['acs'] if kind == 'ac' else doc['addresses']
            lines = positions.get(name, [])
            if kind == 'ac' and not lines:
                for gap in self.data['gaps']:
                    if gap['code'] == 'invalid_acceptance' and gap['id'] == name:
                        unavailable(path, f'验收表行格式错误 {name}', gap['line'])
            unavailable(path, f'定义不存在、类型不符或不唯一 {name}', lines[0] if lines else None)
        return target

    def match(self, task, field, value):
        """The reverse index covers only registered files, never one-hop material."""
        filename, _, name = value.partition('#')
        path, _, _ = self.sources.locate(task['path'], filename, track=False)
        if (FIELD_KINDS[field] != self.target['kind'] or
                not self.sources.same_definition_file(path, self.target['path'])):
            return False
        if name != self.target['id'] and name not in self.target.get('aliases', ()):
            return False
        # Matching text is only a candidate. Apply the same file and address
        # checks as in the forward direction before adding a graph root.
        _, doc, _, _ = self.sources.read(task['path'], filename)
        actual = self.definition(self.target['path'], doc, FIELD_KINDS[field], name) if doc else None
        if not actual:
            # The task may also be reached through an unambiguous reference.
            # In that case its normal forward validation owns this diagnostic.
            self.unresolved.append(((task['path'], task['id']), field, value))
            return False
        return actual['id'] == self.target['id'] and actual['line'] == self.target['line']

    def dependencies(self, key):
        """Resolve each prerequisite once for handoff and reverse traversal."""
        if key not in self.relations:
            task = self.tasks[key]
            edges = []
            for value in task['fields']['blocked_by']:
                filename, _, name = value.rpartition('#')
                path, _, error = self.sources.locate(key[0], filename, track=False)
                other = (path, name)
                edges.append((value, other, error))
            self.relations[key] = edges
        return self.relations[key]

    def all_edges(self):
        for key, task in self.tasks.items():
            for value, other, _ in self.dependencies(key):
                if other in self.tasks:
                    yield {'from': self.describe(other), 'to': self.describe(key),
                           'field': 'blocked_by', 'line': task['field_lines']['blocked_by'],
                           'path': key[0], 'value': value}

    def origin(self, key, field, value):
        return dict(task=self.describe(key), path=key[0], line=self.tasks[key]['field_lines'][field],
                    field=field, value=value)

    def blockers(self, key, show):
        task = self.tasks[key]
        for value, other, reason in self.dependencies(key):
            origin = self.origin(key, 'blocked_by', value)
            filename, _, _ = value.rpartition('#')
            if filename:
                self.sources.locate(key[0], filename)
            before = self.tasks.get(other)
            origin['target'] = self.describe(other) if before else None
            if show:
                self.data['blockers'].append(origin)
            if not before:
                self.gap('missing_blocker', '前置路径越界或不可用' if reason else '前置不在登记清单',
                         **origin)
            elif before['state'] == 'retired':
                self.gap('retired_blocker', '前置已退役', **origin)
            elif before['state'] != 'completed' and task['state'] == 'completed':
                self.gap('state_conflict', '已完成任务的前置尚未完成', **origin)

    def include(self, item, doc):
        # References carry roles and original IDs. Charge the excerpt budget
        # only once for a source range, even when several roles use it.
        path = item['path']
        key = (self.sources.resolved.get(path, path), item['line'], item['end_line'])
        self.materials.setdefault(key, (item, doc))

    def reference(self, key, field, value, show, **pair):
        filename, _, name = value.partition('#')
        path, doc, digest, status = self.sources.read(key[0], filename)
        registered = path in self.mains or path in self.owners
        owner = self.patches[self.tasks[key]['patch']]
        if self.sources.same_definition_file(path, owner['path']):
            path = owner['path']
        else:
            owner = None
        kind = FIELD_KINDS[field]
        target = self.definition(path, doc, kind, name, owner) if doc else None
        record = dict(self.origin(key, field, value), registered=registered, target=target, **pair)
        if not registered:
            record['sha256'] = digest
        if show:
            self.data['references'].append(record)
        if target is None:
            if path:
                self.review.add(path)
            if doc:
                locations = doc['acs'] if kind == 'ac' else doc['anchors']
                status = 'ambiguous' if locations.get(name) else 'missing'
            self.gap('invalid_reference', f'无法唯一定位 {value}', reason=status, **record)
        elif show and self.args.task:
            self.include(target, doc)
        return record

    def validate(self, key, show=False):
        self.checked.add(key)
        self.blockers(key, show)
        fields = self.tasks[key]['fields']
        for field in ('rules', 'acs'):
            for value in fields[field]:
                self.reference(key, field, value, show)
        for pair in fields['questions']:
            for role, value in zip(('question', 'criterion'), pair):
                self.reference(key, 'questions', value, show, role=role, pair=pair)

    def evidence(self, key):
        task = self.tasks[key]
        for first, links, _ in task_body(self.docs[key[0]], task):
            for offset, label, value in links:
                self.link(key, first + offset, label, value)

    def link(self, key, line, label, value):
        raw_path, _, raw_fragment = re.sub(r'\\([()])', r'\1', value).partition('#')
        fragment = unquote(raw_fragment)
        path, doc, digest, status = self.sources.read(key[0], unquote(raw_path), evidence=True)
        target, reason = None, status
        if doc:
            if fragment:
                matches = doc['addresses'].get(fragment, [])
                if len(matches) != 1:
                    status = 'invalid_anchor'
                    reason = 'ambiguous' if matches else 'missing'
                else:
                    target = dict(path=path, line=matches[0])
            else:
                first = doc['headings'][0]['line'] if doc['headings'] else 1
                target = dict(path=path, line=first)
        record = dict(task=self.describe(key), path=key[0], line=line, text=label, value=value,
                      fragment=fragment or None, status=status, sha256=digest, target=target)
        if status != 'verified':
            record['reason'] = reason
            if path:
                record['destination'] = path
            if status != 'skipped_non_markdown':
                self.gap(status, '证据链接无法核实', **record)
                if path:
                    self.review.add(path)
        self.data['evidence'].append(record)

    def collect(self):
        from mingspec_index_impact import analyse, direct_tasks
        self.include(self.target, self.docs[self.target['path']])
        if self.args.task:
            starts = [(self.target['path'], self.target['id'])]
        else:
            self.data['direct'] = direct_tasks(self)
            starts = list(dict.fromkeys((ref['task']['path'], ref['task']['id'])
                                        for ref in self.data['direct']))
        for key in starts:
            self.include(self.tasks[key], self.docs[key[0]])
            self.validate(key, show=True)
            self.evidence(key)
        selected_acs = []
        if self.args.ac:
            selected_acs = [(self.target['path'], self.args.ac)]
        elif self.args.task:
            selected_acs = [(ref['target']['path'], ref['target']['id'])
                            for ref in self.data['references']
                            if ref['field'] == 'acs' and ref['target'] and ref['registered']]
        analyse(self, starts, selected_acs)
        for key, field, value in self.unresolved:
            if key not in self.checked:
                self.reference(key, field, value, show=False)

        remaining = 6000
        self.data['materials'] = []
        ordered = sorted(self.materials.values(),
                         key=lambda pair: (pair[0] is not self.target, position(pair[0])))
        for item, doc in ordered:
            material = excerpt(item, doc, remaining)
            if material['next']:
                self.review.add(item['path'])
            remaining -= len(material['excerpt'])
            self.data['materials'].append(material)
        for key in ('guide', 'references', 'blockers', 'evidence', 'gaps'):
            self.data[key].sort(key=position)
        self.data.update(complete=not self.data['gaps'], review_paths=sorted(self.review))
        return self.data, self.sources.manifest()


def assemble(*args):
    return Context(*args).collect()


def address(item):
    """Format an actual location without inventing a fragment for an AC row."""
    if not item:
        return '未定位'
    label = f"{item['path']}:{item['line']}"
    if item.get('end_line', item['line']) != item['line']:
        label += f"–{item['end_line']}"
    if item.get('id'):
        label += ' ' + item['id']
    if item.get('anchor') and item['anchor'] != item.get('id'):
        label += ' #' + item['anchor']
    if item.get('version'):
        label += ' ' + item['version']
    if item.get('state'):
        label += ' ' + item['state']
    return label


def print_context(data):
    """Readable without a JSON viewer. Full source locations also disambiguate IDs."""
    print(f"snapshot_id: {data['snapshot_id']}  fresh: true  complete: {json_text(data['complete'])}")
    print('目标', address(data['target']))
    print('范围', json_text(data['scope']))
    for item in data['materials']:
        print(f"\n[{item['kind']}] {address(item)}")
        if item.get('patch'):
            print(item['module_id'], item['patch'], item['status'] or '无状态',
                  item['revision'] or '无修订', '旧来源' if item['legacy'] else '')
        if item.get('header'):
            print(item['header'])
        if item.get('fields'):
            for key, line in sorted(item['field_lines'].items(), key=lambda pair: pair[1]):
                print(f"{line}  {key}  {json_text(item['fields'][key])}")
        print(item['excerpt'])
        if item['next']:
            print(f"续读 {item['path']}:{item['next']['line']}:{item['next']['column']}")
    for guide_row in data['guide']:
        print('共用说明', address(guide_row), guide_row['title'])
    for name, title in [('direct', '直接引用'), ('references', '声明'), ('blockers', '前置')]:
        for row in data[name]:
            print(title, row['task']['id'], address(row), row.get('role', row['field']),
                  row['value'], '→', address(row['target']))
            if row.get('registered') is False:
                print('  未登记', row.get('sha256') or '无摘要')
    for row in data['evidence']:
        print('证据', row['task']['id'], address(row), row['text'], row['value'], row['status'],
              address(row['target']), row['sha256'] or '')
    for row in data['closure']:
        print('收尾', address(row), row['association'], ', '.join(row['acs']), row['raw'])
        for rule in row['rules']:
            print('  现行', rule['link'], '→', address(rule['current']),
                  '版本有变化' if rule['version_changed'] else '')
    impact = data['impact']
    if impact is not None:
        print('下游任务', len(impact['downstream']))
        for row in impact['downstream']:
            print('  距离', row['distance'], address(row), row['status'] or '无状态', row['revision'] or '')
        for edge in impact['edges']:
            print('依赖', address(edge['from']), '→', address(edge['to']),
                  f"第 {edge['line']} 行 blocked_by", edge['value'])
        for row in impact['files']:
            print('文件', address(row), row['association'], row['raw'])
        for row in impact['mentions']:
            print('提及', row['task']['id'], address(row))
    for gap in data['gaps']:
        print('缺口', address(gap), gap['code'], gap['message'], gap.get('value', ''),
              gap.get('reason', ''))
    for path in data['review_paths']:
        print('回读', path)
